"""Process saved research checkpoints and expose them to later searches."""

import hashlib
import json
from knowledge_factory.hooks import CaptureError, _redact, _session_lock
from knowledge_factory.paths import ProjectPaths
from knowledge_factory.search import SearchQuery, ranked_results
from knowledge_factory.store import KnowledgeStore
from knowledge_factory.summarize import SummaryError, summarize


def pending_directory(root):
    return ProjectPaths(root).pending


def process_pending(root, model="gpt-6.1-terra", effort="low"):
    """Summarize pending checkpoints. Failed entries remain available for retry."""
    store = KnowledgeStore(root)
    failures = []
    processed = []
    items = []
    for directory in store.paths.pending_directories():
        for path in directory.glob("*.json"):
            try:
                item = _read_pending(path)
                items.append((item.get("start_offset", 0), path, item))
            except FileNotFoundError:
                continue
            except (OSError, ValueError) as exc:
                failures.append({"path": str(path), "error": str(exc)})
    failed_windows = set()
    for _, path, item in sorted(items, key=lambda entry: (entry[0], str(entry[1]))):
        window = item.get("window_id", item.get("id", path.stem))
        if window in failed_windows:
            continue
        lock_id = hashlib.sha256(str(window).encode("utf-8")).hexdigest()
        try:
            with _session_lock(root, "queue-" + lock_id, timeout=130, state=store.paths.state):
                if not path.exists():
                    continue
                item = _read_pending(path)
                content = item.get("content")
                if not isinstance(content, list) or not all(isinstance(x, str) for x in content):
                    raise ValueError("Invalid pending content")
                version = store._get_version(window)
                previous = version[1] if version else None
                processed_ids = previous.get("processed_checkpoint_ids", []) if previous else []
                if item["id"] in processed_ids:
                    path.unlink()
                    continue
                context = "\n".join(content)
                if previous:
                    prior_summary = {
                        key: value for key, value in previous.items()
                        if key not in {"history", "processed_checkpoint_ids"}
                    }
                    context = ("Earlier research summary:\n"
                               + json.dumps(prior_summary, ensure_ascii=False)
                               + "\nNew evidence:\n" + context)
                result = summarize(_redact(context), model=model, effort=effort)
                result["id"] = window
                result["capture"] = {key: item.get(key) for key in
                                     ("session_id", "event", "start_offset", "end_offset")}
                result["processed_checkpoint_ids"] = processed_ids + [item["id"]]
                if previous:
                    store.update(version[0], result, expected=previous)
                else:
                    store.capture(result)
                path.unlink()
                processed.append(item["id"])
        except (OSError, ValueError, KeyError, SummaryError, CaptureError) as exc:
            failed_windows.add(window)
            failures.append({"path": str(path), "error": str(exc)})
    return {"processed": processed, "failures": failures}


def search_pending(root, query):
    """Find matching unprocessed evidence without presenting it as a summary."""
    return ranked_results(search_pending_matches(root, SearchQuery(query)))


def search_pending_matches(root, query):
    if not query.terms:
        return
    for directory in ProjectPaths(root).pending_directories():
        for path in sorted(directory.glob("*.json")):
            try:
                item = _read_pending(path)
            except FileNotFoundError:
                continue
            text = "\n".join(item["content"])
            if (match := query.match(text)) is not None:
                rank, excerpt = match
                yield rank, {"path": path, "excerpt": excerpt, "pending": True}


def _read_pending(path):
    if path.resolve() != path:
        raise ValueError(f"Checkpoint escapes its storage location: {path}")
    item = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(item, dict):
        raise ValueError(f"Invalid checkpoint: {path}")
    return item


