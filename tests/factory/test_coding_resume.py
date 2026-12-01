"""Tests for resuming the implementation stage after the Coder finished but the run was cut short
(a rate limit on the Test Analyst, for instance). Agents, verifier, branch and diff are fakes."""

import pytest

from factory_app import run_state
from factory_app.coding_runner import run_coding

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
        self.calls = 0

    def __call__(self, prompt, state):
        self.calls += 1
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


class FakeVerifier:
    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def __call__(self):
        self.calls += 1
        return GATE_OK if self.outcomes[min(self.calls - 1, len(self.outcomes) - 1)] else GATE_FAIL


class RateLimited(Exception):
    code = 429


@pytest.fixture
def runs_dir(tmp_path):
    return tmp_path / "runs"


@pytest.fixture
def approved_run(runs_dir, tmp_path):
    source = tmp_path / "CR-003.md"
    source.write_text("# CR-003", encoding="utf-8")
    run_state.create_run("CR-003", source, runs_dir)
    folder = run_state.run_folder("CR-003", runs_dir)
    (folder / "03-implementation-plan.md").write_text("# Plan", encoding="utf-8")
    state = run_state.load_state("CR-003", runs_dir)
    run_state.transition(state, run_state.AWAITING_PLAN_APPROVAL, "test setup")
    run_state.save_state("CR-003", state, runs_dir)
    run_state.record_decision(
        "CR-003", "plan", "APPROVED", "ok", decided_by="Rafa", role="tech_lead",
        runs_dir=runs_dir,
    )
    return folder


def code(runs_dir, coder, tester, verifier):
    return run_coding(
        "CR-003", coder, tester, runs_dir,
        branch_fn=lambda change_id: {"ok": True, "branch": f"cr/{change_id}"},
        verifier=verifier,
        diff_fn=lambda: {"ok": True, "status": " M campusflow/service.py", "diff": "+X = 1"},
    )


def status_of(runs_dir):
    return run_state.load_state("CR-003", runs_dir)["status"]


@pytest.fixture
def cut_short(approved_run, runs_dir):
    """The Coder finished, then the Test Analyst hit a rate limit: the run stops half way."""
    coder = FakeAgent("CODER REPORT: files changed")
    with pytest.raises(RateLimited):
        code(runs_dir, coder, FakeAgent(RateLimited("429")), FakeVerifier(True))
    assert status_of(runs_dir) == run_state.CODING_COMPLETE
    return coder


def test_a_run_cut_short_after_the_coder_resumes_without_calling_the_coder_again(
    cut_short, runs_dir
):
    coder, tester, verifier = FakeAgent(), FakeAgent("TEST ANALYST REPORT"), FakeVerifier(True)

    result = code(runs_dir, coder, tester, verifier)

    assert coder.calls == 0  # the model call that already succeeded is not paid for twice
    assert tester.calls == 1 and verifier.calls == 1
    assert result.status == run_state.VERIFICATION_PASSED
    assert result.attempts == 0  # no Coder invocation in this run


def test_the_resumed_run_keeps_the_coder_report_it_already_had(cut_short, approved_run, runs_dir):
    code(runs_dir, FakeAgent("SHOULD NOT BE WRITTEN"), FakeAgent("ANALYSIS"), FakeVerifier(True))

    report = (approved_run / "05-coder-report.md").read_text(encoding="utf-8")
    assert report == "CODER REPORT: files changed"
    assert not list(approved_run.glob("05-coder-report.attempt-*"))
    assert (approved_run / "06-test-analysis.md").read_text(encoding="utf-8") == "ANALYSIS"


def test_if_the_resumed_verification_fails_the_coder_gets_its_normal_retry(cut_short, runs_dir):
    coder, tester = FakeAgent("FIX ATTEMPT"), FakeAgent("ANALYSIS")

    result = code(runs_dir, coder, tester, FakeVerifier(False, True))

    assert coder.calls == 1  # only the retry after the failed verification
    assert tester.calls == 2
    assert result.status == run_state.VERIFICATION_PASSED


def test_the_fix_budget_is_not_reset_by_resuming(cut_short, runs_dir):
    coder, tester = FakeAgent(), FakeAgent()

    result = code(runs_dir, coder, tester, FakeVerifier(False))

    # 2 retries after the first red verification, exactly as in a run that was never cut short.
    assert result.status == run_state.VERIFICATION_FAILED
    assert coder.calls == 2 and tester.calls == 3


def test_resuming_without_the_coder_report_is_reported_not_invented(
    cut_short, approved_run, runs_dir
):
    (approved_run / "05-coder-report.md").unlink()

    with pytest.raises(run_state.RunStateError, match="05-coder-report.md"):
        code(runs_dir, FakeAgent(), FakeAgent(), FakeVerifier(True))


def test_the_resume_is_noted_in_the_history(cut_short, runs_dir):
    code(runs_dir, FakeAgent(), FakeAgent("ANALYSIS"), FakeVerifier(True))

    notes = [entry["note"] for entry in run_state.load_state("CR-003", runs_dir)["history"]]
    assert any("resumed" in note for note in notes)


def test_a_run_that_never_started_still_calls_the_coder(approved_run, runs_dir):
    coder = FakeAgent("CODER REPORT")

    code(runs_dir, coder, FakeAgent("ANALYSIS"), FakeVerifier(True))

    assert coder.calls == 1


@pytest.mark.parametrize(
    "status", [run_state.INTAKE_PENDING, run_state.AWAITING_PLAN_APPROVAL, run_state.NOT_READY]
)
def test_other_statuses_are_still_refused(approved_run, runs_dir, status):
    state = run_state.load_state("CR-003", runs_dir)
    run_state.transition(state, status, "test setup")
    run_state.save_state("CR-003", state, runs_dir)

    with pytest.raises(run_state.RunStateError, match="CODING_COMPLETE"):
        code(runs_dir, FakeAgent(), FakeAgent(), FakeVerifier(True))
