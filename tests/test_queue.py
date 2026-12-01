import json
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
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

    @patch("knowledge_factory.queue.summarize")
    def test_later_checkpoint_receives_previous_window_summary(self, summarize):
        self.path.write_text(json.dumps({"id": "first", "window_id": "window1",
                                        "start_offset": 0, "content": ["source: https://example.test"]}),
                             encoding="utf-8")
        summarize.return_value = {"title": "Research", "summary": "source: https://example.test"}
        process_pending(self.root)
        self.path.write_text(json.dumps({"id": "second", "window_id": "window1",
                                        "start_offset": 10, "content": ["result: works"]}),
                             encoding="utf-8")
        process_pending(self.root)
        self.assertIn("https://example.test", summarize.call_args.args[0])
        self.assertIn("result: works", summarize.call_args.args[0])

    @patch("knowledge_factory.queue.summarize")
    def test_old_pending_credentials_are_redacted_before_model_call(self, summarize):
        self.path.write_text(json.dumps({"id": "one", "content": ["AWS_SECRET_ACCESS_KEY=synthetic-secret-value"]}), encoding="utf-8")
        summarize.return_value = {"title": "Research", "summary": "safe"}
        process_pending(self.root)
        self.assertNotIn("synthetic-secret-value", summarize.call_args.args[0])

    def test_overlapping_workers_process_later_window_checkpoint(self):
        self.path.write_text(json.dumps({"id": "first", "window_id": "window1",
                                        "start_offset": 0, "content": ["source"]}), encoding="utf-8")
        entered = threading.Event()
        release = threading.Event()
        def fake_summary(text, **kwargs):
            if "source" in text and "result" not in text:
                entered.set()
                release.wait(10)
            return {"title": "Research", "summary": text}
        with patch("knowledge_factory.queue.summarize", side_effect=fake_summary):
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(process_pending, self.root)
                self.assertTrue(entered.wait(5))
                second_path = self.pending / "two.json"
                second_path.write_text(json.dumps({"id": "second", "window_id": "window1",
                                                   "start_offset": 10, "content": ["result"]}),
                                       encoding="utf-8")
                second = pool.submit(process_pending, self.root)
                time.sleep(2.3)
                release.set()
                first.result()
                second.result()
        self.assertFalse(list(self.pending.glob("*.json")))


if __name__ == "__main__":
    unittest.main()
