"""Process saved research checkpoints and expose them to later searches."""

import hashlib
import json
from knowledge_factory.evidence import source_urls, validate_evidence
from knowledge_factory.hooks import CaptureError, _atomic_json, _redact, _session_lock
from knowledge_factory.paths import ProjectPaths
from knowledge_factory.search import SearchQuery, ranked_results
from knowledge_factory.store import KnowledgeStore
from knowledge_factory.summarize import SUMMARY_FIELDS, SummaryError, summarize

_PROCESS_ERRORS = (OSError, ValueError, KeyError, SummaryError, CaptureError)


def pending_directory(root):
    return ProjectPaths(root).pending


def process_pending(root, model="gpt-6.1-terra", effort="low"):
    """Summarize pending checkpoints. Failed entries remain available for retry."""
    store = KnowledgeStore(root)
    failures = []
    processed = []
    items = []
    directories = (store.paths.pending_directories() if store.paths.write_state == store.paths.state
                   else [store.paths.pending])
    for directory in directories:
        for path in directory.glob("*.json"):
            try:
                item = _read_pending(path)
                items.append((item.get("start_offset", 0), path,
                              item.get("window_id", item.get("id", path.stem))))
            except FileNotFoundError:
                continue
            except (OSError, ValueError) as exc:
                failures.append({"path": str(path), "error": str(exc)})
    failed_windows = set()
    for _, path, window in sorted(items, key=lambda entry: (entry[0], str(entry[1]))):
        if window in failed_windows:
            continue
        lock_id = hashlib.sha256(str(window).encode("utf-8")).hexdigest()
        try:
            with _session_lock(root, "queue-" + lock_id, timeout=130, state=store.paths.write_state):
                try:
                    item = _read_pending(path)
                except FileNotFoundError:
                    continue
                try:
                    changed = _process_checkpoint(store, window, item, model, effort)
                except _PROCESS_ERRORS as exc:
                    _atomic_json(path, {**item, "error": _redact(str(exc))})
                    raise
                path.unlink()
                if changed:
                    processed.append(item["id"])
        except _PROCESS_ERRORS as exc:
            failed_windows.add(window)
            failures.append({"path": str(path), "error": str(exc)})
    return {"processed": processed, "failures": failures}


def _process_checkpoint(store, window, item, model, effort):
    version = store._get_version(window)
    previous = version[1] if version else {}
    processed_ids = previous.get("processed_checkpoint_ids", [])
    if item["id"] in processed_ids:
        return False

    content = [_redact(block) for block in item["content"]]
    prior_summary = {key: _sanitize(previous[key]) for key in SUMMARY_FIELDS if key in previous}
    question = _redact(item.get("question") or prior_summary.get("question", ""))
    closed = item.get("event") == "ResearchEnd"
    checked = item.get("evidence_version") == 1
    evidence = content + prior_summary.get("finding_evidence", [])
    observed = sorted(set(source_urls(evidence + prior_summary.get("sources", [])))
                      | set(previous.get("observed_sources", [])))
    required = sorted(set(item.get("required_sources", [])) | set(previous.get("required_sources", [])))

    if closed and not content and previous.get("source_status"):
        result = prior_summary
    else:
        if checked and not evidence:
            raise SummaryError("The investigation ended without any captured evidence")
        sections = []
        if question:
            sections.append("Research question:\n" + question)
        if prior_summary:
            sections.append("Earlier research summary:\n" + json.dumps(prior_summary, ensure_ascii=False))
        sections.append("New evidence:\n" + "\n".join(content))
        if required:
            sections.append("Explicitly cited sources:\n" + "\n".join(required))
        result = {key: _sanitize(value) for key, value in
                  summarize("\n\n".join(sections), model=model, effort=effort).items()}
    if checked:
        validate_evidence(result, evidence, observed, required)
        if question:
            result["question"] = question
        result.update(observed_sources=observed, required_sources=required,
                      source_status="captured" if observed else "none_observed")

    capture = {key: item.get(key) for key in ("session_id", "event", "start_offset", "end_offset")}
    result.update(id=window, capture=capture, processed_checkpoint_ids=processed_ids + [item["id"]],
                  checkpoints=[*previous.get("checkpoints", []), {"id": item["id"], **capture}],
                  status=("complete" if closed else "in_progress") if checked else "legacy")
    if version:
        store.update(version[0], result, expected=previous)
    else:
        store.capture(result)
    return True


def _sanitize(value):
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return _redact(value)


def search_pending(root, query):
    """Find matching unprocessed evidence without presenting it as a summary."""
    return ranked_results(search_pending_matches(root, SearchQuery(query)))


def search_pending_matches(root, query, on_error=None):
    if not query.terms:
        return
    for path, item in iter_pending(root, on_error):
        text = "\n".join([_redact(item.get("question", "")), *(_redact(block) for block in item["content"])])
        if (match := query.match(text)) is not None:
            rank, excerpt = match
            yield rank, {**pending_info(path, item), "excerpt": excerpt}


def iter_pending(root, on_error=None):
    for directory in ProjectPaths(root).pending_directories():
        for path in sorted(directory.glob("*.json")):
            try:
                item = _read_pending(path)
            except FileNotFoundError:
                continue
            except (OSError, ValueError) as exc:
                if on_error is None:
                    raise
                on_error(exc)
                continue
            yield path, item


def pending_info(path, item):
    result = {"path": path, "pending": True,
              "status": "needs_attention" if item.get("error") else "pending"}
    if item.get("error"):
        result["reason"] = _redact(item["error"])
    return result


def _read_pending(path):
    if path.resolve() != path:
        raise ValueError(f"Checkpoint escapes its storage location: {path}")
    try:
        item = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Invalid checkpoint: {path}") from exc
    if (not isinstance(item, dict) or not isinstance(item.get("content"), list)
            or not all(isinstance(block, str) for block in item["content"])):
        raise ValueError(f"Invalid checkpoint: {path}")
    return item


