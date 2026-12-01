"""Tests for files the Tech Lead adds to the scope when approving the plan.

The conditions of an approval can require changes the plan never listed (a 409 in the API, a
constraint in the schema). Without a way to say so, the scope check flagged those files as
surprises. The approval can now name them, explicitly and auditable, instead of the check
trying to read free text."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from factory_app import deterministic_findings as det
from factory_app import run_state, runner_common, tasks, traceability
from factory_app.run_state import GateError

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def runs_dir(tmp_path):
    return tmp_path / "runs"


@pytest.fixture
def awaiting_plan(runs_dir, tmp_path):
    source = tmp_path / "CR-003.md"
    source.write_text("# CR-003\n- AC-CR003.2: a duplicate is rejected.", encoding="utf-8")
    run_state.create_run("CR-003", source, runs_dir)
    state = run_state.load_state("CR-003", runs_dir)
    run_state.transition(state, run_state.AWAITING_PLAN_APPROVAL, "test setup")
    run_state.save_state("CR-003", state, runs_dir)
    return run_state.run_folder("CR-003", runs_dir)


def approve(runs_dir, decision="APPROVED", **options):
    return run_state.record_decision(
        "CR-003", "plan", decision, "Approved with conditions", decided_by="Rafa",
        role="tech_lead", runs_dir=runs_dir, **options,
    )


def evidence(folder):
    return json.loads((folder / "04-human-plan-approval.json").read_text(encoding="utf-8"))


# --- recording the files in the approval -----------------------------------


def test_the_approval_keeps_the_extra_files_it_put_in_scope(awaiting_plan, runs_dir):
    approve(runs_dir, scope_files=["campusflow/api.py", "campusflow/repository.py"])

    assert evidence(awaiting_plan)["scope_files"] == [
        "campusflow/api.py",
        "campusflow/repository.py",
    ]


def test_an_approval_without_extra_files_records_none(awaiting_plan, runs_dir):
    approve(runs_dir)

    assert "scope_files" not in evidence(awaiting_plan)


def test_windows_separators_are_normalized(awaiting_plan, runs_dir):
    approve(runs_dir, scope_files=["campusflow\\api.py"])

    assert evidence(awaiting_plan)["scope_files"] == ["campusflow/api.py"]


@pytest.mark.parametrize("bad", ["/etc/passwd", "C:/Windows/x.py", "../outside.py", "", "  "])
def test_unsafe_or_empty_paths_are_refused_and_nothing_is_recorded(awaiting_plan, runs_dir, bad):
    with pytest.raises(GateError, match="scope"):
        approve(runs_dir, scope_files=[bad])

    assert not (awaiting_plan / "04-human-plan-approval.json").exists()
    assert run_state.load_state("CR-003", runs_dir)["status"] == run_state.AWAITING_PLAN_APPROVAL


def test_only_an_approval_can_add_files_to_the_scope(awaiting_plan, runs_dir):
    with pytest.raises(GateError, match="APPROVED"):
        approve(runs_dir, decision="MODIFIED", scope_files=["campusflow/api.py"])


def test_only_the_plan_gate_takes_scope_files(awaiting_plan, runs_dir):
    state = run_state.load_state("CR-003", runs_dir)
    run_state.transition(state, run_state.AWAITING_RELEASE_DECISION, "test setup")
    run_state.save_state("CR-003", state, runs_dir)

    with pytest.raises(GateError, match="plan"):
        run_state.record_decision(
            "CR-003", "release", "APPROVED", "ok", decided_by="Rafa", role="release_manager",
            runs_dir=runs_dir, scope_files=["campusflow/api.py"],
        )


# --- reading them back -----------------------------------


def test_the_extra_scope_is_read_from_an_approved_plan(awaiting_plan, runs_dir):
    approve(runs_dir, scope_files=["campusflow/api.py"])

    assert tasks.load_extra_scope(awaiting_plan) == ["campusflow/api.py"]


def test_a_run_without_an_approval_has_no_extra_scope(tmp_path):
    assert tasks.load_extra_scope(tmp_path) == []


def test_extra_scope_from_a_decision_that_is_not_an_approval_is_ignored(awaiting_plan, runs_dir):
    approve(runs_dir, scope_files=["campusflow/api.py"])
    path = awaiting_plan / "04-human-plan-approval.json"
    data = evidence(awaiting_plan)
    data["decision"] = "REJECTED"
    path.write_text(json.dumps(data), encoding="utf-8")

    assert tasks.load_extra_scope(awaiting_plan) == []


def test_a_path_is_in_scope_when_a_task_or_the_tech_lead_declares_it():
    plan = tasks.parse_tasks("TASK | TASK-01 | AC-CR003.2 | campusflow/service.py | check").tasks

    assert tasks.in_scope(plan, [], "campusflow/service.py") is True
    assert tasks.in_scope(plan, [], "campusflow/api.py") is False
    assert tasks.in_scope(plan, ["campusflow/api.py"], "campusflow/api.py") is True
    assert tasks.in_scope(plan, ["campusflow/"], "campusflow/deep/other.py") is True


# --- what the agents are told -----------------------------------


def test_the_agents_are_told_which_extra_files_they_may_change(awaiting_plan, runs_dir):
    approve(runs_dir, scope_files=["campusflow/api.py", "campusflow/repository.py"])

    block = runner_common.plan_conditions(awaiting_plan)

    assert "Approved with conditions" in block  # the reason still comes first
    assert "campusflow/api.py" in block and "campusflow/repository.py" in block
    assert block.index("campusflow/api.py") < block.index("</tech_lead_conditions>")


def test_without_extra_files_the_conditions_block_is_unchanged(awaiting_plan, runs_dir):
    approve(runs_dir)

    block = runner_common.plan_conditions(awaiting_plan)

    assert "in scope" not in block


# --- the scope check -----------------------------------


def _git(root, *args):
    subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, check=False)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "campusflow").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "campusflow" / "service.py").write_text("X = 1\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "factory@example.com")
    _git(root, "config", "user.name", "Factory")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "base")
    return root


def declare_plan(folder):
    line = "TASK | TASK-01 | AC-CR003.2 | campusflow/service.py | the check"
    tasks.save_tasks(folder, tasks.parse_tasks(line))


def test_files_the_tech_lead_added_are_not_flagged_but_others_still_are(
    awaiting_plan, runs_dir, repo
):
    declare_plan(awaiting_plan)
    approve(runs_dir, scope_files=["campusflow/api.py"])
    (repo / "campusflow" / "api.py").write_text("A = 1\n", encoding="utf-8")  # added by the TL
    (repo / "campusflow" / "surprise.py").write_text("S = 1\n", encoding="utf-8")  # not added

    candidates = det.scope_candidates(awaiting_plan, repo)

    assert [c["title"].split()[0] for c in candidates] == ["campusflow/surprise.py"]


def test_without_the_extra_files_the_same_change_is_flagged(awaiting_plan, runs_dir, repo):
    declare_plan(awaiting_plan)
    approve(runs_dir)
    (repo / "campusflow" / "api.py").write_text("A = 1\n", encoding="utf-8")

    assert [c["title"].split()[0] for c in det.scope_candidates(awaiting_plan, repo)] == [
        "campusflow/api.py"
    ]


def test_the_traceability_shows_them_instead_of_calling_them_unplanned(
    awaiting_plan, runs_dir, repo
):
    declare_plan(awaiting_plan)
    approve(runs_dir, scope_files=["campusflow/api.py"])
    (repo / "campusflow" / "api.py").write_text("A = 1\n", encoding="utf-8")

    data = traceability.build_traceability("CR-003", awaiting_plan, repo)
    markdown = traceability.render_traceability(data)

    assert data["unplanned_files"] == []
    assert data["tech_lead_scope"] == ["campusflow/api.py"]
    assert "added to the scope by the Tech Lead" in markdown and "campusflow/api.py" in markdown


# --- the command line -----------------------------------


def load_approve_gate_script():
    path = ROOT / "scripts" / "approve_gate.py"
    spec = importlib.util.spec_from_file_location("approve_gate_script", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_command_line_takes_the_scope_files(monkeypatch):
    script = load_approve_gate_script()
    monkeypatch.setattr(
        sys, "argv",
        ["approve_gate.py", "CR-003", "plan", "APPROVED", "why", "--by", "Rafa",
         "--role", "tech_lead", "--scope-files", "campusflow/api.py", "campusflow/repository.py"],
    )

    args = script.parse_arguments()

    assert args.scope_files == ["campusflow/api.py", "campusflow/repository.py"]


def test_the_command_line_scope_files_are_optional(monkeypatch):
    script = load_approve_gate_script()
    monkeypatch.setattr(
        sys, "argv",
        ["approve_gate.py", "CR-003", "plan", "APPROVED", "why", "--by", "Rafa",
         "--role", "tech_lead"],
    )

    assert script.parse_arguments().scope_files is None
