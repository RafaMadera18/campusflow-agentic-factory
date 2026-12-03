"""Tests for a correction a person makes by hand to a stuck run. No model is called: the
verifier and the git change are fakes."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from factory_app import evals, findings, human_fix_runner, run_state

ROOT = Path(__file__).resolve().parents[2]
REASON = "removed the unused import in tests/product/test_cr006.py"
GATE_OK = {
    "ok": True,
    "results": [{"command": "pytest -q", "returncode": 0, "stdout": "591 passed", "stderr": ""}],
}
GATE_FAIL = {
    "ok": False,
    "results": [{"command": "ruff", "returncode": 1, "stdout": "F401", "stderr": ""}],
}
STATUS = " M campusflow/service.py\n M tests/product/test_cr006.py"


def change(status=STATUS, diff="-import os"):
    return lambda: {"ok": True, "status": status, "diff": diff}


@pytest.fixture
def runs_dir(tmp_path):
    return tmp_path / "runs"


def make_run(runs_dir, tmp_path, status):
    source = tmp_path / "CR-006.md"
    source.write_text("# CR-006", encoding="utf-8")
    run_state.create_run("CR-006", source, runs_dir)
    state = run_state.load_state("CR-006", runs_dir)
    run_state.transition(state, run_state.AWAITING_PLAN_APPROVAL, "test setup")
    run_state.save_state("CR-006", state, runs_dir)
    run_state.record_decision(
        "CR-006", "plan", "APPROVED", "ok", decided_by="Carlos", role="tech_lead",
        runs_dir=runs_dir,
    )
    state = run_state.load_state("CR-006", runs_dir)
    state["verification"] = "FAIL"
    run_state.transition(state, status, "test setup")
    run_state.save_state("CR-006", state, runs_dir)
    return run_state.run_folder("CR-006", runs_dir)


@pytest.fixture
def stuck(runs_dir, tmp_path):
    return make_run(runs_dir, tmp_path, run_state.VERIFICATION_FAILED)


def fix(runs_dir, *, gate=GATE_OK, diff_fn=None, **overrides):
    arguments = {"decided_by": "Carlos", "role": "tech_lead", "runs_dir": runs_dir}
    arguments.update(overrides)
    return human_fix_runner.run_human_fix(
        "CR-006", REASON, verifier=lambda: gate, diff_fn=diff_fn or change(), **arguments
    )


def status_of(runs_dir):
    return run_state.load_state("CR-006", runs_dir)["status"]


def log_of(folder):
    return json.loads((folder / "05b-human-fixes.json").read_text(encoding="utf-8"))["decisions"]


# --- a correction that passes -----------------------------------------------------------------


def test_a_green_gate_moves_the_stuck_run_on(stuck, runs_dir):
    result = fix(runs_dir)

    assert result.status == run_state.VERIFICATION_PASSED
    state = run_state.load_state("CR-006", runs_dir)
    assert state["status"] == run_state.VERIFICATION_PASSED and state["verification"] == "PASS"
    assert result.files == ["campusflow/service.py", "tests/product/test_cr006.py"]


def test_who_what_why_and_the_result_are_recorded(stuck, runs_dir):
    fix(runs_dir)

    entry = log_of(stuck)[0]
    assert entry["decided_by"] == "Carlos" and entry["role"] == "tech_lead"
    assert entry["reason"] == REASON and entry["verification"] == "PASS"
    assert entry["files"] == ["campusflow/service.py", "tests/product/test_cr006.py"]
    assert len(entry["diff_sha256"]) == 64 and entry["recorded_at"]


def test_the_same_change_always_has_the_same_digest(stuck, runs_dir):
    fix(runs_dir, gate=GATE_FAIL)
    fix(runs_dir, gate=GATE_FAIL)
    fix(runs_dir, gate=GATE_FAIL, diff_fn=change(diff="-import os\n-import sys"))

    first, second, third = (e["diff_sha256"] for e in log_of(stuck))
    assert first == second and first != third


def test_the_verification_evidence_is_rewritten_and_the_old_one_archived(stuck, runs_dir):
    (stuck / "07-verification.txt").write_text("VERIFICATION: FAIL\nold", encoding="utf-8")

    fix(runs_dir)

    assert "VERIFICATION: PASS" in (stuck / "07-verification.txt").read_text(encoding="utf-8")
    assert "old" in (stuck / "07-verification.attempt-1.txt").read_text(encoding="utf-8")


def test_a_readable_markdown_is_left_next_to_the_record(stuck, runs_dir):
    fix(runs_dir)

    text = (stuck / "05b-human-fixes.md").read_text(encoding="utf-8")
    assert text.startswith("# Corrections made by hand to a stuck run")
    assert "**decided_by**: Carlos" in text and REASON in text


def test_it_counts_as_a_human_intervention(stuck, runs_dir):
    fix(runs_dir)

    notes = [entry["note"] for entry in run_state.load_state("CR-006", runs_dir)["history"]]
    assert "human fix by Carlos (tech_lead): verification passed" in notes
    assert evals.HUMAN_DECISION_NOTE.match(notes[-1])


def test_the_review_can_start_right_after(stuck, runs_dir):
    fix(runs_dir)

    state = run_state.load_state("CR-006", runs_dir)
    # run_review only needs a passed verification and the run in VERIFICATION_PASSED
    assert state["verification"] == "PASS" and state["status"] == run_state.VERIFICATION_PASSED


# --- a correction that does not pass -----------------------------------------------------


def test_a_red_gate_leaves_the_run_stuck_and_says_so(stuck, runs_dir):
    result = fix(runs_dir, gate=GATE_FAIL)

    assert result.status == run_state.VERIFICATION_FAILED == status_of(runs_dir)
    assert run_state.load_state("CR-006", runs_dir)["verification"] == "FAIL"
    assert log_of(stuck)[0]["verification"] == "FAIL"
    assert "VERIFICATION: FAIL" in (stuck / "07-verification.txt").read_text(encoding="utf-8")


def test_every_attempt_stays_in_the_log(stuck, runs_dir):
    fix(runs_dir, gate=GATE_FAIL)
    fix(runs_dir, gate=GATE_OK)

    assert [e["verification"] for e in log_of(stuck)] == ["FAIL", "PASS"]
    assert status_of(runs_dir) == run_state.VERIFICATION_PASSED


# --- the fix cycle is covered too -------------------------------------------------------------


def test_a_stuck_fix_cycle_goes_to_its_own_re_verification(runs_dir, tmp_path):
    folder = make_run(runs_dir, tmp_path, run_state.FIX_VERIFICATION_FAILED)

    result = fix(runs_dir)

    assert result.status == run_state.FIX_VERIFICATION_PASSED
    assert "VERIFICATION: PASS" in (folder / "12-re-verification.txt").read_text(encoding="utf-8")
    assert not (folder / "07-verification.txt").exists()


# --- a run cut short before its verification ------------------------------------------------


def test_a_run_cut_short_after_the_coder_can_be_continued_with_a_correction(runs_dir, tmp_path):
    folder = make_run(runs_dir, tmp_path, run_state.CODING_COMPLETE)

    result = fix(runs_dir)

    assert result.status == run_state.VERIFICATION_PASSED == status_of(runs_dir)
    assert "VERIFICATION: PASS" in (folder / "07-verification.txt").read_text(encoding="utf-8")
    assert log_of(folder)[0]["verification"] == "PASS"


def test_a_red_gate_leaves_the_cut_short_run_where_it_was(runs_dir, tmp_path):
    make_run(runs_dir, tmp_path, run_state.CODING_COMPLETE)

    result = fix(runs_dir, gate=GATE_FAIL)

    assert result.status == run_state.CODING_COMPLETE == status_of(runs_dir)


# --- what it refuses ----------------------------------------------------------------------


@pytest.mark.parametrize(
    "status",
    [
        run_state.PLAN_APPROVED,
        run_state.VERIFICATION_PASSED,
        run_state.AWAITING_REVIEW_DECISIONS,
        run_state.READY_FOR_HUMAN_MERGE,
    ],
)
def test_it_is_only_for_a_stuck_run(runs_dir, tmp_path, status):
    folder = make_run(runs_dir, tmp_path, status)

    with pytest.raises(run_state.RunStateError, match="stuck run"):
        fix(runs_dir)

    assert not (folder / "05b-human-fixes.json").exists()


@pytest.mark.parametrize("role", ["coder", "release_manager", "product_owner"])
def test_only_the_people_who_answer_for_the_code_can_record_one(stuck, runs_dir, role):
    with pytest.raises(run_state.GateError, match="role"):
        fix(runs_dir, role=role)

    assert not (stuck / "05b-human-fixes.json").exists()


@pytest.mark.parametrize("overrides", [{"decided_by": " "}])
def test_a_person_is_mandatory(stuck, runs_dir, overrides):
    with pytest.raises(run_state.GateError):
        fix(runs_dir, **overrides)


def test_a_reason_is_mandatory(stuck, runs_dir):
    with pytest.raises(run_state.GateError, match="reason"):
        human_fix_runner.run_human_fix(
            "CR-006", "  ", decided_by="Carlos", role="tech_lead", runs_dir=runs_dir,
            verifier=lambda: GATE_OK, diff_fn=change(),
        )


def test_there_must_be_something_to_record(stuck, runs_dir):
    with pytest.raises(run_state.RunStateError, match="nothing to record"):
        fix(runs_dir, diff_fn=change(status="", diff=""))

    assert not (stuck / "05b-human-fixes.json").exists()
    assert status_of(runs_dir) == run_state.VERIFICATION_FAILED


def test_the_plan_must_have_been_approved_by_a_person(stuck, runs_dir):
    state = run_state.load_state("CR-006", runs_dir)
    state["human_gates"]["plan"] = "PENDING"
    run_state.save_state("CR-006", state, runs_dir)

    with pytest.raises(run_state.GateNotApprovedError):
        fix(runs_dir)


def test_without_a_fake_the_real_verification_gate_decides(stuck, runs_dir, monkeypatch):
    monkeypatch.setattr(human_fix_runner.verification, "run_verification_gate", lambda: GATE_FAIL)

    result = human_fix_runner.run_human_fix(
        "CR-006", REASON, decided_by="Carlos", role="tech_lead", runs_dir=runs_dir,
        diff_fn=change(),
    )

    assert result.status == run_state.VERIFICATION_FAILED  # a human cannot skip the gate


def test_findings_and_the_other_evidence_are_not_touched(stuck, runs_dir):
    findings.save_findings(stuck, [])
    before = (stuck / "findings.json").read_text(encoding="utf-8")

    fix(runs_dir)

    assert (stuck / "findings.json").read_text(encoding="utf-8") == before
    assert (stuck / "04-human-plan-approval.json").is_file()


# --- the command line ---------------------------------------------------------------------


def load_script():
    path = ROOT / "scripts" / "record_fix.py"
    spec = importlib.util.spec_from_file_location("record_fix_script", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_script_passes_person_and_role_and_says_what_comes_next(monkeypatch, capsys):
    script = load_script()
    calls = []

    def fake_run(change_id, reason, **kwargs):
        calls.append((change_id, reason, kwargs))
        return human_fix_runner.HumanFixResult(
            "CR-006", run_state.VERIFICATION_PASSED, ["tests/a.py"], GATE_OK
        )

    monkeypatch.setattr(script.human_fix_runner, "run_human_fix", fake_run)
    monkeypatch.setattr(
        sys, "argv", ["record_fix.py", "CR-006", REASON, "--by", "Carlos", "--role", "Tech_Lead"]
    )

    script.main()

    assert calls[0][2] == {"decided_by": "Carlos", "role": "tech_lead"}
    output = capsys.readouterr().out
    assert "tests/a.py" in output and "run_review.py CR-006" in output


def test_the_script_says_when_the_gate_is_still_red(monkeypatch, capsys):
    script = load_script()
    monkeypatch.setattr(
        script.human_fix_runner,
        "run_human_fix",
        lambda *a, **k: human_fix_runner.HumanFixResult(
            "CR-006", run_state.VERIFICATION_FAILED, ["tests/a.py"], GATE_FAIL
        ),
    )
    monkeypatch.setattr(
        sys, "argv", ["record_fix.py", "CR-006", REASON, "--by", "Carlos", "--role", "tech_lead"]
    )

    script.main()

    assert "still red" in capsys.readouterr().out


def test_the_script_reports_a_refusal_instead_of_a_traceback(monkeypatch):
    script = load_script()

    def refuse(*args, **kwargs):
        raise run_state.RunStateError("not stuck")

    monkeypatch.setattr(script.human_fix_runner, "run_human_fix", refuse)
    monkeypatch.setattr(
        sys, "argv", ["record_fix.py", "CR-006", REASON, "--by", "Carlos", "--role", "tech_lead"]
    )

    with pytest.raises(SystemExit, match="NOT recorded: not stuck"):
        script.main()
