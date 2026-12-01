import json
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from knowledge_factory import hooks


class HookTests(unittest.TestCase):
    def setUp(self):
        scheduler = patch("knowledge_factory.hooks._schedule_processing")
        self.schedule = scheduler.start()
        self.addCleanup(scheduler.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.transcript = self.root / "transcript.jsonl"
        self.transcript.write_text("", encoding="utf-8")
        self.event = {
            "session_id": "test-session",
            "turn_id": "turn-1",
            "transcript_path": str(self.transcript),
            "cwd": str(self.root),
            "hook_event_name": "PreCompact",
        }

    def tearDown(self):
        self.tmp.cleanup()

    def append(self, text):
        item = {"type": "response_item", "payload": {
            "type": "message", "role": "assistant",
            "content": [{"type": "output_text", "text": text}]}}
        with self.transcript.open("a", encoding="utf-8") as output:
            output.write(json.dumps(item, ensure_ascii=False) + "\n")

    def test_precompact_saves_scoped_delta_once_and_redacts_keys(self):
        self.append("이전 대화는 보관하지 않는다")
        hooks.start(self.root, self.event["session_id"], self.transcript)
        self.append('조사 결과: 새 기능 가능. API_KEY=sk-test-secret123 {"access_token": "hidden-token"} ghp_abcdefghijk')
        first = hooks.handle_event(self.event, self.root)
        second = hooks.handle_event(self.event, self.root)
        self.assertEqual(first["saved"], 1)
        self.assertEqual(second["saved"], 0)
        pending = list((self.root / ".context/compound-engineering/knowledge-factory/pending").glob("*.json"))
        self.assertEqual(len(pending), 1)
        content = pending[0].read_text(encoding="utf-8")
        self.assertIn("조사 결과", content)
        self.assertNotIn("이전 대화", content)
        self.assertNotIn("sk-test-secret123", content)
        self.assertNotIn("hidden-token", content)
        self.assertNotIn("ghp_abcdefghijk", content)

    def test_end_saves_before_deactivating(self):
        hooks.start(self.root, self.event["session_id"], self.transcript)
        self.append("검증 후 중단한 이유")
        result = hooks.end(self.root, self.event["session_id"], self.transcript)
        self.assertEqual(result["saved"], 1)
        self.assertEqual(hooks.handle_event(self.event, self.root)["saved"], 0)

    def test_simultaneous_hooks_do_not_duplicate_data(self):
        hooks.start(self.root, self.event["session_id"], self.transcript)
        self.append("한 번만 기록해야 하는 결과")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: hooks.handle_event(self.event, self.root), range(2)))
        self.assertEqual(sum(result["saved"] for result in results), 1)

    def test_missing_or_bad_transcript_is_reported_and_marker_kept(self):
        hooks.start(self.root, self.event["session_id"], self.transcript)
        self.transcript.write_text("{broken", encoding="utf-8")
        with self.assertRaises(hooks.CaptureError):
            hooks.handle_event(self.event, self.root)
        self.event["transcript_path"] = None
        with self.assertRaises(hooks.CaptureError):
            hooks.handle_event(self.event, self.root)

    def test_unmarked_events_are_ignored(self):
        self.append("unmarked")
        self.assertEqual(hooks.handle_event(self.event, self.root)["saved"], 0)

    def test_paths_and_sessions_cannot_escape_workspace(self):
        with self.assertRaises(hooks.CaptureError):
            hooks.start(self.root, "../other", self.transcript)
        self.event["cwd"] = str(self.root.parent)
        with self.assertRaises(hooks.CaptureError):
            hooks.handle_event(self.event, self.root)

    def test_unsupported_event_format_is_reported(self):
        hooks.start(self.root, self.event["session_id"], self.transcript)
        self.transcript.write_text('{"unknown": "schema"}\n', encoding="utf-8")
        with self.assertRaises(hooks.CaptureError):
            hooks.handle_event(self.event, self.root)

    def test_observed_codex_metadata_and_custom_output(self):
        hooks.start(self.root, self.event["session_id"], self.transcript)
        events = [
            {"type": "token_usage_record", "payload": {}},
            {"type": "world_state", "payload": {}},
            {"type": "response_item", "payload": {
                "type": "custom_tool_call_output",
                "output": [{"type": "text", "text": "synthetic result"}]}},
        ]
        with self.transcript.open("a", encoding="utf-8") as output:
            for event in events:
                output.write(json.dumps(event) + "\n")
        self.assertEqual(hooks.end(self.root, self.event["session_id"], self.transcript)["saved"], 1)
        pending = list((self.root / ".context/compound-engineering/knowledge-factory/pending").glob("*.json"))
        self.assertIn("synthetic result", pending[0].read_text(encoding="utf-8"))

    def test_precompact_capture_error_stops_compaction(self):
        output = io.StringIO()
        with patch("knowledge_factory.hooks._project_root", return_value=self.root), \
             patch("knowledge_factory.hooks.handle_event", side_effect=hooks.CaptureError("bad")), \
             patch("sys.argv", ["hooks", "hook"]), \
             patch("sys.stdin", io.StringIO(json.dumps(self.event))), redirect_stdout(output):
            hooks.main()
        self.assertFalse(json.loads(output.getvalue())["continue"])


if __name__ == "__main__":
    unittest.main()
