"""Deterministic guard against weakened tests.

"Never weaken tests to get a PASS" is a rule the Coder is told in its prompt, but a prompt
cannot enforce anything. This module enforces it: it compares every test under ``tests/``
with the committed version (``HEAD``) and reports a violation when a test was

* deleted, removed or renamed,
* left with fewer assertions than before (``assert True`` replacing real checks), or
* given a new ``skip``/``xfail`` marker.

Removing an ``xfail`` is fine (that is how CR-003 turns a known gap into a passing test),
and so are new tests and stronger assertions. Nothing here calls a model.

The check is static (``ast``), so it is a floor and not a proof: a test can still be made
useless in ways it cannot see, which is why the independent review and the human gates stay.
"""

from __future__ import annotations

import ast
import subprocess
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = "tests"
SKIP_NAMES = {"skip", "skipif", "xfail", "importorskip"}
RAISES_NAMES = {"raises", "warns"}


@dataclass(frozen=True)
class FileSummary:
    """What matters about one test file: its tests and how many checks each one makes."""

    assertions_by_test: dict[str, int]
    skip_markers: int


def find_weakened_tests(repo_root: Path = REPO_ROOT, base_ref: str = "HEAD") -> list[str]:
    """Return one line per violation; an empty list means no test was weakened.

    Fails closed: if the committed version cannot be read, that is itself a violation.
    """
    listing = _git(repo_root, "ls-tree", "-r", "--name-only", base_ref, "--", TESTS_DIR)
    if listing.returncode != 0:
        return [f"cannot compare tests with {base_ref}: {listing.stderr.strip() or 'git failed'}"]
    base_files = [name for name in listing.stdout.splitlines() if name.endswith(".py")]

    violations: list[str] = []
    for name in base_files:
        base = _summarize(_git(repo_root, "show", f"{base_ref}:{name}").stdout)
        path = repo_root / name
        if not path.is_file():
            violations.append(f"{name}: the test file was deleted")
            continue
        try:
            current = _summarize(path.read_text(encoding="utf-8"))
        except SyntaxError:
            violations.append(f"{name}: the test file cannot be parsed")
            continue
        violations += _compare(name, base, current)

    for name in _new_test_files(repo_root, set(base_files)):
        try:
            current = _summarize((repo_root / name).read_text(encoding="utf-8"))
        except SyntaxError:
            violations.append(f"{name}: the test file cannot be parsed")
            continue
        if current.skip_markers:
            violations.append(f"{name}: new test file uses skip/xfail markers")
    return violations


def _compare(name: str, base: FileSummary, current: FileSummary) -> list[str]:
    violations = []
    for test, before in base.assertions_by_test.items():
        after = current.assertions_by_test.get(test)
        if after is None:
            violations.append(f"{name}: test {test} was removed or renamed")
        elif after < before:
            violations.append(f"{name}: test {test} lost assertions ({before} -> {after})")
    if current.skip_markers > base.skip_markers:
        violations.append(
            f"{name}: skip/xfail markers added ({base.skip_markers} -> {current.skip_markers})"
        )
    return violations


def _summarize(source: str) -> FileSummary:
    tree = ast.parse(source)
    return FileSummary(
        assertions_by_test=dict(_tests_in(tree.body)),
        skip_markers=sum(_is_skip_marker(node) for node in ast.walk(tree)),
    )


def _tests_in(body: list[ast.stmt], prefix: str = ""):
    """Yield (qualified test name, assertion count) for test functions and test classes."""
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test"):
                yield prefix + node.name, _count_assertions(node)
        elif isinstance(node, ast.ClassDef):
            yield from _tests_in(node.body, prefix=f"{prefix}{node.name}.")


def _count_assertions(function: ast.AST) -> int:
    """`assert` statements, `with pytest.raises(...)` blocks and unittest `self.assertX(...)`."""
    count = 0
    for node in ast.walk(function):
        if isinstance(node, ast.Assert):
            count += 1
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            count += sum(_calls(item.context_expr, RAISES_NAMES) for item in node.items)
        elif isinstance(node, ast.Call) and _name_of(node.func).startswith("assert"):
            count += 1
    return count


def _calls(expression: ast.expr, names: set[str]) -> bool:
    return isinstance(expression, ast.Call) and _name_of(expression.func) in names


def _is_skip_marker(node: ast.AST) -> bool:
    # pytest.mark.skip, pytest.skip(...), pytest.xfail, or a bare imported `skip`/`xfail`.
    if isinstance(node, ast.Attribute):
        return node.attr in SKIP_NAMES
    return isinstance(node, ast.Name) and node.id in SKIP_NAMES


def _name_of(function: ast.expr) -> str:
    if isinstance(function, ast.Attribute):
        return function.attr
    if isinstance(function, ast.Name):
        return function.id
    return ""


def _new_test_files(repo_root: Path, known: set[str]) -> list[str]:
    found = []
    for path in sorted((repo_root / TESTS_DIR).rglob("*.py")):
        relative = path.relative_to(repo_root)
        if "__pycache__" in relative.parts or any(p.startswith(".") for p in relative.parts):
            continue
        if relative.as_posix() not in known:
            found.append(relative.as_posix())
    return found


def _git(repo_root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo_root,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
