"""Process saved research checkpoints and expose them to later searches."""

import json
from pathlib import Path

from knowledge_factory.hooks import CaptureError, _session_lock
from knowledge_factory.store import KnowledgeStore
from knowledge_factory.summarize import SummaryError, summarize


def pending_directory(root):
    return Path(root) / ".context" / "compound-engineering" / "knowledge-factory" / "pending"


def process_pending(root, model="gpt-6.1-terra", effort="low"):
    """Summarize pending checkpoints. Failed entries remain available for retry."""
    directory = pending_directory(root)
    failures = []
    processed = []
    if not directory.exists():
        return {"processed": processed, "failures": failures}
    for path in sorted(directory.glob("*.json")):
        try:
            with _session_lock(root, "queue-" + path.stem):
                if not path.exists():
                    continue
                item = json.loads(path.read_text(encoding="utf-8"))
                content = item.get("content")
                if not isinstance(content, list) or not all(isinstance(x, str) for x in content):
                    raise ValueError("Invalid pending content")
                result = summarize("\n".join(content), model=model, effort=effort)
                result["id"] = item["id"]
                result["capture"] = {key: item.get(key) for key in
                                     ("session_id", "event", "start_offset", "end_offset")}
                KnowledgeStore(root).capture(result)
                path.unlink()
                processed.append(item["id"])
        except (OSError, ValueError, KeyError, SummaryError, CaptureError) as exc:
            failures.append({"path": str(path), "error": str(exc)})
    return {"processed": processed, "failures": failures}


def search_pending(root, query):
    """Find matching unprocessed evidence without presenting it as a summary."""
    terms = str(query).casefold().split()
    if not terms:
        return []
    results = []
    for path in sorted(pending_directory(root).glob("*.json")):
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        text = "\n".join(item["content"])
        if all(term in text.casefold() for term in terms):
            results.append({"path": path, "excerpt": text[:300], "pending": True})
    return results


