import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from knowledge_factory.paths import ProjectPaths
from knowledge_factory.store import KnowledgeStore


class KnowledgeStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = KnowledgeStore(self.root)

    def test_capture_search_and_preserve_history(self):
        path = self.store.capture({
            "title": "카탈로그 테스트",
            "summary": "독립 서버에서 확인함",
            "sources": ["docs/verification/proof.md"],
            "environment": "독립 서버",
        })
        self.assertTrue(path.is_file())
        self.assertEqual(self.store.search("카탈로그")[0]["path"], path)
        self.store.update(path, {"summary": "데스크톱에서도 확인함", "environment": "Desktop"})
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["summary"], "데스크톱에서도 확인함")
        self.assertEqual(data["history"][0]["summary"], "독립 서버에서 확인함")
        self.assertEqual(data["history"][0]["environment"], "독립 서버")
        self.assertEqual(data["sources"], ["docs/verification/proof.md"])

    def test_searches_existing_ce_files_and_ignores_html_markup(self):
        plans = self.root / "docs" / "plans"
        plans.mkdir(parents=True)
        (plans / "plan.md").write_text("# 훅 조사\nPreCompact 검증", encoding="utf-8")
        ideas = self.root / "docs" / "ideation"
        ideas.mkdir()
        (ideas / "idea.html").write_text("<style>hiddenword</style><h1>지식 검색</h1>", encoding="utf-8")
        self.assertEqual(len(self.store.search("PreCompact")), 1)
        self.assertEqual(len(self.store.search("지식")), 1)
        self.assertEqual(self.store.search("hiddenword"), [])
        self.assertEqual(self.store.search("없는 단어"), [])

    def test_duplicate_ids_do_not_overwrite_and_update_stays_in_store(self):
        first = self.store.capture({"title": "one", "id": "same"})
        second = self.store.capture({"title": "two", "id": "same"})
        self.assertEqual(first, second)
        self.assertEqual(json.loads(first.read_text(encoding="utf-8"))["title"], "one")
        with self.assertRaises(ValueError):
            self.store.update(self.root / "outside.json", {"title": "x"})

    def test_corrupt_document_reports_error(self):
        path = self.store.capture({"title": "one"})
        path.write_text("{", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.search("one")

    def test_empty_query_is_empty(self):
        self.assertEqual(self.store.search(" "), [])

    def test_search_matches_text_without_topic_aliases(self):
        english = self.store.capture({"title": "AI adoption and industry developments"})
        korean = self.store.capture({"title": "AI 트렌드와 도입 사례"})
        self.store.capture({"title": "Email adoption and industry developments"})
        self.assertEqual([match["path"] for match in self.store.search("AI adoption")],
                         [english])
        self.assertEqual([match["path"] for match in self.store.search("AI 트렌드")],
                         [korean])
        self.assertEqual(self.store.search("인공지능 트랜드"), [])

    def test_search_tolerates_a_typo_in_a_korean_word(self):
        path = self.store.capture({"title": "카탈로그 검증"})
        self.assertEqual([match["path"] for match in self.store.search("카탈로구 검증")], [path])
        self.assertEqual(self.store.search("카탈로구 배포"), [])

    def test_search_still_matches_separated_phrase_words(self):
        path = self.store.capture({"title": "Enterprise teams decreased spending"})
        self.assertEqual([match["path"] for match in self.store.search("enterprise spending")],
                         [path])

    def test_excerpt_keeps_match_after_unicode_expansion(self):
        self.store.capture({"title": "ß " * 180 + "재사용 검증"})
        [match] = self.store.search("재사용 검증")
        self.assertIn("재사용 검증", match["excerpt"])

    def test_old_lock_file_does_not_block_record_update(self):
        path = self.store.capture({"title": "one"})
        path.with_suffix(".lock").write_text("stale", encoding="utf-8")
        self.store.update(path, {"summary": "updated"})
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["summary"], "updated")

    def test_write_probe_attempts_a_protected_directory_once(self):
        with patch.object(Path, "open", side_effect=PermissionError("sandbox denied write")) as attempt:
            self.assertFalse(ProjectPaths._can_write(self.root))
        attempt.assert_called_once()

    def test_completed_record_requires_new_evidence_to_change_a_conclusion(self):
        path = self.store.capture({"id": "one", "title": "Command test", "summary": "Initial result",
                                   "status": "complete", "sources": ["https://example.test/old"]})
        with self.assertRaisesRegex(ValueError, "evidence excerpts"):
            self.store.update(path, {"summary": "Unverified change", "sources": []})
        self.assertEqual(self.store.get("one")["summary"], "Initial result")

        source = "https://example.test/new"
        changes = {"summary": "New exit status", "scope": "Same CLI and environment",
                   "findings": ["Exit status was 2"], "finding_evidence": [f"Status: 2. See {source}"],
                   "sources": [source], "metadata": {"access_token": "synthetic-private-value"}}
        self.store.update(path, changes)
        self.store.update(path, changes)
        record = self.store.get("one")
        self.assertEqual(record["status"], "complete")
        self.assertEqual(record["sources"], [source])
        self.assertEqual([entry["sources"] for entry in record["history"]], [["https://example.test/old"]])
        self.assertNotIn("synthetic-private-value", path.read_text(encoding="utf-8"))

    def test_records_and_legacy_history_are_shared_only_by_linked_worktrees(self):
        main, linked, other = (self.root / name for name in ("main", "linked tree", "other"))
        for command in (
            ["init", "-q", str(main)],
            ["-C", str(main), "-c", "user.name=Test", "-c", "user.email=test@example.test",
             "commit", "-qm", "Initial", "--allow-empty"],
            ["-C", str(main), "worktree", "add", "-q", "--detach", str(linked)],
            ["clone", "-q", str(main), str(other)],
        ):
            subprocess.run(["git", *command], check=True, capture_output=True)

        first, second = KnowledgeStore(main), KnowledgeStore(linked)
        path = first.capture({"id": "fresh", "title": "Shared discovery"})
        self.assertEqual(second.search("Shared discovery")[0]["path"], path)
        self.assertEqual(KnowledgeStore(other).search("Shared discovery"), [])
        self.assertFalse(path.is_relative_to(main / "docs"))
        self.assertFalse(path.is_relative_to(linked))

        for root, identifier in ((main, "legacy-main"), (linked, "legacy-linked")):
            directory = root / "docs" / "knowledge"
            directory.mkdir(parents=True)
            filename = hashlib.sha256(identifier.encode()).hexdigest() + ".json"
            (directory / filename).write_text(json.dumps({
                "id": identifier, "title": "Legacy discovery", "summary": "initial",
                "sources": ["https://example.test/old"],
            }), encoding="utf-8")
        paths = [match["path"] for match in first.search("Legacy discovery")]
        self.assertEqual(len(paths), 2)
        self.assertEqual(len(second.search("Legacy discovery")), 2)
        original = next(path for path in paths if path.is_relative_to(main))
        updated = second.update(original, {"summary": "updated", "sources": ["https://example.test/new"]})
        self.assertTrue(original.exists())
        visible = {updated, *(path for path in paths if path != original)}
        for store in (first, second):
            self.assertEqual({match["path"] for match in store.search("Legacy discovery")}, visible)
        current = first.get("legacy-main")
        self.assertEqual(current["sources"], ["https://example.test/new"])
        self.assertEqual(current["history"][0]["sources"], ["https://example.test/old"])
        with patch("knowledge_factory.paths.ProjectPaths._can_write", return_value=False):
            limited = KnowledgeStore(linked)
            local = limited.capture({"id": "restricted", "title": "Restricted Desktop evidence"})
            self.assertTrue(local.is_relative_to(linked))
            changed = limited.update(updated, {"summary": "updated from restricted checkout"})
            self.assertTrue(changed.is_relative_to(linked))
            self.assertEqual(KnowledgeStore(main).get("legacy-main")["summary"],
                             "updated from restricted checkout")
        self.assertEqual(first.search("Restricted Desktop evidence")[0]["path"], local)
        self.assertEqual(KnowledgeStore(other).search("Restricted Desktop evidence"), [])
        duplicate = linked / "docs" / "knowledge" / original.name
        duplicate.write_text(json.dumps({"id": "legacy-main", "title": "Diverged"}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            first.get("legacy-main")


if __name__ == "__main__":
    unittest.main()
