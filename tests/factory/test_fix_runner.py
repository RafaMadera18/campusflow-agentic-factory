"""Tests for the fix slice: authorized findings -> Coder -> re-verification. Every side effect
(agent, verifier, branch, diff) is a fake: no model calls and no git mutations."""

import pytest

from factory_app import findings, run_state
from factory_app.fix_runner import MAX_FIX_ATTEMPTS, run_fix

FIX_REPORT = "FIX REPORT\n- RF-01: promote now happens in one transaction"
GATE_OK = {
    "ok": True,
    "results": [{"command": "pytest -q", "returncode": 0, "stdout": "9 passed", "stderr": ""}],
}
GATE_FAIL = {
    "ok": False,
    "results": [
        {"command": "pytest -q", "returncode": 1, "stdout": "", "stderr": "FAILED test_atomic"}
    ],
}


class FakeAgent:
    def __init__(self, answer=FIX_REPORT):
        self.answer = answer
        self.calls = []

    def __call__(self, prompt, state):
        self.calls.append((prompt, state))
        return self.answer


class FakeVerifier:
    """Returns each outcome once, then repeats the last one."""

    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def __call__(self):
        self.calls += 1
        ok = self.outcomes[min(self.calls - 1, len(self.outcomes) - 1)]
        return GATE_OK if ok else GATE_FAIL


def fake_diff():
    return {"ok": True, "status": " M campusflow/service.py", "diff": "+WAITLIST = True"}


@pytest.fixture
def runs_dir(tmp_path):
    return tmp_path / "runs"


@pytest.fixture
def fix_required_run(runs_dir, tmp_path):
    """A run where a human accepted RF-01, modified SEC-01 and rejected RF-02."""
    source = tmp_path / "CR-001.md"
    source.write_text("# CR-001 - Event Waitlist", encoding="utf-8")
    run_state.create_run("CR-001", source, runs_dir)
    folder = run_state.run_folder("CR-001", runs_dir)
    (folder / "03-implementation-plan.md").write_text("# Plan\nAdd a waitlist", encoding="utf-8")

    index = []
    findings.add_findings(
        index,
        [
            {"id": "RF-01", "source": "reviewer", "severity": "MUST_FIX",
             "title": "Cancel and promote are not atomic", "evidence": "service.py:60"},
            {"id": "RF-02", "source": "reviewer", "severity": "OPTIONAL",
             "title": "Naming", "evidence": "helper do_it"},
            {"id": "SEC-01", "source": "security", "severity": "MUST_FIX",
             "title": "Ownership trusted from the client", "evidence": "api.py:30"},
        ],
        review_round=1,
    )
    findings.save_findings(folder, index)
    state = run_state.load_state("CR-001", runs_dir)
    state["verification"] = "PASS"
    state["iterations"] = 2  # leftovers from the first implementation must not count
    run_state.transition(state, run_state.AWAITING_REVIEW_DECISIONS, "test setup")
    run_state.save_state("CR-001", state, runs_dir)
    for finding_id, decision, reason in (
        ("RF-01", "ACCEPTED", "real consistency bug"),
        ("RF-02", "REJECTED", "style only, not now"),
        ("SEC-01", "MODIFIED", "read the owner from the stored event, never from the request"),
    ):
        run_state.record_finding_decision(
            "CR-001", finding_id, decision, reason, decided_by="Ana", role="reviewer",
            runs_dir=runs_dir,
        )
    return "CR-001"


def run(change_id, runs_dir, coder, verifier=None):
    return run_fix(
        change_id,
        coder,
        runs_dir,
        branch_fn=lambda cid: {"ok": True, "branch": f"cr/{cid}"},
        verifier=verifier or FakeVerifier([True]),
        diff_fn=fake_diff,
    )


def status_of(change_id, runs_dir):
    return run_state.load_state(change_id, runs_dir)["status"]


# --- when a fix may start --------------------------------------------------------------------


def test_a_fix_needs_a_human_to_have_authorized_it(runs_dir, tmp_path):
    source = tmp_path / "CR-009.md"
    source.write_text("# CR-009", encoding="utf-8")
    run_state.create_run("CR-009", source, runs_dir)

    with pytest.raises(run_state.RunStateError, match="FIX_REQUIRED"):
        run("CR-009", runs_dir, FakeAgent())


def test_a_fix_with_nothing_authorized_is_refused(fix_required_run, runs_dir):
    folder = run_state.run_folder(fix_required_run, runs_dir)
    index = findings.load_findings(folder)
    for record in index:
        record["decision"]["decision"] = "REJECTED"  # tamper: nothing authorizes a fix
    findings.save_findings(folder, index)

    with pytest.raises(run_state.RunStateError, match="authorized"):
        run(fix_required_run, runs_dir, FakeAgent())


# --- the fix itself ---------------------------------------------------------------------------


def test_a_green_fix_moves_to_reverification_passed_and_leaves_evidence(fix_required_run, runs_dir):
    result = run(fix_required_run, runs_dir, FakeAgent())

    assert result.status == run_state.FIX_VERIFICATION_PASSED and result.attempts == 1
    assert status_of(fix_required_run, runs_dir) == run_state.FIX_VERIFICATION_PASSED
    folder = run_state.run_folder(fix_required_run, runs_dir)
    assert (folder / "11-fix-report.md").read_text(encoding="utf-8") == FIX_REPORT
    assert (folder / "12-re-verification.txt").read_text(encoding="utf-8").startswith(
        "VERIFICATION: PASS"
    )
    assert run_state.load_state(fix_required_run, runs_dir)["verification"] == "PASS"


def test_the_coder_is_told_to_fix_only_what_a_human_authorized(fix_required_run, runs_dir):
    coder = FakeAgent()

    run(fix_required_run, runs_dir, coder)

    prompt, state = coder.calls[0]
    assert "RF-01" in prompt and "SEC-01" in prompt
    assert "RF-02" not in prompt  # rejected: outside the scope of the fix
    assert "never from the request" in prompt  # the human's MODIFIED instruction travels along
    assert "Cancel and promote are not atomic" in prompt
    assert "regression test" in prompt
    assert state["implementation_plan"].startswith("# Plan")


def test_the_fix_never_approves_or_closes_the_review(fix_required_run, runs_dir):
    run(fix_required_run, runs_dir, FakeAgent())

    gates = run_state.load_state(fix_required_run, runs_dir)["human_gates"]
    assert gates["review"] == "FIXES_AUTHORIZED"  # the re-review and a human still follow
    with pytest.raises(run_state.GateNotApprovedError):
        run_state.require_gate_approved(fix_required_run, "review", runs_dir)


# --- a failing fix ----------------------------------------------------------------------------


def test_a_failed_reverification_goes_back_to_the_coder_with_the_error(fix_required_run, runs_dir):
    coder = FakeAgent()

    result = run(fix_required_run, runs_dir, coder, FakeVerifier([False, True]))

    assert result.status == run_state.FIX_VERIFICATION_PASSED and result.attempts == 2
    assert "FAILED test_atomic" in coder.calls[1][0]  # the failure reaches the Coder as data


def test_the_fix_loop_is_bounded_and_then_stops_for_a_human(fix_required_run, runs_dir):
    verifier = FakeVerifier([False])

    result = run(fix_required_run, runs_dir, FakeAgent(), verifier)

    assert result.status == run_state.FIX_VERIFICATION_FAILED
    assert result.attempts == MAX_FIX_ATTEMPTS + 1 == verifier.calls
    assert status_of(fix_required_run, runs_dir) == run_state.FIX_VERIFICATION_FAILED
    assert run_state.load_state(fix_required_run, runs_dir)["verification"] == "FAIL"


def test_running_again_after_human_intervention_starts_a_new_batch(fix_required_run, runs_dir):
    run(fix_required_run, runs_dir, FakeAgent(), FakeVerifier([False]))
    assert status_of(fix_required_run, runs_dir) == run_state.FIX_VERIFICATION_FAILED

    result = run(fix_required_run, runs_dir, FakeAgent(), FakeVerifier([True]))

    assert result.status == run_state.FIX_VERIFICATION_PASSED


def test_every_attempt_keeps_its_own_report(fix_required_run, runs_dir):
    run(fix_required_run, runs_dir, FakeAgent(), FakeVerifier([False, True]))

    folder = run_state.run_folder(fix_required_run, runs_dir)
    assert (folder / "11-fix-report.attempt-1.md").is_file()
    assert (folder / "12-re-verification.attempt-1.txt").read_text(encoding="utf-8").startswith(
        "VERIFICATION: FAIL"
    )
