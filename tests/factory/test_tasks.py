"""Tests for the structured tasks of a plan: TASK-nn -> acceptance criteria -> files."""

import json

import pytest

from factory_app import run_state, tasks

PLAN = """# Plan
Some prose about the approach.

TASK | TASK-01 | AC-CR001.1, AC-CR001.2 | campusflow/service.py, campusflow/repository.py | Waitlist
- `TASK | TASK-02 | AC-CR001.3 | tests/product/test_service.py | FIFO tests`
"""


# --- reading the plan ----------------------------------------------------------------------------


def test_task_lines_are_read_with_their_criteria_and_files():
    parsed = tasks.parse_tasks(PLAN)

    assert parsed.problems == []
    assert parsed.tasks[0] == {
        "id": "TASK-01",
        "acceptance_criteria": ["AC-CR001.1", "AC-CR001.2"],
        "files": ["campusflow/service.py", "campusflow/repository.py"],
        "description": "Waitlist",
    }
    assert parsed.tasks[1]["id"] == "TASK-02" and parsed.tasks[1]["description"] == "FIFO tests"


def test_a_plan_without_task_lines_gives_no_tasks_and_no_error():
    # The plan is still valid evidence; the traceability just reports the gap.
    parsed = tasks.parse_tasks("# Plan\nJust prose, no structure.")

    assert parsed.tasks == [] and parsed.problems == []


@pytest.mark.parametrize(
    ("line", "problem"),
    [
        ("TASK | TASK-1 | AC-CR001.1 | campusflow/a.py | d", "id"),
        ("TASK | TASK-01 | CR001 | campusflow/a.py | d", "criteri"),
        ("TASK | TASK-01 | AC-CR001.1 | | d", "files"),
        ("TASK | TASK-01 | AC-CR001.1 | campusflow/a.py |", "TASK line"),
        ("TASK | TASK-01 | AC-CR001.1 | /etc/passwd | d", "path"),
        ("TASK | TASK-01 | AC-CR001.1 | ../outside.py | d", "path"),
    ],
)
def test_a_bad_task_line_is_reported_and_skipped_not_fatal(line, problem):
    parsed = tasks.parse_tasks(line)

    assert parsed.tasks == []
    assert len(parsed.problems) == 1 and problem in parsed.problems[0]


def test_a_repeated_task_id_is_reported_and_the_first_one_wins():
    parsed = tasks.parse_tasks(
        "TASK | TASK-01 | AC-CR001.1 | a.py | first\nTASK | TASK-01 | AC-CR001.2 | b.py | second"
    )

    assert [t["description"] for t in parsed.tasks] == ["first"]
    assert "duplicate" in parsed.problems[0]


# --- matching files against what the plan declared -----------------------------------------------


@pytest.mark.parametrize(
    ("declared", "path", "expected"),
    [
        ("campusflow/service.py", "campusflow/service.py", True),
        ("campusflow/service.py", "campusflow/api.py", False),
        ("campusflow/", "campusflow/deep/module.py", True),
        ("campusflow", "campusflow/deep/module.py", True),
        ("campusflow/*.py", "campusflow/api.py", True),
        ("campusflow/serv", "campusflow/service.py", False),  # not a directory prefix
        ("tests\\product\\test_a.py", "tests/product/test_a.py", True),  # Windows spelling
    ],
)
def test_declared_files_match_exact_paths_directories_and_wildcards(declared, path, expected):
    assert tasks.declares(declared, path) is expected


def test_a_path_is_in_scope_when_any_task_declares_it():
    plan = tasks.parse_tasks(PLAN).tasks

    assert tasks.tasks_for_file(plan, "campusflow/service.py") == ["TASK-01"]
    assert tasks.tasks_for_file(plan, "campusflow/api.py") == []


# --- storing --------------------------------------------------------------------------------------


def test_tasks_are_saved_in_the_run_and_loaded_back(tmp_path):
    folder = tmp_path / "CR-001"
    folder.mkdir()
    parsed = tasks.parse_tasks(PLAN)

    tasks.save_tasks(folder, parsed)

    saved = json.loads((folder / "tasks.json").read_text(encoding="utf-8"))
    assert saved["tasks"][0]["id"] == "TASK-01" and saved["problems"] == []
    assert tasks.load_tasks(folder) == parsed.tasks
    assert tasks.load_tasks(tmp_path / "missing") == []


def test_the_planning_runner_saves_the_tasks_of_the_plan(tmp_path):
    from factory_app.planning_runner import run_planning

    runs_dir = tmp_path / "runs"
    source = tmp_path / "CR-001.md"
    source.write_text("# CR-001\n- AC-CR001.1: below capacity is active.", encoding="utf-8")
    run_state.create_run("CR-001", source, runs_dir)

    run_planning(
        "CR-001",
        lambda prompt, state: "Fine.\nRECOMMENDATION: PROCEED",
        lambda prompt, state: PLAN,
        runs_dir,
    )

    folder = run_state.run_folder("CR-001", runs_dir)
    assert [t["id"] for t in tasks.load_tasks(folder)] == ["TASK-01", "TASK-02"]


def test_the_planner_is_told_the_task_format():
    from factory_app import prompts

    assert "TASK | TASK-01 | AC-" in prompts.PLANNER_INSTRUCTION
