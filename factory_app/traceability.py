"""Real traceability: acceptance criteria -> tests -> code -> findings -> human decisions.

Everything here is derived from files the run already produced, never invented:

* the acceptance criteria come from the Change Request (``AC-...: text`` lines);
* a test "covers" a criterion when its name, docstring or an inner comment cites the id;
* the code is the list of files changed under ``campusflow/`` and ``tests/``;
* findings and human decisions come from ``findings.json``;
* scanner results come from the ``07a``..``07c`` evidence files.

A criterion that no test cites is reported as uncovered, not hidden. The traceability says
which test *claims* a criterion; whether the suite passed is the verification evidence.
"""

from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

from . import findings

AC_LINE = re.compile(r"\b(AC-[A-Za-z0-9]+(?:\.\d+)*)\s*:\s*(.+)")
SCANNER_FILES = {
    "semgrep": "07a-semgrep.txt",
    "pip-audit": "07b-pip-audit.txt",
    "secret-scan": "07c-secret-scan.txt",
}
SCANNER_STATUS = re.compile(r"^(?:SCANNER|SECRET SCAN):\s*(\w+)")
UNCOVERED = "NO TEST FOUND"


# --- acceptance criteria and the tests that cover them --------------------------------------
def extract_acceptance_criteria(change_request: str) -> list[dict]:
    """Read ``AC-...: text`` lines from a Change Request; the first definition of an id wins."""
    criteria: list[dict] = []
    seen: set[str] = set()
    for line in change_request.splitlines():
        match = AC_LINE.search(line)
        if match and match.group(1) not in seen:
            seen.add(match.group(1))
            criteria.append({"id": match.group(1), "text": match.group(2).strip()})
    return criteria


def find_tests_for(repo_root: Path, ac_ids: list[str]) -> dict[str, list[str]]:
    """Map each criterion to the tests that cite it, as ``tests/file.py::test_name``."""
    patterns = {ac: _boundary_pattern(ac) for ac in ac_ids}
    result: dict[str, list[str]] = {ac: [] for ac in ac_ids}
    for path in sorted((repo_root / "tests").rglob("*.py")):
        relative = path.relative_to(repo_root)
        if "__pycache__" in relative.parts or any(p.startswith(".") for p in relative.parts):
            continue
        source = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        lines = source.splitlines()
        for qualified_name, node in _test_nodes(tree.body):
            first = min([node.lineno] + [d.lineno for d in node.decorator_list])
            text = _normalize("\n".join(lines[first - 1 : node.end_lineno]))
            for ac, pattern in patterns.items():
                if pattern.search(text):
                    result[ac].append(f"{relative.as_posix()}::{qualified_name}")
    return result


def _normalize(text: str) -> str:
    """Lowercase and turn every run of non-alphanumerics into one underscore.

    ``AC-CR001.1`` and a test called ``test_ac_cr001_1_...`` then look the same.
    """
    return re.sub(r"[^a-z0-9]+", "_", text.lower())


def _boundary_pattern(ac_id: str) -> re.Pattern:
    # The boundary keeps AC-CR001.1 from matching AC-CR001.10.
    return re.compile(rf"(?<![a-z0-9]){re.escape(_normalize(ac_id))}(?![a-z0-9])")


def _test_nodes(body: list[ast.stmt], prefix: str = ""):
    for node in body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test"):
                yield prefix + node.name, node
        elif isinstance(node, ast.ClassDef):
            yield from _test_nodes(node.body, prefix=f"{prefix}{node.name}.")


# --- code that changed ----------------------------------------------------------------------
def changed_files(repo_root: Path) -> dict[str, list[str]]:
    """Python files changed under ``campusflow/`` and ``tests/``, new untracked ones included."""
    names: set[str] = set()
    for args in (
        ["diff", "--name-only", "HEAD", "--", "campusflow", "tests"],
        ["ls-files", "--others", "--exclude-standard", "--", "campusflow", "tests"],
    ):
        completed = subprocess.run(
            ["git", *args],
            cwd=repo_root,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )
        if completed.returncode == 0:
            names.update(completed.stdout.splitlines())
    python_files = sorted(n for n in names if n.endswith(".py") and "__pycache__" not in n)
    return {
        "product": [n for n in python_files if n.startswith("campusflow/")],
        "tests": [n for n in python_files if n.startswith("tests/")],
    }


# --- the whole picture ------------------------------------------------------------------------
def build_traceability(change_id: str, folder: Path, repo_root: Path) -> dict:
    """Collect the traceability of one run from its evidence and the repository."""
    change_request = (folder / "00-change-request.md").read_text(encoding="utf-8")
    criteria = extract_acceptance_criteria(change_request)
    tests = find_tests_for(repo_root, [c["id"] for c in criteria])
    index = findings.load_findings(folder)

    rows = []
    for criterion in criteria:
        pattern = _boundary_pattern(criterion["id"])
        linked = [
            f["id"]
            for f in index
            if pattern.search(_normalize(f"{f['title']} {f['evidence']}"))
        ]
        rows.append({**criterion, "tests": tests[criterion["id"]], "findings": linked})

    return {
        "change_id": change_id,
        "acceptance_criteria": rows,
        "uncovered_acceptance_criteria": [r["id"] for r in rows if not r["tests"]],
        "changed_files": changed_files(repo_root),
        "findings": [_finding_row(f) for f in index],
        "scanners": {name: _scanner_status(folder / file) for name, file in SCANNER_FILES.items()},
    }


def _finding_row(record: dict) -> dict:
    decision = record["decision"]
    return {
        "id": record["id"],
        "source": record["source"],
        "severity": record["severity"],
        "title": record["title"],
        "decision": decision["decision"] if decision else None,
        "reason": decision["reason"] if decision else None,
        "resolution": record["resolution"],
        "round_opened": record["round_opened"],
    }


def _scanner_status(path: Path) -> str:
    if not path.is_file():
        return "NOT_RUN"
    match = SCANNER_STATUS.match(path.read_text(encoding="utf-8").strip())
    return match.group(1) if match else "UNKNOWN"


def recommend(verification: str, data: dict) -> dict:
    """A suggestion for the Release Manager, derived from facts. It decides nothing."""
    blockers = []
    if verification != "PASS":
        blockers.append(f"verification is {verification}, not PASS")
    uncovered = data["uncovered_acceptance_criteria"]
    if uncovered:
        blockers.append(f"no test references {', '.join(uncovered)}")
    caveats = []
    for name, status in data["scanners"].items():
        if status == "FAIL":
            blockers.append(f"scanner {name} reported FAIL")
        elif status != "PASS":
            caveats.append(f"scanner {name} was {status}: that check gave no evidence")
    return {
        "recommendation": "NOT READY" if blockers else "READY",
        "blockers": blockers,
        "caveats": caveats,
    }


# --- markdown ------------------------------------------------------------------------------------
def render_traceability(data: dict) -> str:
    lines = [
        f"# Traceability: {data['change_id']}",
        "",
        "Built from the evidence of this run by `factory_app/traceability.py`. A test is listed "
        "when its name, docstring or an inner comment cites the acceptance criterion; the "
        "verification evidence says whether the suite passed, not which test covered what.",
        "",
        "## Acceptance criteria",
        "",
    ]
    if data["acceptance_criteria"]:
        lines += ["| AC | Criterion | Tests | Findings |", "|---|---|---|---|"]
        for row in data["acceptance_criteria"]:
            tests = "<br>".join(f"`{t}`" for t in row["tests"]) or f"**{UNCOVERED}**"
            linked = ", ".join(row["findings"]) or "-"
            lines.append(f"| {row['id']} | {_cell(row['text'])} | {tests} | {linked} |")
    else:
        lines.append("The Change Request lists no `AC-...:` criteria, so nothing can be traced.")

    files = data["changed_files"]
    lines += ["", "## Changed files", ""]
    lines += [f"- product: `{name}`" for name in files["product"]] or ["- product: none"]
    lines += [f"- tests: `{name}`" for name in files["tests"]] or ["- tests: none"]

    lines += ["", "## Findings and human decisions", ""]
    if data["findings"]:
        lines += [
            "| ID | Source | Severity | Title | Human decision | Resolution |",
            "|---|---|---|---|---|---|",
        ]
        for f in data["findings"]:
            lines.append(
                f"| {f['id']} | {f['source']} | {f['severity']} | {_cell(f['title'])} | "
                f"{f['decision'] or 'PENDING'} | {f['resolution'] or '-'} |"
            )
    else:
        lines.append("No findings were reported.")

    lines += ["", "## Scanners", "", "| Scanner | Result |", "|---|---|"]
    lines += [f"| {name} | {status} |" for name, status in data["scanners"].items()]
    return "\n".join(lines) + "\n"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")
