"""Offline acceptance tests for installing a committed workflow into a Git repository."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path(".compound-engineering/config.yaml")
LOCK = ".agent-workflows.lock.json"
BEGIN = "<!-- agent-workflows:begin -->"
END = "<!-- agent-workflows:end -->"
SOURCE = "https://github.com/tepero80/agent-workflows"
V1 = "Review before publishing."
V2 = "Review before publishing. Record which check passed."
CONFIG_V1 = b"cross_model_review_mode: off\n"
CONFIG_V2 = CONFIG_V1 + b"auto_babysit: true\n"


def git(repo, *args):
    # Ignore user hooks, signing and automatic CRLF conversion in the fixtures.
    command = ["git", "-c", "core.autocrlf=false", "-c", "commit.gpgSign=false",
               "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args]
    result = subprocess.run(command, cwd=repo, capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise AssertionError(f"git {args[0]} failed ({result.returncode}): {result.stderr.strip()}")
    return result.stdout.strip()


def files(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*")
            if ".git" not in p.relative_to(root).parts and p.is_file()}


class DistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory(prefix="workflow acceptance ")
        cls.addClassCleanup(folder.cleanup)
        cls.source = Path(folder.name) / "workflow source"
        cls.source.mkdir()
        git(cls.source, "init", "-q", "--template=")
        (cls.source / "scripts").mkdir()
        cls.script = cls.source / "scripts/workflow.py"
        shutil.copyfile(ROOT / "scripts/workflow.py", cls.script)
        (cls.source / CONFIG).parent.mkdir()
        cls.revisions = []
        for rule, config in [(V1, CONFIG_V1), (V2, CONFIG_V2)]:
            instructions = f"Source repo only\n{BEGIN}\n{rule}\n{END}\n"
            (cls.source / "AGENTS.md").write_text(instructions, encoding="utf-8")
            (cls.source / CONFIG).write_bytes(config)
            git(cls.source, "add", ".")
            git(cls.source, "commit", "-qm", rule)
            cls.revisions.append(git(cls.source, "rev-parse", "HEAD"))

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="consumer with spaces ")
        self.addCleanup(folder.cleanup)
        self.target = Path(folder.name) / "제품 저장소"
        self.target.mkdir()
        git(self.target, "init", "-q", "--template=")
        git(self.source, "checkout", "-q", "--detach", self.revisions[0])

    def tool(self, command, target=None, expected=0):
        target = self.target if target is None else target
        return self.check_command([str(self.script), command, str(target)], expected)

    def check_command(self, args, expected):
        result = subprocess.run([sys.executable, *args], cwd=self.target,
                                capture_output=True, text=True, encoding="utf-8",
                                env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def switch_version(self, version):
        git(self.source, "checkout", "-q", "--detach", self.revisions[version - 1])

    def receipt(self):
        return json.loads((self.target / LOCK).read_text(encoding="utf-8"))

    def test_fresh_preview_status_apply_idempotence(self):
        self.tool("status", expected=1)
        self.tool("preview")
        self.assertEqual(files(self.target), {})
        self.tool("apply")
        self.tool("status")
        first = files(self.target)
        rules = (self.target / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(V1, rules)
        self.assertNotIn("Source repo only", rules)
        self.assertEqual((self.target / CONFIG).read_bytes(), CONFIG_V1)
        self.assertEqual(self.receipt()["revision"], self.revisions[0])
        self.assertEqual(self.receipt()["source"].removesuffix(".git"), SOURCE)
        self.tool("apply")
        self.assertEqual(first, files(self.target))
        self.assertEqual(git(self.target, "ls-files"), "")

    def test_existing_product_rules_settings_and_private_state_survive_round_trip(self):
        # Meetily requires approval before committing. NewIdeas uses an extra YAML key.
        instructions = "# 제품 지침\r\n커밋 전에 사용자의 승인을 받는다. Tauri 검사를 실행한다.\r\n".encode()
        config = CONFIG_V1 + b"ideate_output: md\n"
        (self.target / "AGENTS.md").write_bytes(instructions)
        (self.target / CONFIG).parent.mkdir()
        (self.target / CONFIG).write_bytes(config)
        private_path = self.target / ".compound-engineering/config.local.yaml"
        private_path.write_bytes(b"pulse_product_name: PRIVATE_FIXTURE\r\n")
        (self.target / ".gitignore").write_bytes(b"# product\r\ncache/\r\n")
        (self.target / "notes.txt").write_bytes(b"untracked work")
        for revision in (1, 2, 1):
            self.switch_version(revision)
            self.assertNotIn("PRIVATE_FIXTURE", self.tool("preview"))
            self.tool("apply")
            self.tool("status")
            self.assertEqual((self.target / CONFIG).read_bytes(), config)
            self.assertTrue((self.target / "AGENTS.md").read_bytes().startswith(instructions))
            self.assertTrue((self.target / ".gitignore").read_bytes().startswith(b"# product\r\ncache/\r\n"))
            self.assertEqual(private_path.read_bytes(), b"pulse_product_name: PRIVATE_FIXTURE\r\n")
            self.assertEqual((self.target / "notes.txt").read_bytes(), b"untracked work")
            self.assertIsNone(self.receipt()["config_sha256"])
        for ignored in (".compound-engineering/config.local.yaml", ".context/compound-engineering/ce-retro/state"):
            self.assertEqual(git(self.target, "check-ignore", "--", ignored), ignored)

    def test_upgrade_then_rollback_retains_consumer_edits_outside_managed_block(self):
        self.tool("apply")
        path = self.target / "AGENTS.md"
        with path.open("ab") as stream:
            stream.write(b"\nCustomer-specific rule.\n")
        first = files(self.target)
        self.switch_version(2)
        self.tool("status", expected=1)
        self.tool("apply")
        self.assertIn(V2, path.read_text(encoding="utf-8"))
        self.assertEqual((self.target / CONFIG).read_bytes(), CONFIG_V2)
        self.assertEqual(self.receipt()["revision"], self.revisions[1])
        self.switch_version(1)
        self.tool("apply")
        self.assertEqual(files(self.target), first)

    def test_uses_committed_source_even_when_working_files_change(self):
        path = self.source / "AGENTS.md"
        original = path.read_bytes()
        self.addCleanup(path.write_bytes, original)
        path.write_text("uncommitted fixture", encoding="utf-8")
        self.tool("apply")
        self.assertIn(V1, (self.target / "AGENTS.md").read_text(encoding="utf-8"))

    def test_edited_block_is_conflict_and_other_files_do_not_change(self):
        self.tool("apply")
        path = self.target / "AGENTS.md"
        path.write_bytes(path.read_bytes().replace(V1.encode(), b"consumer override"))
        self.switch_version(2)
        before = files(self.target)
        for action in ("preview", "status", "apply"):
            self.tool(action, expected=2)
            self.assertEqual(files(self.target), before)

    def test_edited_managed_yaml_is_preserved_on_conflict(self):
        self.tool("apply")
        (self.target / CONFIG).write_bytes(b"ideate_output: md\n")
        self.switch_version(2)
        before = files(self.target)
        self.tool("apply", expected=2)
        self.assertEqual(files(self.target), before)

    def test_explicit_keep_config_transfers_ownership_and_survives_upgrade(self):
        self.tool("apply")
        custom = CONFIG_V1 + b"ideate_output: md\n"
        (self.target / CONFIG).write_bytes(custom)
        before = files(self.target)
        self.tool("apply", expected=2)
        self.check_command([str(self.script), "preview", str(self.target), "--keep-config"], 0)
        self.assertEqual(files(self.target), before)
        self.check_command([str(self.script), "apply", "--keep-config", str(self.target)], 0)
        self.assertEqual((self.target / CONFIG).read_bytes(), custom)
        self.assertIsNone(self.receipt()["config_sha256"])
        adopted = files(self.target)
        self.tool("apply")
        self.assertEqual(files(self.target), adopted)
        self.switch_version(2)
        self.tool("apply")
        self.tool("status")
        self.assertEqual((self.target / CONFIG).read_bytes(), custom)

    def test_nested_ignore_that_exposes_local_settings_blocks_install(self):
        nested = self.target / CONFIG.parent
        nested.mkdir()
        (nested / ".gitignore").write_bytes(b"!config.local.yaml\n")
        before = files(self.target)
        self.tool("apply", expected=2)
        self.assertEqual(files(self.target), before)

    def test_ignored_untracked_distribution_file_blocks_first_install(self):
        exclude = self.target / ".git/info/exclude"
        exclude.parent.mkdir(exist_ok=True)
        for required in ("AGENTS.md", CONFIG.as_posix(), LOCK, ".gitignore"):
            with self.subTest(required=required):
                exclude.write_text("/" + required + "\n", encoding="utf-8")
                before = files(self.target)
                for action in ("preview", "apply"):
                    self.assertIn(required, self.tool(action, expected=2))
                    self.assertEqual(files(self.target), before)

    def test_tracked_distribution_survives_ignore_rules_and_fresh_clone(self):
        self.tool("apply")
        git(self.target, "add", ".")
        git(self.target, "commit", "-qm", "Adopt workflow policy")
        ignore = self.target / ".gitignore"
        with ignore.open("a", encoding="utf-8") as stream:
            for required in ("AGENTS.md", CONFIG.as_posix(), LOCK, ".gitignore"):
                stream.write("/" + required + "\n")
        # Retain all tracked assets even after the product adds broader ignore rules.
        self.switch_version(2)
        self.tool("apply")
        self.tool("status")
        git(self.target, "add", "-u")
        git(self.target, "commit", "-qm", "Update tracked distribution")
        private = self.target / CONFIG.parent / "config.local.yaml"
        private.write_text("ideate_output: md\n", encoding="utf-8")
        git(self.target, "add", ".")
        self.assertEqual(git(self.target, "status", "--porcelain"), "")
        other = self.target.parent / "fresh consumer clone"
        git(self.target, "clone", "-q", "--no-hardlinks", ".", str(other))
        self.tool("status", other)
        self.assertEqual(json.loads((other / LOCK).read_bytes())["revision"], self.revisions[1])
        self.assertFalse((other / CONFIG.parent / "config.local.yaml").exists())
        self.assertEqual(git(other, "status", "--porcelain"), "")

    def test_shipped_policy_and_team_file_install_together(self):
        for relative in (Path("AGENTS.md"), CONFIG):
            shutil.copyfile(ROOT / relative, self.source / relative)
        git(self.source, "add", "AGENTS.md", CONFIG.as_posix())
        git(self.source, "commit", "-qm", "test the shipped distribution")
        self.tool("preview")
        self.tool("apply")
        self.tool("status")
        delivered = (self.target / "AGENTS.md").read_text(encoding="utf-8")
        self.assertEqual(delivered.count(BEGIN), 1)
        self.assertEqual(delivered.count(END), 1)
        self.assertIn("ce-compound", delivered)
        self.assertIn("ce-retro", delivered)
        self.assertEqual((self.target / CONFIG).read_text(encoding="utf-8"),
                         (ROOT / CONFIG).read_text(encoding="utf-8"))

    def test_corrupt_or_missing_receipt_and_duplicate_markers_stop_before_writing(self):
        self.tool("apply")
        lock = self.target / LOCK
        lock.write_bytes(b"not JSON")
        before = files(self.target)
        self.tool("apply", expected=2)
        self.assertEqual(files(self.target), before)
        lock.unlink()
        before = files(self.target)
        self.tool("apply", expected=2)
        self.assertEqual(files(self.target), before)
        with (self.target / "AGENTS.md").open("ab") as rules:
            rules.write(f"\n{BEGIN}\n{END}\n".encode())
        before = files(self.target)
        self.tool("apply", expected=2)
        self.assertEqual(files(self.target), before)

    def test_rejects_non_root_and_source_as_targets(self):
        inner = self.target / "subfolder"
        inner.mkdir()
        for bad in (inner, self.target.parent, self.source):
            with self.subTest(target=bad):
                self.tool("apply", bad, expected=2)
        self.assertEqual(files(self.target), {})

    def test_docs_root_uses_team_file_and_reports_session_as_unverified(self):
        (self.target / CONFIG).parent.mkdir()
        (self.target / CONFIG).write_bytes(b"docs_root: engineering/docs\n")
        local = self.target / ".compound-engineering/config.local.yaml"
        local.write_bytes(b"docs_root: ../private-do-not-use\n")
        output = self.tool("preview")
        self.assertIn("docs_root: engineering/docs", output)
        self.assertIn("unverified", output)
        self.tool("apply")
        self.tool("status")

    def test_invalid_docs_root_stops_before_install(self):
        (self.target / CONFIG).parent.mkdir()
        for invalid in ("../outside", ".", ".git/objects"):
            with self.subTest(docs_root=invalid):
                (self.target / CONFIG).write_text(f"docs_root: {invalid}\n", encoding="utf-8")
                before = files(self.target)
                self.assertIn("docs_root", self.tool("apply", expected=2))
                self.assertEqual(files(self.target), before)

    def test_simultaneous_apply_reports_busy_without_partial_updates(self):
        self.tool("apply")
        self.switch_version(2)
        guard = self.target / ".agent-workflows.applying"
        guard.mkdir()
        before = files(self.target)
        self.tool("apply", expected=2)
        self.assertEqual(files(self.target), before)
        guard.rmdir()
        self.tool("apply")
        self.tool("status")

    def test_only_local_target_files_are_changed(self):
        outside = self.target.parent / "outside"
        outside.mkdir()
        link = self.target / ".compound-engineering"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Directory symlink unavailable here: {error}")
        self.tool("apply", expected=2)
        self.assertEqual(list(outside.iterdir()), [])
        self.assertFalse((self.target / "AGENTS.md").exists())

    def fail_at_receipt(self, *, concurrent_edit=False):
        # Interrupt only the final receipt replacement, after content files were written.
        probe = """
import os, runpy, sys
from pathlib import Path
from unittest.mock import patch
script, target, edit = sys.argv[1:]
real_replace = os.replace
failed = False
def replace(src, dst):
    global failed
    if Path(dst).name == '.agent-workflows.lock.json' and not failed:
        failed = True
        if edit == 'yes':
            (Path(target) / 'AGENTS.md').write_bytes(b'concurrent editor')
        raise OSError('simulated write failure')
    return real_replace(src, dst)
main = runpy.run_path(script)['main']
with patch.object(os, 'replace', replace):
    result = main(['apply', target])
assert failed and result == 2, (failed, result)
"""
        return self.check_command(["-c", probe, str(self.script), str(self.target),
                                   "yes" if concurrent_edit else "no"], 0)

    def test_mid_write_failure_restores_files_before_retry(self):
        self.tool("apply")
        self.switch_version(2)
        before = files(self.target)
        self.fail_at_receipt()
        self.assertEqual(files(self.target), before)
        self.tool("apply")
        self.tool("status")

    def test_rollback_preserves_concurrent_edit_and_restores_other_files(self):
        self.tool("apply")
        self.switch_version(2)
        before = files(self.target)
        self.assertIn("AGENTS.md", self.fail_at_receipt(concurrent_edit=True))
        before[Path("AGENTS.md")] = b"concurrent editor"
        self.assertEqual(files(self.target), before)


class ConfigurationTests(unittest.TestCase):
    def test_documented_team_values_match_active_config(self):
        actual = dict(re.findall(r"^([a-z][a-z0-9_]*):\s*([^\s#]+)\s*$",
                                 (ROOT / CONFIG).read_text(encoding="utf-8"), re.MULTILINE))
        settings_doc = (ROOT / "docs/ce-settings.md").read_text(encoding="utf-8")
        documented = dict(re.findall(r"^\|\s*`([a-z][a-z0-9_]*)`\s*\|\s*`([^|`]+)`\s*\|",
                                     settings_doc, re.MULTILINE))
        self.assertTrue(actual)
        self.assertEqual(documented, actual)
        template = (ROOT / ".compound-engineering/config.example.yaml").read_text(encoding="utf-8")
        template_keys = set(re.findall(r"^# ([a-z][a-z0-9_]*):(?=[ \t]|$)", template, re.MULTILINE))
        self.assertEqual(set(actual) - template_keys, set(), "Team file contains unsupported keys")

    def test_example_matches_official_3_39_0_template(self):
        # Recorded from the 3.39.0 ce-setup/references/config-template.yaml.
        example = ROOT / ".compound-engineering/config.example.yaml"
        content = example.read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(content).hexdigest(),
                         "8ef2d47e6b046fbc7ce6ecd2dbdf7327efce0688a7b605ae7936f7e1f626a4ec")


if __name__ == "__main__":
    unittest.main()
