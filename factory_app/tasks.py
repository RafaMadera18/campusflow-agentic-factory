"""Structured tasks of a plan: TASK-nn -> acceptance criteria -> files.

The Planner ends its plan with machine-readable lines:

    TASK | TASK-01 | AC-CR001.1, AC-CR001.2 | campusflow/service.py, tests/test_x.py | summary

They give the traceability its Task -> Code link and give the review a way to notice a change
that the plan never announced (files outside every task are flagged as out of scope).

Reading is lenient on purpose: a plan with no TASK lines, or with a malformed one, is still a
valid plan. The gap is recorded in ``tasks.json`` and shown in the evidence instead of
spending another model call to rewrite the plan.
"""

from __future__ import annotations

import fnmatch
import json
import re
from dataclasses import dataclass
from pathlib import Path

from .findings import clean_line

TASKS_FILE = "tasks.json"
TASK_LINE = re.compile(r"^TASK\s*\|", re.IGNORECASE)
TASK_ID = re.compile(r"TASK-\d{2,3}")
AC_ID = re.compile(r"AC-[A-Za-z0-9]+(?:\.\d+)*")


@dataclass(frozen=True)
class ParsedTasks:
    tasks: list[dict]
    problems: list[str]  # lines that were skipped, and why


def parse_tasks(plan: str) -> ParsedTasks:
    """Read the TASK lines of a plan. Bad lines are reported in ``problems`` and skipped."""
    tasks: list[dict] = []
    problems: list[str] = []
    for number, raw in enumerate(plan.splitlines(), start=1):
        line = clean_line(raw)
        if not TASK_LINE.match(line):
            continue
        try:
            task = _parse_line(line, number)
        except ValueError as error:
            problems.append(str(error))
            continue
        if any(existing["id"] == task["id"] for existing in tasks):
            problems.append(f"line {number}: duplicate task id {task['id']}; the first one is kept")
            continue
        tasks.append(task)
    return ParsedTasks(tasks, problems)


def _parse_line(line: str, number: int) -> dict:
    parts = [part.strip() for part in line.split("|", 4)]
    if len(parts) != 5:
        raise ValueError(
            f"line {number} is not a valid TASK line "
            "(expected: TASK | id | criteria | files | description)"
        )
    _, task_id, criteria, files, description = parts
    if not TASK_ID.fullmatch(task_id):
        raise ValueError(f"line {number}: id {task_id!r} must look like TASK-01")
    acceptance_criteria = _split(criteria)
    if not acceptance_criteria or not all(AC_ID.fullmatch(ac) for ac in acceptance_criteria):
        raise ValueError(f"line {number}: invalid acceptance criteria {criteria!r}")
    file_list = _split(files)
    if not file_list:
        raise ValueError(f"line {number}: the files list is empty")
    for name in file_list:
        if is_unsafe_path(name):
            raise ValueError(f"line {number}: unsafe path {name!r}; stay inside the repo")
    if not description:
        raise ValueError(f"line {number} is not a valid TASK line: the description is empty")
    return {
        "id": task_id,
        "acceptance_criteria": acceptance_criteria,
        "files": file_list,
        "description": description,
    }


def _split(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def is_unsafe_path(name: str) -> bool:
    normalized = name.replace("\\", "/")
    return normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized) is not None or (
        ".." in normalized.split("/")
    )


# --- matching files against the plan ------------------------------------------------------------
def declares(declared: str, path: str) -> bool:
    """Whether a file the plan declared (exact path, directory or wildcard) covers ``path``."""
    declared = declared.strip().replace("\\", "/")
    path = path.replace("\\", "/")
    if declared.startswith("./"):
        declared = declared[2:]
    if declared.endswith("/"):
        return path.startswith(declared)
    if "*" in declared or "?" in declared:
        return fnmatch.fnmatch(path, declared)
    return path == declared or path.startswith(declared + "/")


def in_scope(tasks: list[dict], extra_files: list[str], path: str) -> bool:
    """Whether ``path`` was announced: by a task of the plan, or by the Tech Lead's approval."""
    return bool(tasks_for_file(tasks, path)) or any(
        declares(declared, path) for declared in extra_files
    )


def tasks_for_file(tasks: list[dict], path: str) -> list[str]:
    """Ids of the tasks whose declared files cover ``path``."""
    return [
        task["id"]
        for task in tasks
        if any(declares(declared, path) for declared in task["files"])
    ]


# --- storage ---------------------------------------------------------------------------
def save_tasks(folder: Path, parsed: ParsedTasks) -> None:
    payload = {"tasks": parsed.tasks, "problems": parsed.problems}
    (Path(folder) / TASKS_FILE).write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_tasks(folder: Path) -> list[dict]:
    path = Path(folder) / TASKS_FILE
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["tasks"]


def load_problems(folder: Path) -> list[str]:
    path = Path(folder) / TASKS_FILE
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["problems"]


def load_extra_scope(folder: Path) -> list[str]:
    """Files the Tech Lead put in scope: in the approval (``--scope-files``) or an amendment.

    The conditions of an approval can require changes the plan never listed, such as a 409 in
    the API. Naming those files explicitly is auditable; trying to read them out of free text
    would not be. Only an APPROVED decision counts, and amendments only add to it.
    """
    folder = Path(folder)
    path = folder / "04-human-plan-approval.json"
    if not path.is_file():
        return []
    decision = json.loads(path.read_text(encoding="utf-8"))
    if decision.get("decision") != "APPROVED":
        return []
    files = list(decision.get("scope_files", []))
    for amendment in load_amendments(folder):
        files.extend(name for name in amendment.get("scope_files", []) if name not in files)
    return files


def load_amendments(folder: Path) -> list[dict]:
    """The Tech Lead's amendments to the approved plan, oldest first (none if there are none)."""
    path = Path(folder) / "04b-plan-amendments.json"
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get("decisions", [])
