import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from knowledge_factory.queue import pending_directory, process_pending, search_pending
from knowledge_factory.store import KnowledgeStore
from knowledge_factory.summarize import SummaryError


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pending = pending_directory(self.root)
        self.pending.mkdir(parents=True)
        self.path = self.pending / "one.json"
        self.path.write_text(json.dumps({"id": "one", "content": ["한글 source"]}), encoding="utf-8")

    @patch("knowledge_factory.queue.summarize")
    def test_success_moves_to_searchable_record(self, summarize):
        summarize.return_value = {"title": "한글 조사", "summary": "source"}
        result = process_pending(self.root)
        self.assertEqual(result["processed"], ["one"])
        self.assertFalse(self.path.exists())
        self.assertEqual(len(list((self.root / "docs" / "knowledge").glob("*.json"))), 1)

    @patch("knowledge_factory.queue.summarize", side_effect=SummaryError("unavailable"))
    def test_failure_keeps_pending_searchable(self, summarize):
        result = process_pending(self.root)
        self.assertEqual(len(result["failures"]), 1)
        self.assertTrue(self.path.exists())
        self.assertTrue(search_pending(self.root, "한글")[0]["pending"])

    @patch("knowledge_factory.queue.summarize")
    def test_retry_then_search(self, summarize):
        summarize.side_effect = [SummaryError("temporary"), {"title": "한글", "summary": "확인"}]
        self.assertEqual(len(process_pending(self.root)["failures"]), 1)
        self.assertEqual(process_pending(self.root)["processed"], ["one"])
        self.assertEqual(len(KnowledgeStore(self.root).search("한글")), 1)


if __name__ == "__main__":
    unittest.main()
