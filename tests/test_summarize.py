import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from knowledge_factory.summarize import SummaryError, summarize


class SummarizeTests(unittest.TestCase):
    def valid_result(self):
        return {
            "title": "테스트 조사",
            "question": "어떤 조건인가?",
            "summary": "기록할 조사 결과",
            "scope": "로컬 테스트 환경",
            "sources": ["https://example.org/source"],
            "findings": ["조건을 확인함"],
            "finding_evidence": ["환경에서 실패함"],
            "decisions": ["대안을 보류함"],
            "tests": ["환경에서 실패함"],
        }

    def invoke_success(self, args, **kwargs):
        output = Path(args[args.index("-o") + 1])
        output.write_text(json.dumps(self.valid_result()), encoding="utf-8")
        return subprocess.CompletedProcess(args, 0, stdout="", stderr="")

    @patch("knowledge_factory.summarize.subprocess.run")
    def test_default_model_and_isolation(self, run):
        run.side_effect = self.invoke_success
        result = summarize("한국어 조사 내용")
        self.assertEqual(result, self.valid_result())
        args = run.call_args.args[0]
        self.assertEqual(args[args.index("-m") + 1], "gpt-6.1-terra")
        self.assertIn('model_reasoning_effort="low"', args)
        self.assertIn("--ephemeral", args)
        self.assertIn("--ignore-user-config", args)
        self.assertEqual(args[args.index("--disable") + 1], "hooks")
        self.assertIn("--output-schema", args)
        self.assertIn("한국어 조사 내용", run.call_args.kwargs["input"])
        self.assertNotIn("한국어 조사 내용", args)
        self.assertFalse(run.call_args.kwargs.get("shell", False))

    @patch("knowledge_factory.summarize.subprocess.run")
    def test_model_and_effort_are_configurable(self, run):
        run.side_effect = self.invoke_success
        summarize("evidence", model="custom-model", effort="medium")
        args = run.call_args.args[0]
        self.assertEqual(args[args.index("-m") + 1], "custom-model")
        self.assertIn('model_reasoning_effort="medium"', args)

    @patch("knowledge_factory.summarize.subprocess.run")
    def test_bad_model_result_is_error(self, run):
        def malformed(args, **kwargs):
            Path(args[args.index("-o") + 1]).write_text("{}", encoding="utf-8")
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        run.side_effect = malformed
        with self.assertRaises(SummaryError):
            summarize("evidence")

    @patch("knowledge_factory.summarize.subprocess.run")
    def test_worker_error_and_timeout_are_visible(self, run):
        run.return_value = subprocess.CompletedProcess([], 1, stdout="", stderr="failed")
        with self.assertRaises(SummaryError):
            summarize("evidence")
        run.side_effect = subprocess.TimeoutExpired("codex", 1)
        with self.assertRaises(SummaryError):
            summarize("evidence", timeout=1)

    @patch("knowledge_factory.summarize.subprocess.run")
    def test_empty_input_and_invalid_effort_are_rejected(self, run):
        for text, effort in [("", "low"), ("evidence", "unknown")]:
            with self.subTest(text=text, effort=effort):
                with self.assertRaises(SummaryError):
                    summarize(text, effort=effort)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
