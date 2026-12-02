import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from knowledge_factory.queue import pending_directory
from knowledge_factory.store import KnowledgeStore


class CliTests(unittest.TestCase):
    def test_catalog_and_search_return_readable_candidates_with_lookup_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            store = KnowledgeStore(root)
            valid = store.capture({"title": "Bicycle frame test", "summary": "The frame flexed",
                                   "status": "complete"})
            corrupt = store.capture({"title": "Invalid record"})
            corrupt.write_text("{", encoding="utf-8")
            env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1]))
            for args in (["catalog"], ["search", "Bicycle frame", "--records-only"]):
                result = subprocess.run([sys.executable, "-m", "knowledge_factory", *args],
                                        cwd=root, env=env, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, 1)
                [match] = json.loads(result.stdout)
                self.assertEqual(Path(match["path"]), valid)
                self.assertEqual(match["status"], "complete")
                self.assertIn(corrupt.name, result.stderr)

    def test_search_can_target_another_project_and_match_pending_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            workspace = Path(temp)
            current = workspace / "current"
            subprocess.run(["git", "init", "-q", str(current)], check=True)
            target = workspace / "target"
            pending = pending_directory(target)
            pending.mkdir(parents=True)
            path = pending / "checkpoint.json"
            path.write_text(json.dumps({"content": ["intro " * 100, "AI industry trends"]}),
                            encoding="utf-8")
            env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1]))
            command = [sys.executable, "-m", "knowledge_factory", "search", "AI industry trends"]
            local = subprocess.check_output(command, cwd=current, env=env)
            self.assertEqual(json.loads(local), [])
            matches = subprocess.check_output(command + ["--project", "../target"],
                                              cwd=current, env=env)
            [match] = json.loads(matches)
            self.assertEqual(Path(match["path"]), path)
            self.assertTrue(match["pending"])
            self.assertIn("AI industry trends", match["excerpt"])

    def test_search_writes_utf8_when_system_encoding_differs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            plans = root / "docs" / "plans"
            plans.mkdir(parents=True)
            (plans / "plan.md").write_text("한글 검증 기록", encoding="utf-8")
            env = os.environ.copy()
            env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
            env["PYTHONIOENCODING"] = "cp949"
            result = subprocess.run([sys.executable, "-m", "knowledge_factory", "search", "한글"],
                                    cwd=root, capture_output=True, env=env)
            self.assertEqual(result.returncode, 0)
            self.assertIn("한글 검증 기록", result.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
