from __future__ import annotations

import re
import subprocess
from pathlib import Path

from . import run_state

REPO_ROOT = Path(__file__).resolve().parents[1]
READABLE_ROOTS = {"docs", "change_requests", "campusflow", "tests", "runs"}
REVIEW_READABLE_ROOTS = READABLE_ROOTS - {"runs"}  # reviewers never read the Coder's evidence
CODER_WRITE_ROOTS = {"campusflow", "tests"}
TESTER_WRITE_ROOTS = {"tests"}
DIFF_PATHSPEC = ("campusflow", "tests")  # what a reviewer judges; never runs/ or docs/
WRITE_SUFFIXES = {".py"}  # a CR that needs fixtures widens this list explicitly, never silently
MAX_TEXT_CHARS = 40_000
UNTRACKED_LIMIT = 50
BINARY_SUFFIXES = {".db", ".png", ".jpg", ".jpeg", ".zip", ".pdf", ".pyc"}
BRANCH_PATTERN = re.compile(r"^CR-\d{3,4}$")


# What the agents' tools did during the current agent call. The factory reads and clears
# these around every call: they feed the context manifest (what each agent actually read)
# and the cassettes (which files a recorded Coder wrote, so a replay can recreate them).
READ_LOG: list[dict] = []
WRITE_LOG: list[dict] = []


def drain_logs() -> tuple[list[dict], list[dict]]:
    """Return (reads, writes) done by the tools since the last drain, and clear both logs."""
    reads, writes = list(READ_LOG), list(WRITE_LOG)
    READ_LOG.clear()
    WRITE_LOG.clear()
    return reads, writes
EVIDENCE_FILENAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.(md|json|txt)$")


def _safe_repo_path(relative_path: str) -> Path:
    candidate = (REPO_ROOT / relative_path).resolve()
    if REPO_ROOT not in candidate.parents and candidate != REPO_ROOT:
        raise ValueError("path escapes repository")
    return candidate


def _is_hidden(relative: Path) -> bool:
    """`.env`, `.git` and any dotted component are never readable or writable."""
    return any(part.startswith(".") for part in relative.parts)


def _list_files(prefix: str, roots: set[str]) -> dict:
    prefix = prefix.strip().strip("/")
    if prefix:
        top = prefix.split("/", 1)[0]
        if top not in roots:
            return {"ok": False, "error": f"read not allowed under {top!r}"}
        try:
            root = _safe_repo_path(prefix)
        except ValueError as error:
            return {"ok": False, "error": str(error)}
    else:
        root = REPO_ROOT
    if not root.exists():
        return {"ok": False, "error": "path does not exist"}
    items = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(REPO_ROOT)
        if rel.parts[0] not in roots or _is_hidden(rel):
            continue
        items.append(rel.as_posix())  # forward slashes on every operating system
    return {"ok": True, "files": items[:250]}


def _read_file(relative_path: str, roots: set[str]) -> dict:
    try:
        path = _safe_repo_path(relative_path)
    except ValueError as error:
        return {"ok": False, "error": str(error)}
    rel = path.relative_to(REPO_ROOT)
    if not rel.parts or rel.parts[0] not in roots:
        return {"ok": False, "error": "read not allowed for this path"}
    if _is_hidden(rel):
        return {"ok": False, "error": "hidden files are not readable"}
    if not path.is_file():
        return {"ok": False, "error": "file does not exist"}
    if path.suffix.lower() in {".db", ".png", ".jpg", ".jpeg", ".zip", ".pdf"}:
        return {"ok": False, "error": "binary file not supported"}
    text = path.read_text(encoding="utf-8")
    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS] + "\n...[TRUNCATED]..."
    READ_LOG.append({"path": rel.as_posix(), "chars": len(text)})
    return {"ok": True, "path": rel.as_posix(), "content": text}


def list_repo_files(prefix: str = "") -> dict:
    """List files under an allowlisted read-only area."""
    return _list_files(prefix, READABLE_ROOTS)


def read_scoped_file(relative_path: str) -> dict:
    """Read UTF-8 text from an allowlisted, non-hidden repository area.

    Escape attempts, hidden files (``.env``, ``.git``) and binary files are refused with
    ``{"ok": False}`` so the agent can see the refusal and adjust instead of crashing.
    """
    return _read_file(relative_path, READABLE_ROOTS)


def read_repo_file(relative_path: str) -> dict:
    """Backwards-compatible name for ``read_scoped_file`` (the planning agents use it)."""
    return read_scoped_file(relative_path)


def list_review_files(prefix: str = "") -> dict:
    """List files a reviewer may read: docs, change requests, product code and tests.

    ``runs/`` is deliberately absent: the Coder's report and reasoning live there, and an
    independent review must judge the diff and the evidence it was handed, not the author's
    own account of it.
    """
    return _list_files(prefix, REVIEW_READABLE_ROOTS)


def read_review_file(relative_path: str) -> dict:
    """Read UTF-8 text a reviewer may see (same rules as ``read_scoped_file``, no ``runs/``)."""
    return _read_file(relative_path, REVIEW_READABLE_ROOTS)


SEARCH_MIN_CHARS = 3
SEARCH_MAX_MATCHES = 40
SEARCH_SNIPPET_CHARS = 160
SEARCH_MAX_FILE_BYTES = 200_000


def _search(query: str, prefix: str, roots: set[str]) -> dict:
    query = (query or "").strip()
    if len(query) < SEARCH_MIN_CHARS:
        return {"ok": False, "error": f"the query needs at least {SEARCH_MIN_CHARS} characters"}
    prefix = (prefix or "").strip().strip("/")
    if prefix:
        if prefix.split("/", 1)[0] not in roots:
            return {"ok": False, "error": f"read not allowed under {prefix.split('/', 1)[0]!r}"}
        try:
            start = _safe_repo_path(prefix)
        except ValueError as error:
            return {"ok": False, "error": str(error)}
        if _is_hidden(Path(prefix)):
            return {"ok": False, "error": "hidden files are not readable"}
        if not start.exists():
            return {"ok": False, "error": "path does not exist"}
        starts = [start]
    else:
        starts = [REPO_ROOT / root for root in sorted(roots) if (REPO_ROOT / root).exists()]

    needle = query.lower()
    matches: list[dict] = []
    chars_by_file: dict[str, int] = {}
    truncated = False
    for base in starts:
        files = [base] if base.is_file() else sorted(base.rglob("*"))
        for path in files:
            relative = path.relative_to(REPO_ROOT)
            if not path.is_file() or relative.parts[0] not in roots or _is_hidden(relative):
                continue
            too_big = path.stat().st_size > SEARCH_MAX_FILE_BYTES
            if path.suffix.lower() in BINARY_SUFFIXES or too_big:
                continue
            try:
                lines = path.read_text(encoding="utf-8").splitlines()
            except UnicodeDecodeError:
                continue
            for number, line in enumerate(lines, 1):
                if needle not in line.lower():
                    continue
                if len(matches) == SEARCH_MAX_MATCHES:
                    truncated = True
                    break
                text = line.strip()[:SEARCH_SNIPPET_CHARS]
                matches.append({"path": relative.as_posix(), "line": number, "text": text})
                name = relative.as_posix()
                chars_by_file[name] = chars_by_file.get(name, 0) + len(text)
            if truncated:
                break
        if truncated:
            break
    for name, chars in chars_by_file.items():
        READ_LOG.append({"path": name, "chars": chars})
    return {"ok": True, "matches": matches, "truncated": truncated}


def search_repo(query: str, prefix: str = "") -> dict:
    """Find where text appears in the readable areas, with file, line and a short snippet.

    Case-insensitive, literal text (not a pattern), at least 3 characters. ``prefix`` narrows it
    to a folder such as ``campusflow``. Hidden and binary files are never searched. Use it to
    locate a function or a rule before reading whole files.
    """
    return _search(query, prefix, READABLE_ROOTS)


def search_review_files(query: str, prefix: str = "") -> dict:
    """Same search for the reviewers: docs, change requests, code and tests, no ``runs/``."""
    return _search(query, prefix, REVIEW_READABLE_ROOTS)


def _writable_path(relative_path: str, allowed_roots: set[str]) -> tuple[Path | None, dict | None]:
    """Validate a path an agent wants to write; returns (path, None) or (None, refusal)."""
    if not isinstance(relative_path, str) or not relative_path.strip():
        return None, {"ok": False, "error": "relative path required"}
    try:
        path = _safe_repo_path(relative_path)
    except ValueError as error:
        return None, {"ok": False, "error": str(error)}
    rel = path.relative_to(REPO_ROOT)
    if not rel.parts:
        return None, {"ok": False, "error": "cannot write to the repository root"}
    if _is_hidden(rel):
        return None, {"ok": False, "error": "hidden paths are not writable"}
    if rel.parts[0] not in allowed_roots:
        return None, {"ok": False, "error": f"write not allowed under {rel.parts[0]!r}"}
    if path.suffix not in WRITE_SUFFIXES:
        return None, {"ok": False, "error": f"only {sorted(WRITE_SUFFIXES)} files can be written"}
    if path.exists() and not path.is_file():
        return None, {"ok": False, "error": "path is a directory"}
    return path, None


def _write_scoped_file(relative_path: str, content: str, allowed_roots: set[str]) -> dict:
    path, refusal = _writable_path(relative_path, allowed_roots)
    if refusal:
        return refusal
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return {"ok": True, "path": path.relative_to(REPO_ROOT).as_posix()}


def _logged_write(tool: str, relative_path: str, content: str, allowed_roots: set[str]) -> dict:
    outcome = _write_scoped_file(relative_path, content, allowed_roots)
    if outcome["ok"]:
        WRITE_LOG.append({"tool": tool, "path": outcome["path"], "content": content})
    return outcome


def write_coder_file(relative_path: str, content: str) -> dict:
    """Coda write tool: only ``campusflow/`` and ``tests/``. Everything else is refused."""
    return _logged_write("write_coder_file", relative_path, content, CODER_WRITE_ROOTS)


def edit_coder_file(relative_path: str, old_text: str, new_text: str) -> dict:
    """Replace ONE exact fragment of an existing file; the rest of the file is not touched.

    Use this to change code that already exists. ``old_text`` must be copied exactly from the
    file (``read_scoped_file``) and must match once: if it is missing or ambiguous the edit is
    refused and nothing changes. The same least-privilege rules as ``write_coder_file`` apply
    (only ``campusflow/`` and ``tests/``, only ``.py``).

    Why it exists: with only a whole-file write, a small model re-types the entire file from
    memory and silently drops or invents code. An edit can only change what it names.
    """
    if not isinstance(old_text, str) or not isinstance(new_text, str):
        return {"ok": False, "error": "old_text and new_text must be text"}
    path, refusal = _writable_path(relative_path, CODER_WRITE_ROOTS)
    if refusal:
        return refusal
    if not path.is_file():
        return {"ok": False, "error": "file does not exist; create new files with write_coder_file"}
    if not old_text:
        return {"ok": False, "error": "old_text must not be empty"}
    text = path.read_text(encoding="utf-8")
    occurrences = text.count(old_text)
    if occurrences == 0:
        return {
            "ok": False,
            "error": "old_text not found in the file; copy it exactly from read_scoped_file",
        }
    if occurrences > 1:
        return {
            "ok": False,
            "error": f"old_text appears {occurrences} times; include more surrounding lines",
        }
    # Logged as the resulting file, so a cassette replays it through write_coder_file.
    updated = text.replace(old_text, new_text, 1)
    return _logged_write("write_coder_file", relative_path, updated, CODER_WRITE_ROOTS)


def write_test_file(relative_path: str, content: str) -> dict:
    """Test Analyst write tool: only ``tests/``. It can never touch the product code."""
    return _logged_write("write_test_file", relative_path, content, TESTER_WRITE_ROOTS)


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=REPO_ROOT, text=True, capture_output=True, check=False
    )


def ensure_cr_branch(change_id: str) -> dict:
    """Create (or switch to) the isolated branch ``cr/<CR-ID>`` for one Change Request.

    Branch switching is the only git mutation the factory automates. Stashes, resets and
    force operations are irreversible, so they are never attempted: a failing checkout is
    returned as an error for a human to resolve.
    """
    change_id = (change_id or "").strip().upper()
    if not BRANCH_PATTERN.match(change_id):
        return {"ok": False, "error": f"invalid change id {change_id!r}; expected CR-001"}
    branch = f"cr/{change_id}"

    current = _git("rev-parse", "--abbrev-ref", "HEAD")
    if current.returncode == 0 and current.stdout.strip() == branch:
        return {"ok": True, "branch": branch, "created": False}

    exists = _git("show-ref", "--verify", "--quiet", f"refs/heads/{branch}")
    if exists.returncode == 0:
        completed = _git("checkout", branch)
    else:
        completed = _git("checkout", "-b", branch)
    if completed.returncode != 0:
        return {"ok": False, "error": completed.stderr.strip() or "git branch switch failed"}
    return {"ok": True, "branch": branch, "created": exists.returncode != 0}


def get_git_diff() -> dict:
    """Return ``git diff HEAD`` plus untracked new files and a porcelain status summary.

    Only ``campusflow/`` and ``tests/`` are covered: that is what the Coder may change and
    what a reviewer judges. Run evidence under ``runs/`` (the Coder's own report included)
    must never reach a reviewer through the diff. ``git diff HEAD`` alone hides files the
    Coder just created, so untracked text files are appended explicitly. The result is
    truncated; the working tree is never mutated.
    """
    diff = _git("diff", "HEAD", "--", *DIFF_PATHSPEC)
    if diff.returncode != 0:
        return {"ok": False, "error": diff.stderr.strip() or "git diff failed"}
    status = _git("status", "--porcelain", "-uall", "--", *DIFF_PATHSPEC)
    if status.returncode != 0:
        return {"ok": False, "error": status.stderr.strip() or "git status failed"}

    text = diff.stdout
    untracked = [
        line[3:].strip()
        for line in status.stdout.splitlines()
        if line.startswith("?? ")
    ][:UNTRACKED_LIMIT]
    for name in untracked:
        path = REPO_ROOT / name
        if not path.is_file() or path.suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        text += f"\ndiff --git a/{name} b/{name}\n(new file, untracked)\n{content}"

    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS] + "\n...[TRUNCATED]..."
    return {"ok": True, "diff": text, "status": status.stdout.strip()}


def run_baseline_verification() -> dict:
    """Run an allowlisted deterministic baseline. No arbitrary shell input."""
    commands = [
        ["python", "-m", "pytest", "-q"],
        ["python", "-m", "ruff", "check", "campusflow", "tests", "factory_app", "scripts"],
    ]
    results = []
    all_ok = True
    for command in commands:
        completed = subprocess.run(
            command, cwd=REPO_ROOT, text=True, capture_output=True, timeout=120, check=False
        )
        all_ok = all_ok and completed.returncode == 0
        results.append({
            "command": " ".join(command),
            "returncode": completed.returncode,
            "stdout": completed.stdout[-6000:],
            "stderr": completed.stderr[-3000:],
        })
    return {"ok": all_ok, "results": results}


def write_run_evidence(change_id: str, filename: str, content: str) -> dict:
    """Write only evidence files directly under runs/<CR-ID>/; never anything else.

    Both names are validated with strict patterns, so ``..`` and path separators can never
    reach the filesystem. An existing file is archived (``name.attempt-1.md``), not replaced.
    """
    change_id = (change_id or "").strip().upper()
    if not BRANCH_PATTERN.match(change_id):
        return {"ok": False, "error": f"invalid change id {change_id!r}; expected CR-001"}
    if not isinstance(filename, str) or not EVIDENCE_FILENAME_PATTERN.match(filename):
        return {"ok": False, "error": "invalid evidence filename"}
    folder = REPO_ROOT / "runs" / change_id
    folder.mkdir(parents=True, exist_ok=True)
    path = run_state.write_evidence(folder, filename, content)
    return {"ok": True, "path": path.relative_to(REPO_ROOT).as_posix()}
