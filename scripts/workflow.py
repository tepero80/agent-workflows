"""Install the committed agent-workflows policy into an existing Git repository."""

import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import subprocess
import sys
import tempfile
from contextlib import contextmanager


SOURCE = "https://github.com/tepero80/agent-workflows"
AGENTS = "AGENTS.md"
CONFIG = ".compound-engineering/config.yaml"
IGNORE = ".gitignore"
LOCK = ".agent-workflows.lock.json"
BUSY = ".agent-workflows.applying"
BEGIN = b"<!-- agent-workflows:begin -->"
END = b"<!-- agent-workflows:end -->"
IGNORE_RULES = (
    (b".compound-engineering/*.local.yaml", ".compound-engineering/config.local.yaml"),
    (b".context/compound-engineering/", ".context/compound-engineering/probe"),
)


class Conflict(ValueError):
    """The caller must resolve a repository conflict before applying changes."""


def git(directory, *args, check=True, input_bytes=None):
    env = os.environ.copy()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        env.pop(key, None)
    result = subprocess.run(
        ["git", "-C", str(directory), *args], capture_output=True, input=input_bytes, env=env
    )
    if check and result.returncode:
        raise Conflict(result.stderr.decode("utf-8", "replace").strip())
    return result


def repo_root(path):
    root = git(path, "rev-parse", "--show-toplevel").stdout.rstrip(b"\r\n")
    return Path(os.fsdecode(root)).resolve()


def checked_path(root, relative):
    path = root
    for part in Path(relative).parts:
        path = path / part
        try:
            attrs = path.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(attrs.st_mode) or getattr(attrs, "st_file_attributes", 0) & 0x400:
            raise Conflict(f"{path}: symbolic links and reparse points cannot be managed")
    return path


def snapshot(root, name):
    path = checked_path(root, name)
    if not path.exists():
        return None
    if not path.is_file():
        raise Conflict(f"{name}: expected a regular file")
    return path.read_bytes()


def normalized(data):
    return data.replace(b"\r\n", b"\n")


def digest(data):
    return hashlib.sha256(normalized(data)).hexdigest()


def newline(data):
    return b"\r\n" if b"\r\n" in data else b"\n"


def block_span(data):
    if not any(marker in data for marker in (BEGIN, END)):
        return None
    for marker in (BEGIN, END):
        if data.count(marker) != 1:
            raise Conflict(f"{AGENTS}: missing or duplicate managed marker")
    pattern = rb"(?m)^" + re.escape(BEGIN) + rb"\r?\n[\s\S]*?^" + re.escape(END) + rb"(?=\r?$)"
    match = re.search(pattern, data)
    if not match:
        raise Conflict(f"{AGENTS}: broken managed marker lines")
    return match.span()


def load_state(raw):
    if raw is None:
        return None
    state = json.loads(raw)
    if not isinstance(state, dict) or state.get("version") != 1 or state.get("source") != SOURCE:
        raise Conflict(f"{LOCK}: unknown source or format; restore the adopted lock from Git")
    for key, pattern in (
        ("revision", r"(?:[0-9a-f]{40}|[0-9a-f]{64})"),
        ("block_sha256", r"[0-9a-f]{64}"),
        ("config_sha256", r"[0-9a-f]{64}"),
    ):
        if key == "config_sha256" and key in state and state[key] is None:
            continue
        if not isinstance(state.get(key), str) or not re.fullmatch(pattern, state[key]):
            raise Conflict(f"{LOCK}: invalid {key}; restore the adopted lock from Git")
    return state


def update_agents(raw, block, state):
    data = raw or b""
    data.decode("utf-8-sig")
    span = block_span(data)
    if state and not span:
        raise Conflict(f"{AGENTS}: managed block removed; restore it from Git")
    if span and not state:
        raise Conflict(f"{AGENTS}: managed markers exist without {LOCK}; restore the lock")
    if span:
        start, stop = span
        current = data[start:stop]
        if digest(current) != state["block_sha256"]:
            raise Conflict(f"{AGENTS}: managed block edited; move local rules outside it and restore the block")
        if digest(current) == digest(block):
            return data
        return data[:start] + normalized(block).replace(b"\n", newline(current)) + data[stop:]
    eol = newline(data)
    separator = b"" if not data else (eol if data.endswith(b"\n") else eol * 2)
    return data + separator + normalized(block).replace(b"\n", eol) + eol


def update_ignore(root, raw):
    data = raw or b""
    eol = newline(data)
    for rule, sample in IGNORE_RULES:
        result = git(root, "check-ignore", "-v", "-z", "--no-index", "--stdin",
                     input_bytes=sample.encode() + b"\0", check=False)
        if result.returncode not in (0, 1):
            raise Conflict(f"git check-ignore failed for {sample}")
        if result.returncode == 0:
            origin, _, pattern, *_ = result.stdout.split(b"\0")
            if pattern.startswith(b"!") and origin.endswith(b"/.gitignore") and not Path(os.fsdecode(origin)).is_absolute():
                raise Conflict(f"{os.fsdecode(origin)}: nested exception for {sample}; review the project rule")
            if not pattern.startswith(b"!") and rule in data.splitlines():
                continue
        if data and not data.endswith(b"\n"):
            data += eol
        data += rule + eol
    return data


def check_distributable(root, names):
    # Without --no-index, Git omits already tracked files even when they
    # match a global, repository or per-directory ignore rule.
    paths = b"".join(os.fsencode(name) + b"\0" for name in names)
    result = git(root, "check-ignore", "-v", "-z", "--stdin", input_bytes=paths, check=False)
    if result.returncode not in (0, 1):
        raise Conflict(result.stderr.decode("utf-8", "replace").strip())
    fields = result.stdout.split(b"\0")
    for origin, line, pattern, name in zip(fields[::4], fields[1::4], fields[2::4], fields[3::4]):
        if not pattern.startswith(b"!"):
            raise Conflict(
                f"{os.fsdecode(name)}: untracked and ignored at {os.fsdecode(origin)}:{os.fsdecode(line)}; "
                "review the ignore rule or explicitly track this distribution file, then retry"
            )


def simple_keys(raw):
    return dict(re.findall(r"^([a-z][a-z0-9_]*):[ \t]*(.*)$", raw.decode("utf-8-sig"), re.M))


def docs_root_report(root, raw):
    # Read only the scalar syntax shipped in the CE template. Compound YAML
    # constructs must be interpreted by CE's own reader.
    text = raw.decode("utf-8-sig")
    keys = re.findall(r"(?m)^(?:docs_root|\"docs_root\"|'docs_root')\s*:[ \t]*(.*)$", text)
    unknown = "docs_root: verify YAML interpretation in the CE session"
    if not keys:
        unusual = any(line.lstrip().startswith(("{", "[", "<<:", "---", "%")) for line in text.splitlines())
        if unusual or "docs_root" in "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#")):
            return unknown
        value = "docs"
    elif len(keys) != 1:
        raise Conflict(f"{CONFIG}: repeated docs_root")
    else:
        value = keys[0].strip()
        if value.startswith(('"', "'")):
            quoted = re.fullmatch(r"""(["'])([^"'\\]*)\1(?:\s+#.*)?""", value)
            if not quoted:
                return unknown
            value = quoted[2]
        elif value.startswith(("&", "*", "!", "|", ">", "{", "[")):
            return unknown
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].strip()
        if not value or value.startswith("#"):
            value = "docs"
    directory = (root / value).resolve()
    relative = directory.relative_to(root) if directory.is_relative_to(root) else None
    if (PureWindowsPath(value).anchor or Path(value).is_absolute() or
            not relative or not relative.parts or relative.parts[0].lower() == ".git" or
            (directory.exists() and not directory.is_dir())):
        raise Conflict(f"{CONFIG}: docs_root must resolve to a directory inside the repository, outside .git")
    return f"docs_root: {relative.as_posix()}"


def prepare(source, root, revision, keep_config):
    def committed(name):
        return git(source, "show", f"{revision}:{name}").stdout

    source_agents = committed(AGENTS)
    span = block_span(source_agents)
    if not span:
        raise Conflict(f"source {revision} has no managed {AGENTS} block")
    block = source_agents[span[0]:span[1]]
    defaults = committed(CONFIG)
    before = {name: snapshot(root, name) for name in (AGENTS, CONFIG, IGNORE, LOCK)}
    check_distributable(root, before)
    state = load_state(before[LOCK])
    after = {AGENTS: update_agents(before[AGENTS], block, state)}
    current = before[CONFIG]
    owned = current is None if state is None else state["config_sha256"] is not None
    if state and current is None:
        raise Conflict(f"{CONFIG}: file removed; restore the file adopted with {LOCK}")
    if keep_config:
        if current is None:
            raise Conflict(f"--keep-config requires an existing {CONFIG}")
        owned = False
    if state and owned and digest(current) != state["config_sha256"]:
        raise Conflict(f"{CONFIG}: managed settings edited; restore them or preview --keep-config to adopt your team's copy")
    if owned:
        after[CONFIG] = normalized(defaults).replace(b"\n", newline(current or defaults))
    else:
        after[CONFIG] = current
    after[IGNORE] = update_ignore(root, before[IGNORE])
    wanted = {
        "version": 1, "source": SOURCE, "revision": revision,
        "block_sha256": digest(block), "config_sha256": digest(defaults) if owned else None,
    }
    after[LOCK] = before[LOCK] if state == wanted else (json.dumps(wanted, indent=2) + "\n").encode()
    print(f"installed: {state['revision'] if state else '(first adoption)'}")
    print(docs_root_report(root, after[CONFIG]))
    tracked_private = git(root, "ls-files", "--", ".compound-engineering/*.local.yaml", ".context/compound-engineering/").stdout
    if tracked_private:
        print("warning: Git already tracks local CE data; review its tracking separately")
    if not owned:
        keys = simple_keys(current)
        print(f"{CONFIG}: project-owned, preserved; compare team defaults:")
        for key, value in simple_keys(defaults).items():
            same = keys.get(key, "").strip() == value.strip()
            print(f"  {key}: {value.strip()} ({'matches' if same else 'review'})")
    return before, after


def replace_file(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".workflow-", delete=False) as temp:
        staged = Path(temp.name)
    try:
        staged.write_bytes(data)
        if path.exists():
            staged.chmod(stat.S_IMODE(path.stat().st_mode))
        os.replace(staged, path)
    finally:
        staged.unlink(missing_ok=True)


@contextmanager
def applying(root):
    guard = checked_path(root, BUSY)
    try:
        guard.mkdir()
    except FileExistsError as error:
        raise Conflict(f"{guard}: apply busy; retry after the other process finishes") from error
    try:
        yield
    finally:
        guard.rmdir()


def install(root, before, after):
    written = []
    created_dirs = []
    try:
        for name, new in after.items():
            if snapshot(root, name) != before[name]:
                raise Conflict(f"{name}: file changed during apply; preview again")
            if new == before[name]:
                continue
            path = checked_path(root, name)
            if not path.parent.exists():
                path.parent.mkdir()
                created_dirs.append(path.parent)
            replace_file(path, new)
            written.append(name)
        if IGNORE in written:
            check_distributable(root, after)
    except BaseException as failure:
        unresolved = []
        for name in reversed(written):
            try:
                current = snapshot(root, name)
                if current == before[name]:
                    continue
                if current != after[name]:
                    unresolved.append(f"{name} (changed by another writer)")
                    continue
                path = checked_path(root, name)
                if before[name] is None:
                    path.unlink()
                else:
                    replace_file(path, before[name])
            except (OSError, Conflict) as error:
                unresolved.append(f"{name} ({error})")
        for directory in reversed(created_dirs):
            try:
                checked_path(root, directory.relative_to(root)).rmdir()
            except FileNotFoundError:
                pass
            except (OSError, Conflict) as error:
                unresolved.append(f"{directory.relative_to(root)} ({error})")
        if unresolved:
            raise Conflict(f"{failure}; rollback needs reconciliation: {', '.join(unresolved)}") from failure
        raise


def report(before, after, preview):
    for name in after:
        if before[name] == after[name]:
            continue
        print(f"{'create' if before[name] is None else 'update'} {name}")
        if preview and name in (AGENTS, IGNORE):
            old_lines = (before[name] or b"").decode("utf-8", "replace").splitlines()
            new_lines = after[name].decode("utf-8", "replace").splitlines()
            for line in difflib.unified_diff(old_lines, new_lines, name, name, lineterm="", n=0):
                print(line)
        elif preview and name == CONFIG:
            for key, value in simple_keys(after[name]).items():
                print(f"  {key}: {value.strip()}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preview", "apply", "status"))
    parser.add_argument("target", type=Path, help="root of the destination Git repository")
    parser.add_argument("--keep-config", action="store_true", help="preserve the existing team YAML and give the target project ownership")
    args = parser.parse_args(argv)
    try:
        if args.keep_config and args.action == "status":
            raise Conflict("--keep-config is used with preview or apply")
        source = Path(__file__).resolve().parents[1]
        target = args.target.absolute()
        checked_path(target.parent, target.name)
        root = target.resolve(strict=True)
        if root != repo_root(root):
            raise Conflict("target must be the root of its Git repository")
        if root.is_relative_to(source) or source.is_relative_to(root):
            raise Conflict("use separate source and target checkouts with no overlapping directories")
        revision = git(source, "rev-parse", "--verify", "HEAD").stdout.decode().strip()
        print(f"target: {root}\nsource: {revision}")
        print("CE session: unverified (세션 미확인); check the skill list in a fresh session")
        if args.action == "apply":
            with applying(root):
                before, after = prepare(source, root, revision, args.keep_config)
                install(root, before, after)
        else:
            if checked_path(root, BUSY).exists():
                raise Conflict(f"{BUSY}: apply in progress; retry after it finishes")
            before, after = prepare(source, root, revision, args.keep_config)
        report(before, after, args.action == "preview")
        if before == after:
            print("current")
        return int(args.action == "status" and before != after)
    except (ValueError, OSError, RuntimeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for output in (sys.stdout, sys.stderr):
        output.reconfigure(errors="backslashreplace")
    sys.exit(main())
