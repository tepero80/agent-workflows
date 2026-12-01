import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CliTests(unittest.TestCase):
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
