"""The whole factory in one test, with fake agents: no model, no git, no shortcuts.

Change Request -> Intake -> Planner -> HUMAN plan gate -> Coder -> verification ->
Reviewer + Security -> HUMAN decision per finding -> Fix -> re-verification -> re-review ->
HUMAN review closes -> evidence -> HUMAN release gate -> READY FOR HUMAN MERGE.
"""

import pytest

from factory_app import findings, run_state
from factory_app.coding_runner import run_coding
from factory_app.evidence_runner import run_evidence
from factory_app.fix_runner import run_fix
from factory_app.planning_runner import run_planning
from factory_app.review_runner import run_review

CR_TEXT = "# CR-001\n- AC-CR001.1: below capacity is active.\n- AC-CR001.2: full is waitlisted.\n"
GATE_OK = {
    "ok": True,
    "results": [{"command": "pytest -q", "returncode": 0, "stdout": "ok", "stderr": ""}],
}


def agent(answer):
    return lambda prompt, state: answer


def fake_branch(change_id):
    return {"ok": True, "branch": f"cr/{change_id}"}


def fake_diff():
    return {"ok": True, "status": " M campusflow/service.py", "diff": "+WAITLIST = True"}


def fake_scanners(_repo_root):
    return {
        "07a-semgrep.txt": "SCANNER: SKIPPED\nTool: semgrep\n",
        "07b-pip-audit.txt": "SCANNER: PASS\nTool: pip-audit\n",
        "07c-secret-scan.txt": "SECRET SCAN: PASS\n",
    }


@pytest.fixture
def factory(tmp_path):
    """A run for CR-001 and a repository whose tests cite both acceptance criteria."""
    runs_dir = tmp_path / "runs"
    source = tmp_path / "CR-001.md"
    source.write_text(CR_TEXT, encoding="utf-8")
    run_state.create_run("CR-001", source, runs_dir)
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    (repo / "tests" / "test_waitlist.py").write_text(
        "def test_ac_cr001_1_active():\n    assert 1\n\n"
        "def test_ac_cr001_2_waitlisted():\n    assert 1\n",
        encoding="utf-8",
    )
    return runs_dir, repo


def status(runs_dir):
    return run_state.load_state("CR-001", runs_dir)["status"]


def human(runs_dir, gate, decision, reason="reviewed", role="tech_lead"):
    return run_state.record_decision(
        "CR-001", gate, decision, reason, decided_by="Ana", role=role, runs_dir=runs_dir
    )


def plan_and_code(runs_dir):
    run_planning(
        "CR-001",
        agent("Intake.\nRECOMMENDATION: PROCEED"),
        agent("# Plan\n1. Add a waitlist"),
        runs_dir,
    )
    human(runs_dir, "plan", "APPROVED", "plan is right")
    run_coding(
        "CR-001",
        agent("CODER REPORT"),
        agent("TEST ANALYST REPORT"),
        runs_dir,
        branch_fn=fake_branch,
        verifier=lambda: GATE_OK,
        diff_fn=fake_diff,
    )


def review(runs_dir, reviewer_answer, security_answer):
    return run_review(
        "CR-001",
        agent(reviewer_answer),
        agent(security_answer),
        runs_dir,
        scanner_runner=fake_scanners,
        diff_fn=lambda: "diff",
    )


def test_a_change_goes_from_request_to_ready_for_human_merge(factory):
    runs_dir, repo = factory
    plan_and_code(runs_dir)
    assert status(runs_dir) == run_state.VERIFICATION_PASSED

    # Round 1: the reviewer finds a MUST_FIX and an OPTIONAL; security finds nothing.
    review(
        runs_dir,
        "FINDING | RF-01 | MUST_FIX | Cancel and promote are not atomic | service.py:60\n"
        "FINDING | RF-02 | OPTIONAL | Naming | helper do_it",
        "FINDINGS: NONE",
    )
    assert status(runs_dir) == run_state.AWAITING_REVIEW_DECISIONS

    # The review cannot be closed, and no fix can start, before a human decides each finding.
    with pytest.raises(run_state.GateError):
        human(runs_dir, "review", "APPROVED", role="reviewer")
    with pytest.raises(run_state.RunStateError):
        run_fix("CR-001", agent("FIX"), runs_dir, branch_fn=fake_branch,
                verifier=lambda: GATE_OK, diff_fn=fake_diff)

    for finding_id, decision, reason in (
        ("RF-01", "ACCEPTED", "real bug"),
        ("RF-02", "REJECTED", "style only"),
    ):
        run_state.record_finding_decision(
            "CR-001", finding_id, decision, reason, decided_by="Ana", role="reviewer",
            runs_dir=runs_dir,
        )
    assert status(runs_dir) == run_state.FIX_REQUIRED

    run_fix("CR-001", agent("FIX REPORT"), runs_dir, branch_fn=fake_branch,
            verifier=lambda: GATE_OK, diff_fn=fake_diff)
    assert status(runs_dir) == run_state.FIX_VERIFICATION_PASSED

    # Re-review: the fix is confirmed, a human closes the review, evidence is consolidated.
    review(runs_dir, "RECHECK | RF-01 | RESOLVED | one transaction now\nFINDINGS: NONE",
           "FINDINGS: NONE")
    assert status(runs_dir) == run_state.AWAITING_REVIEW_DECISIONS
    human(runs_dir, "review", "APPROVED", "fix verified", role="reviewer")
    assert status(runs_dir) == run_state.READY_TO_CONSOLIDATE

    result = run_evidence("CR-001", runs_dir, repo)
    assert result.status == run_state.AWAITING_RELEASE_DECISION
    assert result.recommendation == "READY"

    human(runs_dir, "release", "APPROVED", "evidence reviewed", role="release_manager")
    assert status(runs_dir) == run_state.READY_FOR_HUMAN_MERGE  # the most the factory reaches

    visited = [entry["to"] for entry in run_state.load_state("CR-001", runs_dir)["history"]]
    for expected in (
        run_state.AWAITING_PLAN_APPROVAL,
        run_state.PLAN_APPROVED,
        run_state.VERIFICATION_PASSED,
        run_state.AWAITING_REVIEW_DECISIONS,
        run_state.FIX_REQUIRED,
        run_state.FIX_VERIFICATION_PASSED,
        run_state.READY_TO_CONSOLIDATE,
        run_state.AWAITING_RELEASE_DECISION,
        run_state.READY_FOR_HUMAN_MERGE,
    ):
        assert expected in visited
    assert visited.index(run_state.FIX_REQUIRED) < visited.index(run_state.FIX_VERIFICATION_PASSED)


def test_the_evidence_package_is_complete_and_traceable(factory):
    runs_dir, repo = factory
    plan_and_code(runs_dir)
    review(runs_dir, "FINDINGS: NONE", "FINDINGS: NONE")
    human(runs_dir, "review", "APPROVED", "nothing to fix", role="reviewer")
    run_evidence("CR-001", runs_dir, repo)

    folder = run_state.run_folder("CR-001", runs_dir)
    names = {path.name for path in folder.iterdir()}
    for expected in (
        "00-change-request.md", "01-intake-report.md", "03-implementation-plan.md",
        "04-human-plan-approval.json", "05-coder-report.md", "06-test-analysis.md",
        "07-verification.txt", "08-review-report.md", "09-security-report.md",
        "10-human-review-decisions.json", "14-evidence-summary.md", "traceability.md",
        "factory-run.json", "findings.json",
    ):
        assert expected in names, expected
    traceability = (folder / "traceability.md").read_text(encoding="utf-8")
    assert "test_ac_cr001_1_active" in traceability and "NO TEST FOUND" not in traceability


def test_a_human_can_reject_the_change_at_the_release_gate(factory):
    runs_dir, repo = factory
    plan_and_code(runs_dir)
    review(runs_dir, "FINDINGS: NONE", "FINDINGS: NONE")
    human(runs_dir, "review", "APPROVED", "nothing to fix", role="reviewer")
    run_evidence("CR-001", runs_dir, repo)

    human(runs_dir, "release", "REJECTED", "scanners were skipped", role="release_manager")

    assert status(runs_dir) == run_state.NOT_READY


def test_evidence_cannot_be_consolidated_before_the_review_is_closed(factory):
    runs_dir, repo = factory
    plan_and_code(runs_dir)
    review(runs_dir, "FINDING | RF-01 | MUST_FIX | t | e", "FINDINGS: NONE")

    with pytest.raises(run_state.RunStateError, match="READY_TO_CONSOLIDATE"):
        run_evidence("CR-001", runs_dir, repo)
    assert findings.undecided(findings.load_findings(run_state.run_folder("CR-001", runs_dir)))
