"""Persist research records and find relevant CE artifacts."""

import copy
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import tempfile
import time
import uuid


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
    """Keep records under a project root and search their original sources."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.records = self.root / "docs" / "knowledge"

    def capture(self, record):
        if not isinstance(record, dict) or not record.get("title"):
            raise ValueError("A record requires a title")
        self.records.mkdir(parents=True, exist_ok=True)
        data = copy.deepcopy(record)
        identifier = str(data.setdefault("id", uuid.uuid4().hex))
        if not identifier:
            raise ValueError("A record id cannot be empty")
        name = hashlib.sha256(identifier.encode("utf-8")).hexdigest()
        path = self.records / (name + ".json")
        data.setdefault("history", [])
        temporary = self._write_temp(data)
        try:
            try:
                os.link(temporary, path)
            except FileExistsError:
                # A repeated event must not rewrite an existing record.
                pass
        finally:
            temporary.unlink(missing_ok=True)
        return path

    def update(self, path, changes):
        path = Path(path).resolve()
        if path.parent != self.records.resolve() or path.suffix != ".json":
            raise ValueError("Record must be inside the knowledge store")
        lock = path.with_suffix(".lock")
        deadline = time.monotonic() + 5
        while True:
            try:
                descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(descriptor)
                break
            except FileExistsError:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Record is locked")
                time.sleep(0.05)
        try:
            data = self._read_record(path)
            previous = {key: value for key, value in data.items() if key != "history"}
            history = data.get("history", [])
            if not isinstance(history, list):
                raise ValueError(f"Invalid history in {path}")
            if "id" in changes and changes["id"] != data["id"]:
                raise ValueError("A record id cannot change")
            if "history" in changes:
                raise ValueError("History is managed by the store")
            data.update(copy.deepcopy(changes))
            data["history"] = history + [previous]
            temporary = self._write_temp(data)
            try:
                os.replace(temporary, path)
            finally:
                temporary.unlink(missing_ok=True)
        finally:
            lock.unlink(missing_ok=True)
        return path

    def search(self, query):
        terms = str(query).casefold().split()
        if not terms:
            return []
        results = []
        for directory in ("knowledge", "plans", "solutions", "verification", "ideation"):
            base = self.root / "docs" / directory
            if not base.exists():
                continue
            for path in sorted(base.rglob("*")):
                if not path.is_file() or path.suffix.lower() not in {".json", ".md", ".html"}:
                    continue
                if directory == "knowledge" and path.suffix.lower() == ".json":
                    text = json.dumps(self._read_record(path), ensure_ascii=False)
                elif path.suffix.lower() == ".html":
                    parser = _VisibleText()
                    parser.feed(path.read_text(encoding="utf-8-sig"))
                    text = " ".join(parser.parts)
                else:
                    text = path.read_text(encoding="utf-8-sig")
                folded = text.casefold()
                if all(term in folded for term in terms):
                    results.append({"path": path, "excerpt": self._excerpt(text, terms[0])})
        return results

    def _read_record(self, path):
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

    @staticmethod
    def _excerpt(text, term):
        normalized = " ".join(text.split())
        position = normalized.casefold().find(term)
        start = max(0, position - 100)
        return normalized[start : start + 300]
