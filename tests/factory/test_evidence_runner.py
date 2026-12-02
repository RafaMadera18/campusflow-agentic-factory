"""Tests for evidence consolidation: real traceability, a recommendation and the release gate."""

import json

import pytest

from factory_app import evidence_runner, findings, run_state, traceability

CR_TEXT = "# CR-001\n- AC-CR001.1: below capacity is active.\n- AC-CR001.2: full is waitlisted.\n"


@pytest.fixture
def runs_dir(tmp_path):
    return tmp_path / "runs"


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "tests").mkdir(parents=True)
    return root


def cover(repo, *ac_names):
    body = "\n\n".join(f"def test_{name}():\n    assert 1\n" for name in ac_names)
    (repo / "tests" / "test_waitlist.py").write_text(body, encoding="utf-8")


def create_ready_run(runs_dir, tmp_path, *, verification="PASS"):
    """A run whose human review is closed, with one fixed finding and one rejected."""
    source = tmp_path / "CR-001.md"
    source.write_text(CR_TEXT, encoding="utf-8")
    run_state.create_run("CR-001", source, runs_dir)
    folder = run_state.run_folder("CR-001", runs_dir)
    for filename, content in (
        ("03-implementation-plan.md", "# Plan"),
        ("07-verification.txt", "VERIFICATION: PASS"),
        ("08-review-report.md", "review"),
        ("09-security-report.md", "security"),
        ("07a-semgrep.txt", "SCANNER: SKIPPED\nTool: semgrep\n"),
        ("07b-pip-audit.txt", "SCANNER: PASS\nTool: pip-audit\n"),
        ("07c-secret-scan.txt", "SECRET SCAN: PASS\n"),
    ):
        (folder / filename).write_text(content, encoding="utf-8")

    index = []
    findings.add_findings(
        index,
        [
            {"id": "RF-01", "source": "reviewer", "severity": "MUST_FIX",
             "title": "Not atomic", "evidence": "service.py:60"},
            {"id": "SEC-01", "source": "security", "severity": "MUST_FIX",
             "title": "Verbose errors", "evidence": "api.py:12"},
        ],
        review_round=1,
    )
    findings.set_decision(index, "RF-01", "ACCEPTED", "real", decided_by="Ana", role="reviewer")
    findings.apply_rechecks(index, {"RF-01": ("RESOLVED", "fixed")}, review_round=2)
    findings.set_decision(
        index, "SEC-01", "DEFERRED", "tracked in the next sprint", decided_by="Ana", role="reviewer"
    )
    findings.save_findings(folder, index)
    (folder / "10-human-review-decisions.json").write_text("{}", encoding="utf-8")

    state = run_state.load_state("CR-001", runs_dir)
    state["verification"] = verification
    state["review_round"] = 2
    run_state.transition(state, run_state.READY_TO_CONSOLIDATE, "review closed")
    run_state.save_state("CR-001", state, runs_dir)
    return folder


def consolidate(runs_dir, repo):
    return evidence_runner.run_evidence("CR-001", runs_dir, repo)


# --- when consolidation may happen ----------------------------------------------------------


def test_evidence_requires_a_closed_human_review(runs_dir, tmp_path, repo):
    source = tmp_path / "CR-001.md"
    source.write_text("# CR-001", encoding="utf-8")
    run_state.create_run("CR-001", source, runs_dir)

    with pytest.raises(run_state.RunStateError, match="READY_TO_CONSOLIDATE"):
        consolidate(runs_dir, repo)


def test_missing_evidence_is_reported_not_invented(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)
    (folder / "09-security-report.md").unlink()

    with pytest.raises(run_state.RunStateError, match="09-security-report.md"):
        consolidate(runs_dir, repo)

    assert run_state.load_state("CR-001", runs_dir)["status"] == run_state.READY_TO_CONSOLIDATE


# --- what gets written -------------------------------------------------------------------------


def test_consolidation_writes_the_artifacts_and_opens_the_release_gate(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)
    cover(repo, "ac_cr001_1_active", "ac_cr001_2_waitlisted")

    result = consolidate(runs_dir, repo)

    assert result.status == run_state.AWAITING_RELEASE_DECISION
    assert result.recommendation == "READY"
    for name in ("14-evidence-summary.md", "traceability.md", "factory-run.json"):
        assert (folder / name).is_file()
    assert not list(folder.glob("factory-run.attempt-*"))  # written once, nothing to archive
    run = json.loads((folder / "factory-run.json").read_text(encoding="utf-8"))
    assert run["status"] == run_state.AWAITING_RELEASE_DECISION
    assert run["verification"]["status"] == "PASS"
    assert run["recommendation"]["recommendation"] == "READY"
    assert [c["id"] for c in run["traceability"]["acceptance_criteria"]] == [
        "AC-CR001.1",
        "AC-CR001.2",
    ]


def test_the_traceability_is_real_not_a_template(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)
    cover(repo, "ac_cr001_1_active", "ac_cr001_2_waitlisted")

    consolidate(runs_dir, repo)

    text = (folder / "traceability.md").read_text(encoding="utf-8")
    assert "tests/test_waitlist.py::test_ac_cr001_1_active" in text
    assert "RF-01" in text and "SEC-01" in text and "DEFERRED" in text


def test_an_untested_criterion_makes_the_recommendation_not_ready(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)
    cover(repo, "ac_cr001_1_active")  # nothing cites AC-CR001.2

    result = consolidate(runs_dir, repo)

    assert result.recommendation == "NOT READY"
    summary = (folder / "14-evidence-summary.md").read_text(encoding="utf-8")
    assert "**NOT READY**" in summary and "AC-CR001.2" in summary
    # It is only a suggestion: the run still reaches the human gate.
    assert run_state.load_state("CR-001", runs_dir)["status"] == run_state.AWAITING_RELEASE_DECISION


def test_the_summary_shows_caveats_and_risks_the_release_manager_must_weigh(
    runs_dir, tmp_path, repo
):
    folder = create_ready_run(runs_dir, tmp_path)
    cover(repo, "ac_cr001_1_active", "ac_cr001_2_waitlisted")

    consolidate(runs_dir, repo)

    summary = (folder / "14-evidence-summary.md").read_text(encoding="utf-8")
    assert "scanner semgrep was SKIPPED" in summary  # the missing SAST is visible
    assert "SEC-01" in summary and "tracked in the next sprint" in summary  # accepted risk
    assert "1 resolved by a fix" in summary and "1 closed by a human without a fix" in summary
    assert "`traceability.md`" in summary


def test_a_failed_verification_is_a_blocker(runs_dir, tmp_path, repo):
    create_ready_run(runs_dir, tmp_path, verification="FAIL")
    cover(repo, "ac_cr001_1_active", "ac_cr001_2_waitlisted")

    assert consolidate(runs_dir, repo).recommendation == "NOT READY"


# --- the release gate after consolidation ------------------------------------------------------


@pytest.mark.parametrize(
    ("decision", "expected"),
    [("APPROVED", run_state.READY_FOR_HUMAN_MERGE), ("REJECTED", run_state.NOT_READY)],
)
def test_the_release_manager_decides_even_against_the_recommendation(
    runs_dir, tmp_path, repo, decision, expected
):
    create_ready_run(runs_dir, tmp_path)
    cover(repo, "ac_cr001_1_active")  # recommendation: NOT READY
    consolidate(runs_dir, repo)

    run_state.record_decision(
        "CR-001", "release", decision, "weighed the evidence", decided_by="Luis",
        role="release_manager", runs_dir=runs_dir,
    )

    assert run_state.load_state("CR-001", runs_dir)["status"] == expected


def test_the_summary_shows_what_context_each_agent_was_given(runs_dir, tmp_path, repo):
    from factory_app import context_manifest

    folder = create_ready_run(runs_dir, tmp_path)
    cover(repo, "ac_cr001_1_active", "ac_cr001_2_waitlisted")
    context_manifest.record_call(
        folder, "coder", "Do it.\n<git_diff>\n+WAITLIST = True\n</git_diff>", {}, [], []
    )

    consolidate(runs_dir, repo)

    summary = (folder / "14-evidence-summary.md").read_text(encoding="utf-8")
    assert "## Context given to the agents" in summary and "git_diff" in summary


def test_a_run_without_a_manifest_has_no_context_section(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)
    cover(repo, "ac_cr001_1_active", "ac_cr001_2_waitlisted")

    consolidate(runs_dir, repo)

    assert "Context given to the agents" not in (
        (folder / "14-evidence-summary.md").read_text(encoding="utf-8")
    )

# --- accuracy of the consolidated evidence -------------------------------------------------------
# Two defects showed up in the audit of the real runs: the traceability listed the factory's own
# tests as coverage of the product's acceptance criteria (they only quote the ids in fixtures),
# and factory-run.json said review and security were NOT_RUN after both had run. The summary is
# now computed from the evidence the run produced, in the shape the project asks for.

PYTEST_OK = "$ python -m pytest -q\nexit code: 0\n.....\n497 passed, 3 warnings in 51.72s\n"
RUFF_OK = "$ python -m ruff check campusflow tests\nexit code: 0\nAll checks passed!\n"
RUFF_BAD = "$ python -m ruff check campusflow tests\nexit code: 1\nFound 5 errors.\n"


# --- the factory's own tests are not coverage of the product -----------------------------------


def test_tests_of_the_factory_never_count_as_coverage(repo):
    (repo / "tests" / "factory").mkdir()
    (repo / "tests" / "eval").mkdir()
    quoting = "def test_the_fixture_quotes_it():\n    assert 'AC-CR001.1'\n"
    (repo / "tests" / "factory" / "test_quotes.py").write_text(quoting, encoding="utf-8")
    (repo / "tests" / "eval" / "test_quotes.py").write_text(quoting, encoding="utf-8")
    (repo / "tests" / "product").mkdir()
    (repo / "tests" / "product" / "test_real.py").write_text(
        "def test_ac_cr001_1_below_capacity_is_active():\n    assert 1\n", encoding="utf-8"
    )

    found = traceability.find_tests_for(repo, ["AC-CR001.1"])

    assert found["AC-CR001.1"] == [
        "tests/product/test_real.py::test_ac_cr001_1_below_capacity_is_active"
    ]


# --- the run summary says what really happened ---------------------------------------------


def run_json(folder):
    return json.loads((folder / "factory-run.json").read_text(encoding="utf-8"))


@pytest.fixture
def consolidated(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)
    cover(repo, "ac_cr001_1_active", "ac_cr001_2_waitlisted")
    (folder / "07-verification.txt").write_text(
        "VERIFICATION: PASS\n\n" + PYTEST_OK + "\n" + RUFF_OK, encoding="utf-8"
    )
    consolidate(runs_dir, repo)
    return folder


def test_review_and_security_are_not_reported_as_not_run_when_they_ran(consolidated):
    run = run_json(consolidated)

    assert run["review"]["status"] != "NOT_RUN"
    assert run["security"]["status"] != "NOT_RUN"


def test_the_findings_are_counted_per_reviewer_with_their_open_state(consolidated):
    run = run_json(consolidated)

    # RF-01 was fixed and confirmed; SEC-01 was deferred by a human without a fix.
    assert run["review"] == {"status": "PASS", "must_fix": 1, "should_fix": 0, "open_must_fix": 0}
    assert run["security"]["must_fix"] == 1 and run["security"]["open_must_fix"] == 1
    assert run["security"]["status"] == "FINDINGS_OPEN"


def test_verification_reports_tests_and_lint_read_from_the_evidence(consolidated):
    verification = run_json(consolidated)["verification"]

    assert verification == {
        "status": "PASS", "tests_passed": 497, "tests_failed": 0, "lint": "PASS",
    }


def test_a_failing_lint_is_reported(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)
    (folder / "07-verification.txt").write_text(
        "VERIFICATION: FAIL\n\n" + PYTEST_OK + "\n" + RUFF_BAD, encoding="utf-8"
    )

    consolidate(runs_dir, repo)

    assert run_json(folder)["verification"]["lint"] == "FAIL"


def test_the_numbers_come_from_the_last_verification_not_the_first(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)
    (folder / "07-verification.txt").write_text(
        "VERIFICATION: PASS\n\n1 failed, 460 passed in 50s\n", encoding="utf-8"
    )
    (folder / "12-re-verification.txt").write_text(
        "VERIFICATION: PASS\n\n" + PYTEST_OK + "\n" + RUFF_OK, encoding="utf-8"
    )

    consolidate(runs_dir, repo)

    verification = run_json(folder)["verification"]
    assert verification["tests_passed"] == 497 and verification["tests_failed"] == 0


def test_a_missing_number_is_null_not_invented(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)  # its 07-verification.txt has no counts

    consolidate(runs_dir, repo)

    verification = run_json(folder)["verification"]
    assert verification["tests_passed"] is None and verification["tests_failed"] is None
    assert verification["lint"] == "NOT_RUN"


def test_a_report_that_does_not_exist_is_not_run(tmp_path):
    folder = tmp_path / "CR-001"
    folder.mkdir()

    assert evidence_runner.review_summary(folder, "security") == {"status": "NOT_RUN"}
    assert evidence_runner.review_summary(folder, "review") == {"status": "NOT_RUN"}


def test_the_state_file_itself_is_not_rewritten_in_another_shape(runs_dir, tmp_path, repo):
    create_ready_run(runs_dir, tmp_path)
    consolidate(runs_dir, repo)

    state = run_state.load_state("CR-001", runs_dir)

    assert state["verification"] == "PASS"  # a string in factory-state.json, a dict in the summary


# --- refreshing the summary of a finished run ----------------------------------------------------


def test_refreshing_drops_factory_tests_and_fixes_the_review_fields(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)
    cover(repo, "ac_cr001_1_active", "ac_cr001_2_waitlisted")
    consolidate(runs_dir, repo)
    # Make the stored run look like the ones written before the fixes.
    path = folder / "factory-run.json"
    old = json.loads(path.read_text(encoding="utf-8"))
    old["review"] = old["security"] = "NOT_RUN"
    old["traceability"]["acceptance_criteria"][0]["tests"].append(
        "tests/factory/test_evidence_runner.py::test_the_fixture_quotes_it"
    )
    path.write_text(json.dumps(old), encoding="utf-8")

    evidence_runner.refresh_summary("CR-001", runs_dir)

    run = json.loads(path.read_text(encoding="utf-8"))
    tests = run["traceability"]["acceptance_criteria"][0]["tests"]
    assert tests == ["tests/test_waitlist.py::test_ac_cr001_1_active"]
    assert run["review"]["status"] == "PASS" and run["security"]["status"] == "FINDINGS_OPEN"
    assert "test_the_fixture_quotes_it" not in (folder / "traceability.md").read_text(
        encoding="utf-8"
    )


def test_refreshing_archives_the_old_files_and_leaves_decisions_alone(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)
    cover(repo, "ac_cr001_1_active", "ac_cr001_2_waitlisted")
    consolidate(runs_dir, repo)
    findings_before = (folder / "findings.json").read_text(encoding="utf-8")
    decisions_before = (folder / "10-human-review-decisions.json").read_text(encoding="utf-8")

    evidence_runner.refresh_summary("CR-001", runs_dir)

    assert (folder / "factory-run.attempt-1.json").is_file()
    assert (folder / "traceability.attempt-1.md").is_file()
    assert (folder / "findings.json").read_text(encoding="utf-8") == findings_before
    assert (folder / "10-human-review-decisions.json").read_text(encoding="utf-8") == (
        decisions_before
    )


def test_a_criterion_left_without_tests_by_the_refresh_is_reported(runs_dir, tmp_path, repo):
    folder = create_ready_run(runs_dir, tmp_path)
    cover(repo, "ac_cr001_1_active", "ac_cr001_2_waitlisted")
    consolidate(runs_dir, repo)
    path = folder / "factory-run.json"
    old = json.loads(path.read_text(encoding="utf-8"))
    old["traceability"]["acceptance_criteria"][1]["tests"] = [
        "tests/factory/test_x.py::test_it_quotes_the_id"
    ]
    path.write_text(json.dumps(old), encoding="utf-8")

    advice = evidence_runner.refresh_summary("CR-001", runs_dir)

    run = json.loads(path.read_text(encoding="utf-8"))
    assert run["traceability"]["uncovered_acceptance_criteria"] == ["AC-CR001.2"]
    assert advice["recommendation"] == "NOT READY"
