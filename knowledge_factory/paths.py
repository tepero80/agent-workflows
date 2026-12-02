"""Resolve repository-owned data independently of the active checkout."""

from functools import cached_property
from pathlib import Path
import subprocess
import uuid


def local_state(root):
    return Path(root) / ".context" / "compound-engineering" / "knowledge-factory"


def project_root(cwd=None):
    return Path(_git(cwd, "rev-parse", "--show-toplevel").rstrip("\r\n")).resolve()


def _git(cwd, *arguments):
    return subprocess.check_output(
        ["git", *arguments], cwd=cwd, stderr=subprocess.PIPE, encoding="utf-8",
    )


def json_files(directory, on_error=None):
    try:
        return sorted(path for path in directory.iterdir() if path.suffix == ".json")
    except FileNotFoundError:
        return []
    except OSError as exc:
        if on_error is None:
            raise
        on_error(exc)
        return []


class ProjectPaths:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.common = None
        try:
            top, common = _git(self.root, "rev-parse", "--path-format=absolute",
                               "--show-toplevel", "--git-common-dir").splitlines()
        except (OSError, subprocess.CalledProcessError) as exc:
            if (self.root / ".git").exists():
                raise ValueError(f"Cannot resolve Git storage for {self.root}") from exc
        else:
            if Path(top).resolve() == self.root:
                self.common = Path(common).resolve(strict=True)

    @property
    def state(self):
        return self._local_directory(self.common / "knowledge-factory" if self.common
                                     else local_state(self.root))

    @property
    def records(self):
        return self._local_directory(self.write_state / "records" if self.common
                                     else self.root / "docs" / "knowledge")

    @property
    def pending(self):
        return self._local_directory(self.write_state / "pending")

    @cached_property
    def write_state(self):
        if self.common is not None and self._can_write(self.state):
            return self.state
        return self._local_directory(local_state(self.root))

    @staticmethod
    def _can_write(directory):
        probe = directory / (".write-probe-" + uuid.uuid4().hex)
        try:
            directory.mkdir(parents=True, exist_ok=True)
            with probe.open("xb"):
                pass
            probe.unlink()
        except PermissionError:
            return False
        return True

    def worktrees(self):
        if self.common is None:
            return [self.root]
        entries = _git(self.root, "worktree", "list", "--porcelain", "-z").split("\0\0")
        roots = [self.root]
        for entry in entries:
            first, *attributes = entry.split("\0")
            if not first.startswith("worktree ") or any(attr.startswith("prunable") for attr in attributes):
                continue
            tree = Path(first.removeprefix("worktree ")).resolve()
            if tree != self.root and (tree / ".git").exists() and ProjectPaths(tree).common == self.common:
                roots.append(tree)
        return roots

    def record_directories(self):
        trees = self.worktrees()
        locations = [*(local_state(tree) / "records" for tree in trees if self.common),
                     *(tree / "docs" / "knowledge" for tree in trees)]
        if self.common:
            locations.insert(0, self.state / "records")
        return self._directories(locations)

    def pending_directories(self):
        return self._directories([self.state / "pending",
                                  *(local_state(tree) / "pending" for tree in self.worktrees())])

    def _directories(self, locations):
        return list(dict.fromkeys(self._local_directory(path) for path in locations))

    @staticmethod
    def _local_directory(path):
        if path.resolve() != path:
            raise ValueError(f"Knowledge directory escapes its storage location: {path}")
        return path
