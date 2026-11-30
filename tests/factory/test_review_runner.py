"""Tests for the independent review stage (first review and re-review). No model is called."""

import pytest

from factory_app import findings, review_runner, run_state

CODER_SECRET_CLAIM = "I am sure everything is perfect, trust me"

REVIEW_WITH_FINDINGS = (
    "The change keeps the layers.\n"
    "FINDING | RF-01 | MUST_FIX | Cancel and promote are not atomic | service.py:60 commits twice\n"
    "FINDING | RF-02 | OPTIONAL | Naming | helper is called do_it\n"
)
SECURITY_CLEAN = "No injectable queries.\nFINDINGS: NONE\n"
SECURITY_WITH_FINDING = "FINDING | SEC-01 | MUST_FIX | IDOR | trusts the client owner_id\n"


class FakeAgent:
    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def __call__(self, prompt, state):
        self.calls.append((prompt, state))
        return self.answer


@pytest.fixture
def runs_dir(tmp_path):
    return tmp_path / "runs"


def create_run(runs_dir, tmp_path, status=run_state.VERIFICATION_PASSED, verification_file=None):
    source = tmp_path / "CR-001.md"
    source.write_text("# CR-001\nWaitlist", encoding="utf-8")
    run_state.create_run("CR-001", source, runs_dir)
    folder = run_state.run_folder("CR-001", runs_dir)
    (folder / "03-implementation-plan.md").write_text("# Plan\nAdd waitlist", encoding="utf-8")
    (folder / (verification_file or "07-verification.txt")).write_text(
        "VERIFICATION: PASS\n", encoding="utf-8"
    )
    (folder / "05-coder-report.md").write_text(CODER_SECRET_CLAIM, encoding="utf-8")
    state = run_state.load_state("CR-001", runs_dir)
    state["verification"] = "PASS"
    run_state.transition(state, status, "test setup")
    run_state.save_state("CR-001", state, runs_dir)
    return folder


def fake_scanners(_repo_root):
    return {
        "07a-semgrep.txt": "SCANNER: SKIPPED\n",
        "07b-pip-audit.txt": "SCANNER: SKIPPED\n",
        "07c-secret-scan.txt": "SECRET SCAN: PASS\n",
    }


def review(runs_dir, reviewer, security, diff="bounded diff"):
    return review_runner.run_review(
        "CR-001",
        reviewer,
        security,
        runs_dir,
        scanner_runner=fake_scanners,
        diff_fn=lambda: diff,
    )


# --- first review ---------------------------------------------------------------------------


def test_review_requires_verification_pass(runs_dir, tmp_path):
    source = tmp_path / "CR-002.md"
    source.write_text("# CR-002", encoding="utf-8")
    run_state.create_run("CR-002", source, runs_dir)

    with pytest.raises(run_state.RunStateError, match="VERIFICATION_PASSED"):
        review_runner.run_review(
            "CR-002",
            FakeAgent(SECURITY_CLEAN),
            FakeAgent(SECURITY_CLEAN),
            runs_dir,
            scanner_runner=fake_scanners,
            diff_fn=lambda: "diff",
        )


def test_first_review_saves_reports_findings_and_waits_for_a_human(runs_dir, tmp_path):
    folder = create_run(runs_dir, tmp_path)

    result = review(runs_dir, FakeAgent(REVIEW_WITH_FINDINGS), FakeAgent(SECURITY_WITH_FINDING))

    assert result.status == run_state.AWAITING_REVIEW_DECISIONS
    assert (result.review_round, result.open_findings) == (1, 3)
    assert (folder / "08-review-report.md").read_text(encoding="utf-8") == REVIEW_WITH_FINDINGS
    assert (folder / "09-security-report.md").read_text(encoding="utf-8") == SECURITY_WITH_FINDING
    assert (folder / "07a-semgrep.txt").is_file()
    stored = findings.load_findings(folder)
    assert [f["id"] for f in stored] == ["RF-01", "RF-02", "SEC-01"]
    assert all(f["decision"] is None for f in stored)  # nothing is decided by the factory
    state = run_state.load_state("CR-001", runs_dir)
    assert state["status"] == run_state.AWAITING_REVIEW_DECISIONS
    assert state["review_round"] == 1


def test_a_clean_review_still_waits_for_the_human_to_close_it(runs_dir, tmp_path):
    create_run(runs_dir, tmp_path)

    result = review(runs_dir, FakeAgent(SECURITY_CLEAN), FakeAgent(SECURITY_CLEAN))

    assert result.status == run_state.AWAITING_REVIEW_DECISIONS
    assert result.open_findings == 0


def test_the_two_reviewers_are_isolated_and_never_see_the_coders_claims(runs_dir, tmp_path):
    create_run(runs_dir, tmp_path)
    reviewer, security = FakeAgent(SECURITY_CLEAN), FakeAgent(SECURITY_CLEAN)

    review(runs_dir, reviewer, security)

    assert reviewer.calls[0][1] == {} and security.calls[0][1] == {}  # clean sessions
    reviewer_prompt, security_prompt = reviewer.calls[0][0], security.calls[0][0]
    assert "bounded diff" in reviewer_prompt and "bounded diff" in security_prompt
    assert "07a-semgrep.txt" in security_prompt  # scanners feed only the security review
    assert "07a-semgrep.txt" not in reviewer_prompt
    for prompt in (reviewer_prompt, security_prompt):
        assert CODER_SECRET_CLAIM not in prompt  # independence: no Coder report
    assert "RF-01" in reviewer_prompt and "SEC-01" in security_prompt  # each uses its own ids


@pytest.mark.parametrize(
    ("reviewer_answer", "security_answer", "message"),
    [
        ("Looks good!", SECURITY_CLEAN, "neither"),  # silence is not "no findings"
        (SECURITY_CLEAN, "Looks good!", "neither"),
        (SECURITY_CLEAN, "FINDING | RF-01 | MUST_FIX | t | e", "SEC-"),  # wrong id prefix
    ],
)
def test_a_report_that_cannot_be_read_stops_the_run_but_keeps_the_evidence(
    runs_dir, tmp_path, reviewer_answer, security_answer, message
):
    folder = create_run(runs_dir, tmp_path)

    with pytest.raises(run_state.RunStateError, match=message):
        review(runs_dir, FakeAgent(reviewer_answer), FakeAgent(security_answer))

    assert (folder / "08-review-report.md").is_file()  # what the agent said is not lost
    assert findings.load_findings(folder) == []
    assert run_state.load_state("CR-001", runs_dir)["status"] == run_state.VERIFICATION_PASSED


# --- re-review after a fix ------------------------------------------------------------------


def prepare_re_review(runs_dir, tmp_path):
    """Round 1 found RF-01 and SEC-01; a human accepted both; the fix passed verification."""
    folder = create_run(runs_dir, tmp_path)
    review(runs_dir, FakeAgent(REVIEW_WITH_FINDINGS), FakeAgent(SECURITY_WITH_FINDING))
    run_state.record_finding_decision(
        "CR-001", "RF-01", "ACCEPTED", "real bug", decided_by="Ana", role="reviewer",
        runs_dir=runs_dir,
    )
    run_state.record_finding_decision(
        "CR-001", "RF-02", "REJECTED", "style only", decided_by="Ana", role="reviewer",
        runs_dir=runs_dir,
    )
    run_state.record_finding_decision(
        "CR-001", "SEC-01", "MODIFIED", "check ownership in the service", decided_by="Ana",
        role="reviewer", runs_dir=runs_dir,
    )
    (folder / "12-re-verification.txt").write_text("VERIFICATION: PASS\n", encoding="utf-8")
    state = run_state.load_state("CR-001", runs_dir)
    run_state.transition(state, run_state.FIX_VERIFICATION_PASSED, "test setup")
    run_state.save_state("CR-001", state, runs_dir)
    return folder


def test_re_review_rechecks_only_the_authorized_findings_with_the_human_reason(
    runs_dir, tmp_path
):
    prepare_re_review(runs_dir, tmp_path)
    reviewer = FakeAgent("RECHECK | RF-01 | RESOLVED | one transaction now\nFINDINGS: NONE")
    security = FakeAgent("RECHECK | SEC-01 | RESOLVED | owner read from the DB\nFINDINGS: NONE")

    review(runs_dir, reviewer, security)

    reviewer_prompt, security_prompt = reviewer.calls[0][0], security.calls[0][0]
    assert "RF-01" in reviewer_prompt and "SEC-01" not in reviewer_prompt.split("Never reuse")[0]
    assert "RF-02" not in reviewer_prompt.split("<findings_to_recheck>")[1].split(
        "</findings_to_recheck>"
    )[0]  # a rejected finding is not rechecked
    assert "check ownership in the service" in security_prompt  # the human's instruction
    assert CODER_SECRET_CLAIM not in reviewer_prompt


def test_re_review_closes_resolved_findings_and_writes_its_own_evidence(runs_dir, tmp_path):
    folder = prepare_re_review(runs_dir, tmp_path)

    result = review(
        runs_dir,
        FakeAgent("RECHECK | RF-01 | RESOLVED | one transaction now\nFINDINGS: NONE"),
        FakeAgent("RECHECK | SEC-01 | RESOLVED | owner read from the DB\nFINDINGS: NONE"),
    )

    assert result.status == run_state.AWAITING_REVIEW_DECISIONS and result.review_round == 2
    assert result.open_findings == 0
    text = (folder / "13-re-review.md").read_text(encoding="utf-8")
    assert "## Reviewer" in text and "## Security" in text
    assert findings.authorized(findings.load_findings(folder)) == []
    assert run_state.load_state("CR-001", runs_dir)["human_gates"]["review"] == "PENDING"
    # Nothing is left to decide: the reviewer can now close the review.
    run_state.record_decision(
        "CR-001", "review", "APPROVED", "all fixes verified", decided_by="Ana",
        role="reviewer", runs_dir=runs_dir,
    )
    assert run_state.load_state("CR-001", runs_dir)["status"] == run_state.READY_TO_CONSOLIDATE


def test_an_unresolved_finding_and_a_new_one_go_back_to_the_human(runs_dir, tmp_path):
    folder = prepare_re_review(runs_dir, tmp_path)

    result = review(
        runs_dir,
        FakeAgent(
            "RECHECK | RF-01 | NOT_RESOLVED | still two commits\n"
            "FINDING | RF-03 | SHOULD_FIX | New helper has no test | campusflow/waitlist.py"
        ),
        FakeAgent("RECHECK | SEC-01 | RESOLVED | fine\nFINDINGS: NONE"),
    )

    assert result.open_findings == 2
    index = {f["id"]: f for f in findings.load_findings(folder)}
    assert index["RF-01"]["decision"] is None  # a human must decide again
    assert index["RF-01"]["history"][0]["previous_decision"]["decision"] == "ACCEPTED"
    assert index["RF-03"]["round_opened"] == 2
    assert index["SEC-01"]["resolution"] == "RESOLVED"


def test_re_review_refuses_a_report_that_skips_a_recheck(runs_dir, tmp_path):
    prepare_re_review(runs_dir, tmp_path)

    with pytest.raises(run_state.RunStateError, match="RF-01"):
        review(
            runs_dir,
            FakeAgent("FINDINGS: NONE"),  # forgot to say what happened to RF-01
            FakeAgent("RECHECK | SEC-01 | RESOLVED | fine\nFINDINGS: NONE"),
        )

    assert run_state.load_state("CR-001", runs_dir)["status"] == run_state.FIX_VERIFICATION_PASSED
