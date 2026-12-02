"""Persist research records and find relevant CE artifacts."""

import copy
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import tempfile
import uuid

from knowledge_factory.evidence import source_urls, validate_evidence
from knowledge_factory.hooks import _redact, _session_lock
from knowledge_factory.paths import ProjectPaths, json_files
from knowledge_factory.search import SearchQuery, ranked_results
from knowledge_factory.summarize import SummaryError

_MANAGED_FIELDS = {"status", "source_status", "observed_sources", "required_sources", "capture",
                   "checkpoints", "processed_checkpoint_ids"}
_REVISION_FIELDS = {"summary", "scope", "sources", "findings", "finding_evidence"}

class _VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


class KnowledgeStore:
    """Keep one record history per local repository and read legacy originals."""

    def __init__(self, root):
        self.paths = ProjectPaths(root)
        self.root = self.paths.root

    @property
    def records(self):
        return self.paths.records

    def capture(self, record):
        if not isinstance(record, dict) or not record.get("title"):
            raise ValueError("A record requires a title")
        self.records.mkdir(parents=True, exist_ok=True)
        data = copy.deepcopy(record)
        if "id" not in data:
            data["id"] = uuid.uuid4().hex
        identifier = str(data["id"])
        if not identifier:
            raise ValueError("A record id cannot be empty")
        path = self._record_path(identifier)
        data.setdefault("history", [])
        with _session_lock(self.root, "record-" + path.stem, state=self.paths.write_state):
            current = self._current_version(self._record_versions(path.name))
            if current is not None:
                return current[0]
            self._replace(path, data)
        return path

    def get(self, identifier):
        current = self._get_version(identifier)
        return current[1] if current else None

    def _get_version(self, identifier):
        return self._current_version(self._record_versions(self._record_name(identifier)))

    def _record_path(self, identifier):
        return self.records / self._record_name(identifier)

    @staticmethod
    def _record_name(identifier):
        name = hashlib.sha256(str(identifier).encode("utf-8")).hexdigest()
        return name + ".json"

    def update(self, path, changes, *, expected=None):
        path = Path(path).resolve()
        directories = self.paths.record_directories()
        if path.parent not in directories or path.suffix != ".json":
            raise ValueError("Record must be inside the knowledge store")
        target = self._record_path(self._read_record(path)["id"])
        with _session_lock(self.root, "record-" + target.stem, state=self.paths.write_state):
            versions = self._record_versions(target.name, directories)
            if path.name != target.name:
                versions.append((path, self._read_record(path)))
            current, data = self._current_version(versions)
            if expected is not None and data != expected:
                raise ValueError("The research record changed while this checkpoint was processing")
            previous = {key: value for key, value in data.items() if key != "history"}
            history = data.get("history", [])
            if not isinstance(history, list):
                raise ValueError(f"Invalid history in {path}")
            if "id" in changes and changes["id"] != data["id"]:
                raise ValueError("A record id cannot change")
            if "history" in changes:
                raise ValueError("History is managed by the store")
            if expected is None:
                changes = self._manual_changes(data, changes)
            if all(key in data and data[key] == value for key, value in changes.items()):
                return current
            data.update(copy.deepcopy(changes))
            data["history"] = history + [previous]
            self._replace(target, data)
        return target

    @staticmethod
    def _manual_changes(data, changes):
        if _MANAGED_FIELDS.intersection(changes):
            raise ValueError("Capture status and checkpoint fields are managed by the store")
        changes = _safe_value(changes)
        if data.get("status") == "in_progress":
            raise ValueError("Wait for the investigation to finish before revising its record")
        if data.get("status") != "complete":
            return changes
        if "question" in changes and changes["question"] != data.get("question"):
            raise ValueError("A different question needs a separate observation")
        if not any(data.get(key) != changes[key] for key in changes.keys() & _REVISION_FIELDS):
            return changes
        if not _REVISION_FIELDS.issubset(changes):
            raise ValueError("A revision needs a summary, scope, sources, findings and matching evidence excerpts")
        if not all(isinstance(changes[key], str) and changes[key].strip() for key in ("summary", "scope")):
            raise ValueError("A revision needs a nonempty summary and scope")
        for key in ("sources", "findings", "finding_evidence"):
            if not isinstance(changes[key], list) or not all(isinstance(item, str) for item in changes[key]):
                raise ValueError(f"A revision needs a text list for {key}")
        excerpts = changes["finding_evidence"]
        observed = source_urls(excerpts)
        try:
            validate_evidence(changes, excerpts, observed, source_urls(changes["sources"]))
        except SummaryError as exc:
            raise ValueError(str(exc)) from exc
        return {**changes, "observed_sources": observed, "required_sources": [],
                "source_status": "captured" if observed else "none_observed"}

    def _record_versions(self, filename, directories=None):
        versions = []
        for directory in directories if directories is not None else self.paths.record_directories():
            path = directory / filename
            try:
                versions.append((path, self._read_record(path)))
            except FileNotFoundError:
                continue
        return versions

    @staticmethod
    def _current_version(versions):
        if not versions:
            return None
        for path, record in versions:
            history = record.get("history", [])
            if not isinstance(history, list):
                raise ValueError(f"Invalid history in {path}")
            if all(original == record or KnowledgeStore._in_history(original, history)
                   for _, original in versions):
                return path, record
        raise ValueError("Conflicting versions of a research record: " + ", ".join(
            str(path) for path, _ in versions))

    @staticmethod
    def _in_history(record, history):
        prior = record.get("history", [])
        if not isinstance(prior, list) or len(prior) >= len(history):
            return False
        snapshot = {key: value for key, value in record.items() if key != "history"}
        return history[len(prior)] == snapshot and history[:len(prior)] == prior

    def _replace(self, path, data):
        temporary = self._write_temp(data)
        try:
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    def iter_records(self, on_error=None):
        groups = {}
        for directory in self.paths.record_directories():
            for path in json_files(directory, on_error):
                try:
                    record = self._read_record(path)
                except (OSError, ValueError) as exc:
                    if on_error is None:
                        raise
                    on_error(exc)
                    continue
                groups.setdefault(str(record["id"]), []).append((path, record))
        for versions in groups.values():
            try:
                yield self._current_version(versions)
            except ValueError as exc:
                if on_error is None:
                    raise
                on_error(exc)

    def search(self, query):
        return ranked_results(self.search_matches(SearchQuery(query)))

    def search_matches(self, query, *, include_ce=True, on_error=None):
        if not query.terms:
            return
        for path, record in self.iter_records(on_error):
            if (match := query.match(json.dumps(record, ensure_ascii=False))) is not None:
                rank, excerpt = match
                yield rank, {"path": path, "excerpt": _redact(excerpt), "status": record.get("status", "legacy")}
        if not include_ce:
            return
        for directory in ("plans", "solutions", "verification", "ideation"):
            base = self.root / "docs" / directory
            if not base.exists():
                continue
            for path in sorted(base.rglob("*")):
                if not path.is_file() or path.suffix.lower() not in {".json", ".md", ".html"}:
                    continue
                if path.suffix.lower() == ".html":
                    parser = _VisibleText()
                    parser.feed(path.read_text(encoding="utf-8-sig"))
                    text = " ".join(parser.parts)
                else:
                    text = path.read_text(encoding="utf-8-sig")
                if (match := query.match(text)) is not None:
                    rank, excerpt = match
                    yield rank, {"path": path, "excerpt": excerpt}

    def _read_record(self, path):
        if path.resolve() != path:
            raise ValueError(f"Record escapes its storage location: {path}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ValueError(f"Invalid record: {path}") from exc
        if not isinstance(data, dict) or not data.get("title") or not data.get("id"):
            raise ValueError(f"Invalid record: {path}")
        return data

    def _write_temp(self, data):
        self.records.mkdir(parents=True, exist_ok=True)
        path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.records, delete=False, suffix=".tmp"
            ) as stream:
                path = Path(stream.name)
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException:
            if path is not None:
                path.unlink(missing_ok=True)
            raise
        return path


def _safe_value(value):
    if isinstance(value, str):
        return _redact(value)
    if isinstance(value, list):
        return [_safe_value(item) for item in value]
    if isinstance(value, dict):
        return {key: ("[REDACTED]" if _redact(f"{key}=placeholder") != f"{key}=placeholder"
                      else _safe_value(item)) for key, item in value.items()}
    return value
