import json
import tempfile
import unittest
from pathlib import Path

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

    def test_old_lock_file_does_not_block_record_update(self):
        path = self.store.capture({"title": "one"})
        path.with_suffix(".lock").write_text("stale", encoding="utf-8")
        self.store.update(path, {"summary": "updated"})
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["summary"], "updated")


if __name__ == "__main__":
    unittest.main()
