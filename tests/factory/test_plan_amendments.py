"""Tests for the Tech Lead's amendments: guidance a human adds to an approved plan when the
Verification Gate stays red and the agents are stuck. The approval itself is never edited; the
amendment is a new, signed entry that reaches the agents next to the original conditions."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from factory_app import run_state, runner_common, tasks
from factory_app.coding_runner import run_coding
from factory_app.fix_runner import run_fix

ROOT = Path(__file__).resolve().parents[2]
CONDITIONS = "Approved with conditions: modify_event lives in the Service."
AMENDMENT = "API tests must not share one SQLite connection across threads."
AMENDMENT_LOG = "04b-plan-amendments.json"
GATE_OK = {
    "ok": True,
    "results": [{"command": "pytest -q", "returncode": 0, "stdout": "9 passed", "stderr": ""}],
}
GATE_FAIL = {
    "ok": False,
    "results": [{"command": "pytest -q", "returncode": 1, "stdout": "", "stderr": "FAILED"}],
}


class FakeAgent:
    def __init__(self, answer="REPORT"):
        self.answer = answer
        self.prompts = []

    def __call__(self, prompt, state):
        self.prompts.append(prompt)
        return self.answer


class FakeVerifier:
    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def __call__(self):
        self.calls += 1
        return GATE_OK if self.outcomes[min(self.calls - 1, len(self.outcomes) - 1)] else GATE_FAIL


def fake_branch(change_id):
    return {"ok": True, "branch": f"cr/{change_id}"}


def fake_diff():
    return {"ok": True, "status": " M campusflow/service.py", "diff": "+X = 1"}


@pytest.fixture
def runs_dir(tmp_path):
    return tmp_path / "runs"


@pytest.fixture
def approved_run(runs_dir, tmp_path):
    source = tmp_path / "CR-002.md"
    source.write_text("# CR-002\n- AC-CR002.1: the owner can modify an event.", encoding="utf-8")
    run_state.create_run("CR-002", source, runs_dir)
    folder = run_state.run_folder("CR-002", runs_dir)
    (folder / "03-implementation-plan.md").write_text("# Plan", encoding="utf-8")
    state = run_state.load_state("CR-002", runs_dir)
    run_state.transition(state, run_state.AWAITING_PLAN_APPROVAL, "test setup")
    run_state.save_state("CR-002", state, runs_dir)
    run_state.record_decision(
        "CR-002", "plan", "APPROVED", CONDITIONS, decided_by="Rafa", role="tech_lead",
        runs_dir=runs_dir, scope_files=["campusflow/repository.py"],
    )
    return folder


def set_status(runs_dir, status):
    state = run_state.load_state("CR-002", runs_dir)
    run_state.transition(state, status, "test setup")
    run_state.save_state("CR-002", state, runs_dir)


@pytest.fixture
def stuck_run(approved_run, runs_dir):
    """The Coder spent its retries and the Verification Gate is still red."""
    set_status(runs_dir, run_state.VERIFICATION_FAILED)
    return approved_run


def amend(runs_dir, text=AMENDMENT, **overrides):
    arguments = {"decided_by": "Rafa", "role": "tech_lead", "runs_dir": runs_dir}
    arguments.update(overrides)
    return run_state.record_plan_amendment("CR-002", text, **arguments)


def log_of(folder):
    return json.loads((folder / AMENDMENT_LOG).read_text(encoding="utf-8"))["decisions"]


# --- recording an amendment ---------------------------------------------------------------


def test_an_amendment_is_a_signed_entry_in_its_own_log(stuck_run, runs_dir):
    path = amend(runs_dir)

    assert path.name == AMENDMENT_LOG
    entry = log_of(stuck_run)[0]
    assert entry["instruction"] == AMENDMENT
    assert entry["decided_by"] == "Rafa" and entry["role"] == "tech_lead"
    assert entry["change_id"] == "CR-002" and entry["recorded_at"]


def test_the_original_approval_is_never_touched(stuck_run, runs_dir):
    before = (stuck_run / "04-human-plan-approval.json").read_text(encoding="utf-8")

    amend(runs_dir)

    assert (stuck_run / "04-human-plan-approval.json").read_text(encoding="utf-8") == before


def test_amendments_accumulate_and_none_is_lost(stuck_run, runs_dir):
    amend(runs_dir, "First guidance")
    amend(runs_dir, "Second guidance")

    assert [e["instruction"] for e in log_of(stuck_run)] == ["First guidance", "Second guidance"]


def test_the_run_keeps_its_status_and_the_history_notes_who_amended(stuck_run, runs_dir):
    amend(runs_dir)

    state = run_state.load_state("CR-002", runs_dir)
    assert state["status"] == run_state.VERIFICATION_FAILED
    assert state["human_gates"]["plan"] == "APPROVED"
    assert "plan amendment" in state["history"][-1]["note"]
    assert "Rafa" in state["history"][-1]["note"]


def test_it_is_also_allowed_when_the_fix_cycle_is_stuck(approved_run, runs_dir):
    set_status(runs_dir, run_state.FIX_VERIFICATION_FAILED)

    amend(runs_dir)

    assert len(log_of(approved_run)) == 1


# --- what it refuses -------------------------------------------------------------------


@pytest.mark.parametrize(
    "status",
    [
        run_state.AWAITING_PLAN_APPROVAL,
        run_state.PLAN_APPROVED,
        run_state.VERIFICATION_PASSED,
        run_state.AWAITING_REVIEW_DECISIONS,
        run_state.READY_FOR_HUMAN_MERGE,
    ],
)
def test_an_amendment_is_only_for_a_run_that_is_stuck(approved_run, runs_dir, status):
    set_status(runs_dir, status)

    with pytest.raises(run_state.GateError, match="VERIFICATION_FAILED"):
        amend(runs_dir)

    assert not (approved_run / AMENDMENT_LOG).exists()


def test_an_agent_style_role_cannot_amend(stuck_run, runs_dir):
    with pytest.raises(run_state.GateError, match="role"):
        amend(runs_dir, role="coder")


@pytest.mark.parametrize("overrides", [{"decided_by": " "}, {"text": "  "}])
def test_a_person_and_an_instruction_are_mandatory(stuck_run, runs_dir, overrides):
    text = overrides.pop("text", AMENDMENT)

    with pytest.raises(run_state.GateError):
        amend(runs_dir, text, **overrides)


def test_a_plan_that_was_never_approved_cannot_be_amended(stuck_run, runs_dir):
    state = run_state.load_state("CR-002", runs_dir)
    state["human_gates"]["plan"] = "PENDING"
    run_state.save_state("CR-002", state, runs_dir)

    with pytest.raises(run_state.GateError, match="APPROVED"):
        amend(runs_dir)


# --- the amendment can widen the scope, like the approval --------------------------------


def test_an_amendment_can_put_more_files_in_scope(stuck_run, runs_dir):
    amend(runs_dir, scope_files=["campusflow/domain.py"])

    assert tasks.load_extra_scope(stuck_run) == ["campusflow/repository.py", "campusflow/domain.py"]


def test_unsafe_scope_files_are_refused(stuck_run, runs_dir):
    for bad in ("../outside.py", "/etc/passwd", ""):
        with pytest.raises(run_state.GateError, match="invalid scope file"):
            amend(runs_dir, scope_files=[bad])

    assert not (stuck_run / AMENDMENT_LOG).exists()


def test_a_run_without_amendments_keeps_exactly_its_approved_scope(approved_run):
    assert tasks.load_extra_scope(approved_run) == ["campusflow/repository.py"]


# --- the agents receive it -------------------------------------------------------------


def test_the_amendment_comes_after_the_conditions_in_their_own_section(stuck_run, runs_dir):
    amend(runs_dir)

    block = runner_common.plan_conditions(stuck_run)

    assert f"<tech_lead_conditions>\n{CONDITIONS}" in block
    assert f"<tech_lead_amendments>\n1. {AMENDMENT}\n</tech_lead_amendments>" in block
    assert block.index("<tech_lead_conditions>") < block.index("<tech_lead_amendments>")
    assert "later" in block and "Rafa" in block


def test_every_amendment_is_listed_in_order(stuck_run, runs_dir):
    amend(runs_dir, "First guidance")
    amend(runs_dir, "Second guidance")

    block = runner_common.plan_conditions(stuck_run)

    assert "1. First guidance\n2. Second guidance" in block


def test_without_amendments_the_block_is_the_one_from_before(approved_run):
    block = runner_common.plan_conditions(approved_run)

    assert "tech_lead_amendments" not in block


def test_the_coder_and_the_test_analyst_get_it_when_the_coder_is_run_again(stuck_run, runs_dir):
    amend(runs_dir)
    coder, tester = FakeAgent(), FakeAgent()

    run_coding(
        "CR-002", coder, tester, runs_dir,
        branch_fn=fake_branch, verifier=FakeVerifier(True), diff_fn=fake_diff,
    )

    for prompt in (coder.prompts[0], tester.prompts[0]):
        assert AMENDMENT in prompt and CONDITIONS in prompt


def test_the_fix_coder_gets_it_too(approved_run, runs_dir):
    from factory_app import findings

    index = []
    findings.add_findings(
        index,
        [{"id": "RF-01", "source": "reviewer", "severity": "MUST_FIX", "title": "Bug",
          "evidence": "service.py:60"}],
        review_round=1,
    )
    findings.save_findings(approved_run, index)
    state = run_state.load_state("CR-002", runs_dir)
    state["verification"] = "PASS"
    run_state.transition(state, run_state.AWAITING_REVIEW_DECISIONS, "test setup")
    run_state.save_state("CR-002", state, runs_dir)
    run_state.record_finding_decision(
        "CR-002", "RF-01", "ACCEPTED", "real", decided_by="Ana", role="reviewer",
        runs_dir=runs_dir,
    )
    set_status(runs_dir, run_state.FIX_VERIFICATION_FAILED)
    amend(runs_dir)
    coder = FakeAgent("FIX REPORT")

    # A stuck fix cycle is resumed by a human; the fix runner starts again from FIX_REQUIRED.
    set_status(runs_dir, run_state.FIX_REQUIRED)
    run_fix(
        "CR-002", coder, runs_dir,
        branch_fn=fake_branch, verifier=FakeVerifier(True), diff_fn=fake_diff,
    )

    assert AMENDMENT in coder.prompts[0]


# --- the command line ---------------------------------------------------------------------


def load_script():
    path = ROOT / "scripts" / "amend_plan.py"
    spec = importlib.util.spec_from_file_location("amend_plan_script", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def argv(monkeypatch, *arguments):
    monkeypatch.setattr(sys, "argv", ["amend_plan.py", "CR-002", AMENDMENT, *arguments])


def test_the_script_passes_person_role_and_scope_to_the_recorder(monkeypatch, capsys):
    script = load_script()
    calls = []

    def fake_record(change_id, text, **kwargs):
        calls.append((change_id, text, kwargs))
        return ROOT / "runs" / "CR-002" / AMENDMENT_LOG

    monkeypatch.setattr(script.run_state, "record_plan_amendment", fake_record)
    monkeypatch.setattr(script.run_state, "load_state", lambda change_id: {"status": "X"})
    argv(monkeypatch, "--by", "Rafa", "--role", "Tech_Lead", "--scope-files", "campusflow/a.py")

    script.main()

    change_id, text, kwargs = calls[0]
    assert (change_id, text) == ("CR-002", AMENDMENT)
    assert kwargs["decided_by"] == "Rafa" and kwargs["role"] == "tech_lead"
    assert kwargs["scope_files"] == ["campusflow/a.py"]
    assert "Recorded" in capsys.readouterr().out


def test_the_script_reports_a_refusal_instead_of_a_traceback(monkeypatch):
    script = load_script()

    def refuse(*args, **kwargs):
        raise run_state.GateError("not stuck")

    monkeypatch.setattr(script.run_state, "record_plan_amendment", refuse)
    argv(monkeypatch, "--by", "Rafa", "--role", "tech_lead")

    with pytest.raises(SystemExit, match="NOT recorded: not stuck"):
        script.main()


def test_the_script_needs_a_person_and_a_role(monkeypatch):
    script = load_script()
    argv(monkeypatch)

    with pytest.raises(SystemExit):
        script.parse_arguments()
