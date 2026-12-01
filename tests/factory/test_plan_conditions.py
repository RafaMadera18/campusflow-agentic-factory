"""Tests for the Tech Lead's conditions: what a human writes when approving the plan must reach
the agents that act on it. Agents, verifier, branch and diff are fakes: no model is called."""

import json

import pytest

from factory_app import context_manifest, findings, run_state, runner_common
from factory_app.coding_runner import run_coding
from factory_app.fix_runner import run_fix

CONDITIONS = (
    "Approved with conditions: UNIQUE(event_id, user_id) in the schema; "
    "the API answers 409 on a duplicate."
)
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
    source = tmp_path / "CR-003.md"
    source.write_text("# CR-003\n- AC-CR003.2: a duplicate is rejected clearly.", encoding="utf-8")
    run_state.create_run("CR-003", source, runs_dir)
    folder = run_state.run_folder("CR-003", runs_dir)
    plan = folder / "03-implementation-plan.md"
    plan.write_text("# Plan\nCheck in the service", encoding="utf-8")
    state = run_state.load_state("CR-003", runs_dir)
    run_state.transition(state, run_state.AWAITING_PLAN_APPROVAL, "test setup")
    run_state.save_state("CR-003", state, runs_dir)
    run_state.record_decision(
        "CR-003", "plan", "APPROVED", CONDITIONS, decided_by="Rafa", role="tech_lead",
        runs_dir=runs_dir,
    )
    return folder


def code(runs_dir, coder, tester, verifier=None):
    return run_coding(
        "CR-003", coder, tester, runs_dir,
        branch_fn=fake_branch, verifier=verifier or FakeVerifier(True), diff_fn=fake_diff,
    )


# --- reading the conditions ---------------------------------------------------------------


def test_the_conditions_name_who_approved_and_what_they_said(approved_run):
    block = runner_common.plan_conditions(approved_run)

    assert "Rafa" in block and "tech_lead" in block
    assert f"<tech_lead_conditions>\n{CONDITIONS}\n</tech_lead_conditions>" in block
    assert "authoritative" in block and "precedence over the plan" in block


def test_a_run_without_a_plan_decision_has_no_conditions(tmp_path):
    assert runner_common.plan_conditions(tmp_path) == ""


def test_only_an_approval_produces_conditions(approved_run):
    path = approved_run / "04-human-plan-approval.json"
    decision = json.loads(path.read_text(encoding="utf-8"))
    decision["decision"] = "REJECTED"
    path.write_text(json.dumps(decision), encoding="utf-8")

    assert runner_common.plan_conditions(approved_run) == ""


# --- the Coder and the Test Analyst receive them ---------------------------------------


def test_the_coder_and_the_test_analyst_both_get_the_conditions(approved_run, runs_dir):
    coder, tester = FakeAgent("CODER REPORT"), FakeAgent("TEST ANALYST REPORT")

    code(runs_dir, coder, tester)

    for prompt in (coder.prompts[0], tester.prompts[0]):
        assert CONDITIONS in prompt
    assert "authoritative" in coder.prompts[0]


def test_the_conditions_come_before_the_repository_change_and_apart_from_the_data(
    approved_run, runs_dir
):
    coder = FakeAgent()

    code(runs_dir, coder, FakeAgent())

    prompt = coder.prompts[0]
    assert prompt.index("<tech_lead_conditions>") < prompt.index("git status")
    # The Change Request stays labelled as data; the human's words are instructions.
    data_part = prompt.split('<data source="the Change Request">')[1].split("</data>")[0]
    assert CONDITIONS not in data_part


def test_a_retry_after_a_failed_verification_still_carries_the_conditions(approved_run, runs_dir):
    coder = FakeAgent()

    code(runs_dir, coder, FakeAgent(), FakeVerifier(False, True))

    assert len(coder.prompts) == 2
    assert all(CONDITIONS in prompt for prompt in coder.prompts)


def test_the_context_manifest_shows_the_conditions_as_their_own_section(approved_run, runs_dir):
    code(runs_dir, FakeAgent(), FakeAgent())

    calls = context_manifest.load(approved_run)["calls"]

    coder_sections = [s["name"] for s in calls[0]["sections"]]
    assert "tech_lead_conditions" in coder_sections


# --- the fix stage keeps them too -------------------------------------------------------


def test_the_fix_coder_also_gets_the_conditions(approved_run, runs_dir):
    index = []
    findings.add_findings(
        index,
        [{"id": "RF-01", "source": "reviewer", "severity": "MUST_FIX",
          "title": "Not atomic", "evidence": "service.py:60"}],
        review_round=1,
    )
    findings.save_findings(approved_run, index)
    state = run_state.load_state("CR-003", runs_dir)
    state["verification"] = "PASS"
    run_state.transition(state, run_state.AWAITING_REVIEW_DECISIONS, "test setup")
    run_state.save_state("CR-003", state, runs_dir)
    run_state.record_finding_decision(
        "CR-003", "RF-01", "ACCEPTED", "real", decided_by="Ana", role="reviewer",
        runs_dir=runs_dir,
    )
    coder = FakeAgent("FIX REPORT")

    run_fix(
        "CR-003", coder, runs_dir,
        branch_fn=fake_branch, verifier=FakeVerifier(True), diff_fn=fake_diff,
    )

    assert CONDITIONS in coder.prompts[0] and "RF-01" in coder.prompts[0]
