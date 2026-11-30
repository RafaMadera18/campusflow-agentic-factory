"""Tests for the human review gate (a decision per finding) and the release gate."""

import json

import pytest

from factory_app import findings, run_state
from factory_app.run_state import GateError


@pytest.fixture
def runs_dir(tmp_path):
    return tmp_path / "runs"


@pytest.fixture
def run(runs_dir, tmp_path):
    source = tmp_path / "CR-001.md"
    source.write_text("# CR-001", encoding="utf-8")
    run_state.create_run("CR-001", source, runs_dir)
    return "CR-001"


def open_review(run, runs_dir, finding_ids=("RF-01", "RF-02")):
    """Put the run where the runners leave it after Reviewer + Security: findings waiting."""
    folder = run_state.run_folder(run, runs_dir)
    index = []
    findings.add_findings(
        index,
        [
            {
                "id": finding_id,
                "source": "reviewer",
                "severity": "MUST_FIX",
                "title": f"title {finding_id}",
                "evidence": "evidence",
            }
            for finding_id in finding_ids
        ],
        review_round=1,
    )
    findings.save_findings(folder, index)
    state = run_state.load_state(run, runs_dir)
    run_state.transition(state, run_state.AWAITING_REVIEW_DECISIONS, "test setup")
    run_state.save_state(run, state, runs_dir)


def decide_finding(run, runs_dir, finding_id, decision="ACCEPTED", reason="because", **overrides):
    arguments = {"decided_by": "Ana", "role": "reviewer", "runs_dir": runs_dir} | overrides
    return run_state.record_finding_decision(run, finding_id, decision, reason, **arguments)


def approve_review(run, runs_dir, decision="APPROVED"):
    return run_state.record_decision(
        run,
        "review",
        decision,
        "review closed",
        decided_by="Ana",
        role="reviewer",
        runs_dir=runs_dir,
    )


def status_of(run, runs_dir):
    return run_state.load_state(run, runs_dir)["status"]


# --- one decision per finding --------------------------------------------------------------


def test_findings_can_only_be_decided_while_the_run_waits_for_them(run, runs_dir):
    with pytest.raises(GateError, match="AWAITING_REVIEW_DECISIONS"):
        decide_finding(run, runs_dir, "RF-01")


def test_only_the_reviewer_role_decides_findings(run, runs_dir):
    open_review(run, runs_dir)

    with pytest.raises(GateError, match="role"):
        decide_finding(run, runs_dir, "RF-01", role="release_manager")


def test_a_decision_is_stored_on_the_finding_and_in_the_decisions_log(run, runs_dir):
    open_review(run, runs_dir)

    decide_finding(run, runs_dir, "RF-01", "ACCEPTED", reason="real bug")

    folder = run_state.run_folder(run, runs_dir)
    stored = findings.load_findings(folder)[0]
    assert stored["decision"]["decision"] == "ACCEPTED"
    assert stored["decision"]["decided_by"] == "Ana"
    log = json.loads((folder / "10-human-review-decisions.json").read_text(encoding="utf-8"))
    assert log["decisions"][0]["finding_id"] == "RF-01"
    assert log["decisions"][0]["reason"] == "real bug"
    assert log["decisions"][0]["role"] == "reviewer"


def test_the_run_waits_until_every_finding_has_a_decision(run, runs_dir):
    open_review(run, runs_dir)

    decide_finding(run, runs_dir, "RF-01", "ACCEPTED")

    assert status_of(run, runs_dir) == run_state.AWAITING_REVIEW_DECISIONS


def test_accepting_a_finding_authorizes_the_fix_once_all_are_decided(run, runs_dir):
    open_review(run, runs_dir)
    decide_finding(run, runs_dir, "RF-01", "ACCEPTED")

    decide_finding(run, runs_dir, "RF-02", "REJECTED", reason="false positive")

    assert status_of(run, runs_dir) == run_state.FIX_REQUIRED
    assert run_state.load_state(run, runs_dir)["human_gates"]["review"] == "FIXES_AUTHORIZED"


def test_modifying_a_finding_also_authorizes_a_fix(run, runs_dir):
    open_review(run, runs_dir, ["RF-01"])

    decide_finding(run, runs_dir, "RF-01", "MODIFIED", reason="fix only the commit")

    assert status_of(run, runs_dir) == run_state.FIX_REQUIRED


def test_rejecting_or_deferring_everything_authorizes_no_fix(run, runs_dir):
    open_review(run, runs_dir)
    decide_finding(run, runs_dir, "RF-01", "REJECTED")

    decide_finding(run, runs_dir, "RF-02", "DEFERRED")

    # Nothing to fix: the reviewer still closes the review explicitly.
    assert status_of(run, runs_dir) == run_state.AWAITING_REVIEW_DECISIONS


# --- closing the review gate -----------------------------------------------------------------


def test_the_review_cannot_be_approved_while_a_finding_has_no_decision(run, runs_dir):
    open_review(run, runs_dir)
    decide_finding(run, runs_dir, "RF-01", "REJECTED")

    with pytest.raises(GateError, match="RF-02"):
        approve_review(run, runs_dir)

    assert status_of(run, runs_dir) == run_state.AWAITING_REVIEW_DECISIONS


def test_a_review_without_pending_findings_is_approved_and_goes_to_consolidation(run, runs_dir):
    open_review(run, runs_dir)
    decide_finding(run, runs_dir, "RF-01", "REJECTED")
    decide_finding(run, runs_dir, "RF-02", "DEFERRED")

    approve_review(run, runs_dir)

    assert status_of(run, runs_dir) == run_state.READY_TO_CONSOLIDATE
    log = json.loads(
        (run_state.run_folder(run, runs_dir) / "10-human-review-decisions.json").read_text(
            encoding="utf-8"
        )
    )
    assert log["decisions"][-1]["finding_id"] is None  # the gate decision itself
    assert log["decisions"][-1]["decision"] == "APPROVED"
    run_state.require_gate_approved(run, "review", runs_dir)  # must not raise


def test_a_review_with_no_findings_at_all_can_be_approved(run, runs_dir):
    open_review(run, runs_dir, finding_ids=())

    approve_review(run, runs_dir)

    assert status_of(run, runs_dir) == run_state.READY_TO_CONSOLIDATE


def test_the_reviewer_can_reject_the_whole_change(run, runs_dir):
    open_review(run, runs_dir)

    approve_review(run, runs_dir, "REJECTED")

    assert status_of(run, runs_dir) == run_state.NOT_READY


def test_modified_is_not_a_decision_for_the_whole_review(run, runs_dir):
    open_review(run, runs_dir, finding_ids=())

    with pytest.raises(GateError, match="MODIFIED"):
        approve_review(run, runs_dir, "MODIFIED")


# --- release gate -----------------------------------------------------------------------------


def open_release(run, runs_dir):
    state = run_state.load_state(run, runs_dir)
    run_state.transition(state, run_state.AWAITING_RELEASE_DECISION, "test setup")
    run_state.save_state(run, state, runs_dir)


def decide_release(run, runs_dir, decision):
    return run_state.record_decision(
        run,
        "release",
        decision,
        "reason",
        decided_by="Luis",
        role="release_manager",
        runs_dir=runs_dir,
    )


def test_release_only_opens_when_the_run_waits_for_it(run, runs_dir):
    with pytest.raises(GateError, match="AWAITING_RELEASE_DECISION"):
        decide_release(run, runs_dir, "APPROVED")


def test_an_approved_release_tops_at_ready_for_human_merge(run, runs_dir):
    open_release(run, runs_dir)

    decide_release(run, runs_dir, "APPROVED")

    assert status_of(run, runs_dir) == run_state.READY_FOR_HUMAN_MERGE
    evidence = json.loads(
        (run_state.run_folder(run, runs_dir) / "15-release-decision.json").read_text(
            encoding="utf-8"
        )
    )
    assert evidence["role"] == "release_manager"
    with pytest.raises(GateError):
        decide_release(run, runs_dir, "APPROVED")  # decided once


def test_a_rejected_release_is_not_ready(run, runs_dir):
    open_release(run, runs_dir)

    decide_release(run, runs_dir, "REJECTED")

    assert status_of(run, runs_dir) == run_state.NOT_READY
    assert run_state.load_state(run, runs_dir)["human_gates"]["release"] == "REJECTED"
    with pytest.raises(run_state.GateNotApprovedError):
        run_state.require_gate_approved(run, "release", runs_dir)


@pytest.mark.parametrize("decision", ["MODIFIED", "DEFERRED"])
def test_a_modified_or_deferred_release_keeps_waiting(run, runs_dir, decision):
    open_release(run, runs_dir)

    decide_release(run, runs_dir, decision)

    assert status_of(run, runs_dir) == run_state.AWAITING_RELEASE_DECISION
