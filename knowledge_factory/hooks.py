"""Capture marked research windows before a Codex session compacts."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from knowledge_factory.evidence import redact_url_credentials, source_urls
from knowledge_factory.paths import ProjectPaths, json_files, local_state, project_root


class CaptureError(Exception):
    """The requested checkpoint could not be safely captured."""


def _state_root(root):
    return local_state(root)


def _validate_session(session):
    if not isinstance(session, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", session):
        raise CaptureError("invalid session ID")
    return session


def _marker_path(root, session):
    return _state_root(root) / "active" / (_validate_session(session) + ".json")


def _atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".write-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


@contextmanager
def _session_lock(root, session, timeout=2, *, state=None):
    lock = (state or _state_root(root)) / "locks" / (_validate_session(session) + ".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout
    stream = lock.open("a+b")
    try:
        if os.name == "nt":
            import msvcrt

            if stream.tell() == 0:
                stream.write(b"0")
                stream.flush()
            def acquire():
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            def release():
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            def acquire():
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            def release():
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
        while True:
            try:
                acquire()
                break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise CaptureError("research checkpoint is locked") from exc
                time.sleep(0.05)
        try:
            yield
        finally:
            release()
    finally:
        stream.close()


def _transcript_path(path):
    if not path:
        raise CaptureError("transcript path is unavailable")
    try:
        result = Path(path).resolve(strict=True)
        if not result.is_file():
            raise OSError("not a file")
        return result
    except OSError as exc:
        raise CaptureError("transcript is unavailable") from exc


def start(root, session, transcript, question=None):
    """Start a marked research window at the end of this transcript."""
    transcript = _transcript_path(transcript)
    with _session_lock(root, session):
        marker = _marker_path(root, session)
        if marker.exists():
            existing = json.loads(marker.read_text(encoding="utf-8"))
            if existing.get("active"):
                raise CaptureError("research window already active")
        _atomic_json(marker, {"active": True, "transcript": str(transcript),
                              "offset": transcript.stat().st_size,
                              "question": _redact(question) if question else "",
                              "window_id": uuid.uuid4().hex})
    return {"active": True}


def _redact(text):
    text = redact_url_credentials(text)
    text = re.sub(r"(?is)-----BEGIN [^-\r\n]*PRIVATE KEY-----.*?-----END [^-\r\n]*PRIVATE KEY-----",
                  "[REDACTED PRIVATE KEY]", text)
    name = r"\b[a-z0-9_-]*(?:api[_-]?key|access[_-]?key|access[_-]?token|token|password|secret|private[_-]?key|authorization)[a-z0-9_-]*"
    if re.search(rf"(?i){name}\\+[\"']\s*[:=]", text):
        return "[REDACTED ESCAPED SENSITIVE CONTENT]"
    if re.search(rf"(?i){name}[\"']?\s*[:=]\s*(?!\[REDACTED\](?=[\s,;}}\]]|$))[{{\[]", text):
        return "[REDACTED SENSITIVE STRUCTURED CONTENT]"
    text = re.sub(rf"(?is)({name}[\"']?\s*[:=]\s*)([\"'`])(?:\\.|(?!\2)[^\\])*\2",
                  lambda match: match.group(1) + match.group(2) + "[REDACTED]" + match.group(2), text)
    if re.search(rf"(?i){name}[\"']?\s*[:=]\s*[\"'`](?!\[REDACTED\])", text):
        return "[REDACTED INCOMPLETE SENSITIVE CONTENT]"
    text = re.sub(rf"(?i)({name}[\"']?\s*[:=][ \t]*[\"'`]?)[^\"'`\s,;}}]+",
                  r"\1[REDACTED]", text)
    text = re.sub(r"(?i)(authorization[\"']?\s*[:=]\s*[\"']?)[^\"'\r\n,;}}]+",
                  r"\1[REDACTED]", text)
    return re.sub(r"\b(?:(?:sk-|ghp_|github_pat_)[A-Za-z0-9_-]{8,}|(?:AKIA|ASIA)[A-Z0-9]{16})\b", "[REDACTED]", text)


def _extract(data):
    try:
        lines = data.decode("utf-8").splitlines()
    except UnicodeDecodeError as exc:
        raise CaptureError("transcript is not UTF-8") from exc
    if data and not data.endswith(b"\n"):
        raise CaptureError("transcript ends with an incomplete event")
    output = []
    cited = []
    source_omitted = False

    def capture(text, *, cited_by_assistant=False):
        nonlocal source_omitted
        safe = _redact(text)
        if safe.startswith("[REDACTED ") and not source_urls([safe]) and source_urls([text]):
            source_omitted = True
        output.append(safe)
        if cited_by_assistant:
            cited.extend(source_urls([safe]))

    known = {"response_item", "event_msg", "session_meta", "turn_context", "compacted",
             "token_usage_record", "world_state", "inter_agent_communication_metadata"}
    for line in lines:
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise CaptureError("transcript contains an incomplete or invalid event") from exc
        if not isinstance(item, dict) or item.get("type") not in known:
            raise CaptureError("unsupported transcript event format")
        payload = item.get("payload")
        if item["type"] != "response_item" or not isinstance(payload, dict):
            continue
        if payload.get("type") == "message" and payload.get("role") in {"user", "assistant"}:
            if payload.get("channel") == "analysis":
                continue
            for block in payload.get("content", []):
                if isinstance(block, dict) and isinstance(block.get("text"), str):
                    capture(block["text"], cited_by_assistant=(
                        payload["role"] == "assistant" and payload.get("channel") == "final"))
        elif payload.get("type") in {"function_call_output", "custom_tool_call_output"}:
            value = payload.get("output")
            if isinstance(value, str):
                capture(value)
            elif isinstance(value, list):
                for block in value:
                    if not isinstance(block, dict) or "type" not in block:
                        raise CaptureError("unsupported tool output format")
                    if block["type"] in {"text", "input_text", "output_text"}:
                        if not isinstance(block.get("text"), str):
                            raise CaptureError("invalid tool output text")
                        capture(block["text"])
            else:
                raise CaptureError("unsupported tool output format")
    return output, sorted(set(cited)), source_omitted


def _capture(root, session, transcript, event, finish=False):
    session = _validate_session(session)
    with _session_lock(root, session):
        marker_path = _marker_path(root, session)
        if not marker_path.exists():
            return {"saved": 0}
        try:
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CaptureError("research marker is unreadable") from exc
        if not marker.get("active"):
            return {"saved": 0}
        if not marker.get("window_id"):
            marker["window_id"] = uuid.uuid4().hex
        transcript = _transcript_path(transcript)
        if str(transcript) != marker.get("transcript"):
            raise CaptureError("transcript differs from the marked research window")
        offset = marker.get("offset")
        if not isinstance(offset, int) or offset < 0:
            raise CaptureError("research marker offset is invalid")
        with transcript.open("rb") as stream:
            stream.seek(0, os.SEEK_END)
            end_offset = stream.tell()
            if end_offset < offset:
                raise CaptureError("transcript was truncated")
            stream.seek(offset)
            data = stream.read(end_offset - offset)
        output, cited, source_omitted = _extract(data)
        close = bool(finish and (output or marker.get("captured") or marker.get("question")))
        if output or close:
            directory = ProjectPaths(root).pending
            if output:
                _write_checkpoint(directory, marker, session, event, offset, end_offset, output, cited,
                                  source_omitted=source_omitted)
            if close:
                _write_checkpoint(directory, marker, session, event, end_offset, end_offset, [], [], terminal=True)
            marker["captured"] = True
        marker["offset"] = end_offset
        if finish:
            marker["active"] = False
        _atomic_json(marker_path, marker)
        return {"saved": int(bool(output or close))}


def _write_checkpoint(directory, marker, session, event, start_offset, end_offset, content, cited,
                      *, terminal=False, source_omitted=False):
    identity = hashlib.sha256(
        f"{session}:{marker['window_id']}:{start_offset}:{end_offset}:{terminal}".encode()
    ).hexdigest()
    path = directory / (identity + ".json")
    if not path.exists():
        _atomic_json(path, {
            "id": identity, "session_id": session, "event": event, "terminal": terminal,
            "window_id": marker["window_id"], "start_offset": start_offset, "end_offset": end_offset,
            "question": marker.get("question", ""), "content": content,
            "evidence_version": 1, "required_sources": cited,
            "source_omitted": source_omitted,
        })


def end(root, session, transcript):
    """Save the current research window and mark it complete."""
    result = _capture(root, session, transcript, "ResearchEnd", finish=True)
    if result["saved"]:
        _schedule_processing(root)
    return result


def _schedule_processing(root):
    env = os.environ.copy()
    env["KNOWLEDGE_FACTORY_WORKER"] = "1"
    options = {"cwd": str(root), "env": env, "stdin": subprocess.DEVNULL,
               "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        options["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
    else:
        options["start_new_session"] = True
    subprocess.Popen([sys.executable, "-m", "knowledge_factory", "process"], **options)


def handle_event(event, root):
    """Capture a marked research window for a hook event."""
    cwd = Path(event.get("cwd", "")).resolve()
    root = Path(root).resolve()
    if cwd != root and root not in cwd.parents:
        raise CaptureError("hook working directory is outside the project")
    if os.environ.get("KNOWLEDGE_FACTORY_WORKER") == "1":
        return {"saved": 0}
    name = event.get("hook_event_name")
    if name not in {"PreCompact", "Stop"}:
        raise CaptureError("unsupported hook event")
    result = _capture(root, event.get("session_id"), event.get("transcript_path"), name)
    if result["saved"]:
        _schedule_processing(root)
    return result


def _project_root():
    try:
        return project_root()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise CaptureError("project root is unavailable") from exc


def main():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["hook", "start", "end"])
    parser.add_argument("--session")
    parser.add_argument("--transcript")
    parser.add_argument("--question")
    args = parser.parse_args()
    event = {}
    try:
        root = _project_root()
        if args.action == "hook":
            event = json.load(sys.stdin)
            if os.environ.get("KNOWLEDGE_FACTORY_WORKER") == "1":
                print("{}")
                return
            if event.get("hook_event_name") == "UserPromptSubmit":
                session = _validate_session(event.get("session_id"))
                pending = [path for directory in ProjectPaths(root).pending_directories()
                           for path in json_files(directory)]
                if pending:
                    _schedule_processing(root)
                context = ("Knowledge Factory session: " + session
                           + "\nTranscript: " + str(event.get("transcript_path") or "unavailable"))
                if pending:
                    context += "\nPending research checkpoints: " + str(len(pending))
                print(json.dumps({"hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit", "additionalContext": context}}))
                return
            handle_event(event, root)
            print("{}")
        else:
            result = (start(root, args.session, args.transcript, args.question) if args.action == "start"
                      else end(root, args.session, args.transcript))
            print(json.dumps(result))
    except (CaptureError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        if args.action == "hook":
            response = {"systemMessage": "Knowledge Factory: " + str(exc)}
            if event.get("hook_event_name") == "PreCompact":
                response["continue"] = False
                response["stopReason"] = "Research checkpoint could not be saved"
            print(json.dumps(response))
        else:
            print("Knowledge Factory: " + str(exc), file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
