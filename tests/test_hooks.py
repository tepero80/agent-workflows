import json
import io
import os
import subprocess
import sys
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

    def test_existing_marker_without_window_id_keeps_one_window(self):
        hooks.start(self.root, self.event["session_id"], self.transcript)
        marker = hooks._marker_path(self.root, self.event["session_id"])
        original = json.loads(marker.read_text(encoding="utf-8"))
        original.pop("window_id")
        marker.write_text(json.dumps(original), encoding="utf-8")
        self.append("first observation")
        hooks.handle_event(self.event, self.root)
        self.append("second observation")
        hooks.end(self.root, self.event["session_id"], self.transcript)
        directory = self.root / ".context/compound-engineering/knowledge-factory/pending"
        records = [json.loads(path.read_text(encoding="utf-8")) for path in directory.glob("*.json")]
        self.assertEqual(len(records), 3)
        self.assertEqual(len({record["window_id"] for record in records}), 1)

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
                "output": [{"type": "input_text", "text": "synthetic input"},
                           {"type": "output_text", "text": "synthetic result"}]}},
        ]
        with self.transcript.open("a", encoding="utf-8") as output:
            for event in events:
                output.write(json.dumps(event) + "\n")
        self.assertEqual(hooks.end(self.root, self.event["session_id"], self.transcript)["saved"], 1)
        pending = list((self.root / ".context/compound-engineering/knowledge-factory/pending").glob("*.json"))
        saved = "\n".join(path.read_text(encoding="utf-8") for path in pending)
        self.assertIn("synthetic result", saved)
        self.assertIn("synthetic input", saved)

    def test_end_writes_a_final_checkpoint_even_after_precompact_saved_all_text(self):
        hooks.start(self.root, self.event["session_id"], self.transcript)
        self.append("source https://example.test/guide")
        hooks.handle_event(self.event, self.root)
        hooks.end(self.root, self.event["session_id"], self.transcript)
        directory = self.root / ".context/compound-engineering/knowledge-factory/pending"
        items = {item["event"]: item for item in
                 (json.loads(path.read_text(encoding="utf-8")) for path in directory.glob("*.json"))}
        self.assertEqual(items["ResearchEnd"]["content"], [])
        self.assertEqual(items["PreCompact"]["end_offset"], items["ResearchEnd"]["start_offset"])

    def test_second_redaction_preserves_public_evidence_and_removes_url_credentials(self):
        original = ('API_KEY=synthetic-key\nPublic source: https://example.test/handbook\n'
                    'Private link: https://test:synthetic(pass)word@example.test/guide?sig=synthetic-signature')
        redacted = hooks._redact(original)
        self.assertEqual(hooks._redact(redacted), redacted)
        self.assertIn("https://example.test/handbook", redacted)
        for sensitive in ("synthetic-key", "synthetic(pass)word", "synthetic-signature"):
            self.assertNotIn(sensitive, redacted)

    def test_inter_agent_metadata_does_not_interrupt_capture(self):
        hooks.start(self.root, self.event["session_id"], self.transcript)
        self.append("first research observation")
        with self.transcript.open("a", encoding="utf-8") as output:
            output.write(json.dumps({"type": "inter_agent_communication_metadata", "payload": {}}) + "\n")
        self.append("second research observation")
        self.assertEqual(hooks.end(self.root, self.event["session_id"], self.transcript)["saved"], 1)
        pending = list((self.root / ".context/compound-engineering/knowledge-factory/pending").glob("*.json"))
        saved = "\n".join(path.read_text(encoding="utf-8") for path in pending)
        self.assertIn("first research observation", saved)
        self.assertIn("second research observation", saved)

    def test_aws_and_basic_credentials_are_redacted_before_storage(self):
        hooks.start(self.root, self.event["session_id"], self.transcript)
        self.append('AWS_SECRET_ACCESS_KEY=synthetic-secret-value Authorization: Basic c3ludGhldGljOnRlc3Q=\n{"password": "alpha beta"}')
        hooks.end(self.root, self.event["session_id"], self.transcript)
        pending = list((self.root / ".context/compound-engineering/knowledge-factory/pending").glob("*.json"))
        saved = pending[0].read_text(encoding="utf-8")
        self.assertNotIn("synthetic-secret-value", saved)
        self.assertNotIn("c3ludGhldGljOnRlc3Q=", saved)
        self.assertNotIn("alpha", saved)
        self.assertNotIn("beta", saved)

    def test_multiline_and_escaped_credentials_are_fully_redacted(self):
        self.assertNotIn("second", hooks._redact('password="first\\\"second"'))
        self.assertNotIn("second", hooks._redact('password="first\nsecond"'))
        self.assertNotIn("nested-secret", hooks._redact('password={"nested":"nested-secret"}'))
        self.assertNotIn("synthetic-secret", hooks._redact(r'{\"password\":\"synthetic-secret\"}'))
        self.assertNotIn("synthetic secret", hooks._redact('PASSWORD = `synthetic secret`'))
        self.assertNotIn("secret", hooks._redact('PASSWORD = `synthetic secret`'))
        self.assertNotIn("more-secret", hooks._redact('PASSWORD = `synthetic secret\nmore-secret'))
        self.assertNotIn("next-secret", hooks._redact('password="unterminated-secret\nnext-secret'))
        self.assertNotIn("synthetic-key-data", hooks._redact(
            "-----BEGIN PRIVATE KEY-----\nsynthetic-key-data\n-----END PRIVATE KEY-----"))

    def test_unterminated_escaped_value_is_redacted_without_stalling(self):
        script = ("from knowledge_factory.hooks import _redact; "
                  "print(_redact('password=' + chr(34) + chr(92) * 80 + 'synthetic-unfinished'))")
        result = subprocess.run([sys.executable, "-c", script], timeout=5, check=True,
                                capture_output=True, text=True)
        self.assertIn("REDACTED", result.stdout)
        self.assertNotIn("synthetic-unfinished", result.stdout)

    def test_precompact_capture_error_stops_compaction(self):
        output = io.StringIO()
        with patch("knowledge_factory.hooks._project_root", return_value=self.root), \
             patch("knowledge_factory.hooks.handle_event", side_effect=hooks.CaptureError("bad")), \
             patch("sys.argv", ["hooks", "hook"]), \
             patch("sys.stdin", io.StringIO(json.dumps(self.event))), redirect_stdout(output):
            hooks.main()
        self.assertFalse(json.loads(output.getvalue())["continue"])

    def test_hook_reads_utf8_event_when_system_encoding_differs(self):
        event = {"hook_event_name": "UserPromptSubmit", "session_id": "test",
                 "transcript_path": None, "prompt": "한글 😀"}
        script = ("import pathlib,sys; from knowledge_factory import hooks; "
                  "hooks._project_root=lambda: pathlib.Path(sys.argv[1]); "
                  "sys.argv=['hooks','hook']; hooks.main()")
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp949"
        result = subprocess.run([sys.executable, "-c", script, str(self.root)],
                                input=json.dumps(event, ensure_ascii=False).encode("utf-8"),
                                capture_output=True, env=env)
        self.assertEqual(result.returncode, 0)
        self.assertIn("hookSpecificOutput", json.loads(result.stdout.decode("utf-8")))


if __name__ == "__main__":
    unittest.main()
