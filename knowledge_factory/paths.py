"""Resolve repository-owned data independently of the active checkout."""

from pathlib import Path
import subprocess


def local_state(root):
    return Path(root) / ".context" / "compound-engineering" / "knowledge-factory"


def project_root(cwd=None):
    return Path(_git(cwd, "rev-parse", "--show-toplevel").rstrip("\r\n")).resolve()


def _git(cwd, *arguments):
    return subprocess.check_output(
        ["git", *arguments], cwd=cwd, stderr=subprocess.PIPE, encoding="utf-8",
    )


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
        return self._local_directory(self.state / "records" if self.common
                                     else self.root / "docs" / "knowledge")

    @property
    def pending(self):
        return self._local_directory(self.state / "pending")

    def worktrees(self):
        if self.common is None:
            return [self.root]
        return [Path(field.removeprefix("worktree ")).resolve()
                for field in _git(self.root, "worktree", "list", "--porcelain", "-z").split("\0")
                if field.startswith("worktree ")]

    def record_directories(self):
        return self._directories(self.records, (tree / "docs" / "knowledge"
                                                for tree in self.worktrees()))

    def pending_directories(self):
        return self._directories(self.pending, (local_state(tree) / "pending"
                                                for tree in self.worktrees()))

    def _directories(self, current, legacy):
        return list(dict.fromkeys([current, *(self._local_directory(path) for path in legacy)]))

    @staticmethod
    def _local_directory(path):
        if path.resolve() != path:
            raise ValueError(f"Knowledge directory escapes its storage location: {path}")
        return path
