"""Command line access for the knowledge factory."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from knowledge_factory.paths import project_root
from knowledge_factory.hooks import CaptureError, _redact
from knowledge_factory.queue import iter_pending, pending_info, process_pending, search_pending_matches
from knowledge_factory.search import SearchQuery, ranked_results
from knowledge_factory.store import KnowledgeStore


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    find = sub.add_parser("search")
    find.add_argument("query")
    find.add_argument("--records-only", action="store_true", help="Exclude CE documents")
    catalog = sub.add_parser("catalog")
    for command in (find, catalog):
        command.add_argument("--project", type=Path, help="Root of the project to read")
    update = sub.add_parser("update")
    update.add_argument("path")
    update.add_argument("changes", help="JSON object of corrected fields")
    process = sub.add_parser("process")
    process.add_argument("--model")
    process.add_argument("--effort")
    args = parser.parse_args()
    try:
        if args.action in {"search", "catalog"} and args.project is not None:
            root = args.project.resolve()
            if not root.is_dir():
                raise ValueError(f"Project directory does not exist: {root}")
        else:
            root = project_root()
        if args.action in {"search", "catalog"}:
            return _lookup(root, args)
        elif args.action == "update":
            changes = json.loads(args.changes)
            if not isinstance(changes, dict):
                raise ValueError("Changes must be a JSON object")
            print(KnowledgeStore(root).update(args.path, changes))
        else:
            config_path = root / ".compound-engineering" / "knowledge-factory.json"
            config = json.loads(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
            result = process_pending(
                root,
                model=args.model or config.get("model", "gpt-6.1-terra"),
                effort=args.effort or config.get("effort", "low"),
            )
            print(json.dumps(result, ensure_ascii=False))
            if result["failures"]:
                return 1
    except (CaptureError, OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"Knowledge Factory: {exc}", file=sys.stderr)
        return 1
    return 0


def _lookup(root, args):
    errors = []
    store = KnowledgeStore(root)
    if args.action == "search":
        query = SearchQuery(args.query)
        sources = (search_pending_matches(root, query, errors.append),
                   store.search_matches(query, include_ce=not args.records_only, on_error=errors.append))
    else:
        sources = (_catalog_pending(root, errors.append), _catalog_records(store, errors.append))
    results = []
    for source in sources:
        try:
            results.extend(source)
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
            errors.append(exc)
    if args.action == "search":
        results = ranked_results(results)
    print(json.dumps(results, ensure_ascii=False, default=str))
    for error in errors:
        print(f"Knowledge Factory: {error}", file=sys.stderr)
    return int(bool(errors))


def _catalog_pending(root, on_error):
    for path, item in iter_pending(root, on_error):
        yield {**pending_info(path, item), "question": _redact(item.get("question", "")),
               "summary": _redact(next(iter(item["content"]), ""))[:240]}


def _catalog_records(store, on_error):
    for path, record in store.iter_records(on_error):
        yield {"path": path, "title": _redact(record["title"]), "question": _redact(record.get("question", "")),
               "summary": _redact(record.get("summary", "")), "status": record.get("status", "legacy"),
               "source_status": record.get("source_status")}


if __name__ == "__main__":
    sys.exit(main())
