"""Command line access for the knowledge factory."""

import argparse
from itertools import chain
import json
from pathlib import Path
import subprocess
import sys

from knowledge_factory.queue import process_pending, search_pending_matches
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
    find.add_argument("--project", type=Path, help="Root of the project to search")
    update = sub.add_parser("update")
    update.add_argument("path")
    update.add_argument("changes", help="JSON object of corrected fields")
    process = sub.add_parser("process")
    process.add_argument("--model")
    process.add_argument("--effort")
    args = parser.parse_args()
    try:
        if args.action == "search" and args.project is not None:
            root = args.project.resolve()
            if not root.is_dir():
                raise ValueError(f"Project directory does not exist: {root}")
        else:
            root = Path(subprocess.check_output(
                ["git", "rev-parse", "--show-toplevel"], text=True
            ).strip())
        if args.action == "search":
            query = SearchQuery(args.query)
            matches = ranked_results(chain(search_pending_matches(root, query),
                                           KnowledgeStore(root).search_matches(query)))
            print(json.dumps(matches, ensure_ascii=False, default=str))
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
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"Knowledge Factory: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
