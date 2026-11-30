"""Tests for real traceability: acceptance criteria -> tests -> code -> findings -> decisions."""

import subprocess
import textwrap

import pytest

from factory_app import findings, run_state, tasks, traceability

CR_TEXT = """# CR-001 - Event Waitlist

## Acceptance Criteria
- AC-CR001.1: below capacity remains active.
- AC-CR001.2: full event -> WAITLISTED.
* AC-CR001.3: waitlist is FIFO.
- AC-CR001.2: duplicated line is ignored.

## Constraints
Business rules remain in Service (see AC-03.3 in the requirements).
"""

TESTS = textwrap.dedent(
    '''
    def test_ac_cr001_1_registration_below_capacity_is_active():
        assert True


    def test_full_event_goes_to_the_waitlist():
        """AC-CR001.2: a full event waitlists the next user."""
        assert True


    def test_fifo_order():
        # covers AC-CR001.3
        assert True


    def test_unrelated():
        assert True


    class TestPromotion:
        def test_promotes_first(self):
            """Part of AC-CR001.10."""
            assert True
    '''
)


def _git(root, *args):
    return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, check=False)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "campusflow").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "campusflow" / "service.py").write_text("X = 1\n", encoding="utf-8")
    (root / "tests" / "test_base.py").write_text("def test_base():\n    assert 1\n")
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "factory@example.com")
    _git(root, "config", "user.name", "Factory")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "base")
    return root


# --- acceptance criteria -------------------------------------------------------------------


def test_acceptance_criteria_are_read_from_the_change_request_without_duplicates():
    criteria = traceability.extract_acceptance_criteria(CR_TEXT)

    assert [c["id"] for c in criteria] == ["AC-CR001.1", "AC-CR001.2", "AC-CR001.3"]
    assert criteria[1]["text"] == "full event -> WAITLISTED."  # the first definition wins


def test_a_change_request_without_criteria_gives_an_empty_list():
    assert traceability.extract_acceptance_criteria("# CR\nJust prose.") == []


# --- finding the tests that cover them -------------------------------------------------------


def test_tests_are_found_by_name_docstring_or_comment(repo):
    (repo / "tests" / "test_waitlist.py").write_text(TESTS, encoding="utf-8")

    found = traceability.find_tests_for(repo, ["AC-CR001.1", "AC-CR001.2", "AC-CR001.3"])

    first = "tests/test_waitlist.py::test_ac_cr001_1_registration_below_capacity_is_active"
    assert found["AC-CR001.1"] == [first]
    assert found["AC-CR001.2"] == ["tests/test_waitlist.py::test_full_event_goes_to_the_waitlist"]
    assert found["AC-CR001.3"] == ["tests/test_waitlist.py::test_fifo_order"]


def test_ac_cr001_1_does_not_match_ac_cr001_10(repo):
    (repo / "tests" / "test_waitlist.py").write_text(TESTS, encoding="utf-8")

    assert traceability.find_tests_for(repo, ["AC-CR001.10"])["AC-CR001.10"] == [
        "tests/test_waitlist.py::TestPromotion.test_promotes_first"
    ]
    tests_for_one = traceability.find_tests_for(repo, ["AC-CR001.1"])["AC-CR001.1"]
    assert "TestPromotion" not in " ".join(tests_for_one)


def test_a_criterion_without_tests_maps_to_an_empty_list(repo):
    assert traceability.find_tests_for(repo, ["AC-CR001.9"]) == {"AC-CR001.9": []}


# --- code that changed -------------------------------------------------------------------------


def test_changed_files_include_edits_and_new_untracked_files(repo):
    (repo / "campusflow" / "service.py").write_text("X = 2\n", encoding="utf-8")
    (repo / "campusflow" / "waitlist.py").write_text("W = 1\n", encoding="utf-8")
    (repo / "tests" / "test_waitlist.py").write_text(TESTS, encoding="utf-8")

    files = traceability.changed_files(repo)

    assert files == {
        "product": ["campusflow/service.py", "campusflow/waitlist.py"],
        "tests": ["tests/test_waitlist.py"],
    }


def test_changed_files_are_empty_when_nothing_changed(repo):
    assert traceability.changed_files(repo) == {"product": [], "tests": []}


# --- the whole picture ---------------------------------------------------------------------------


@pytest.fixture
def run_folder(tmp_path):
    runs_dir = tmp_path / "runs"
    source = tmp_path / "CR-001.md"
    source.write_text(CR_TEXT, encoding="utf-8")
    run_state.create_run("CR-001", source, runs_dir)
    folder = run_state.run_folder("CR-001", runs_dir)
    (folder / "07a-semgrep.txt").write_text("SCANNER: SKIPPED\nTool: semgrep\n", encoding="utf-8")
    (folder / "07b-pip-audit.txt").write_text("SCANNER: PASS\nTool: pip-audit\n", encoding="utf-8")
    (folder / "07c-secret-scan.txt").write_text("SECRET SCAN: PASS\n", encoding="utf-8")
    index = []
    findings.add_findings(
        index,
        [
            {"id": "RF-01", "source": "reviewer", "severity": "MUST_FIX",
             "title": "AC-CR001.2 is not atomic", "evidence": "service.py:60"},
            {"id": "SEC-01", "source": "security", "severity": "OPTIONAL",
             "title": "Logging", "evidence": "api.py:10"},
        ],
        review_round=1,
    )
    findings.set_decision(index, "RF-01", "ACCEPTED", "real bug", decided_by="Ana", role="reviewer")
    findings.apply_rechecks(index, {"RF-01": ("RESOLVED", "fixed")}, review_round=2)
    findings.set_decision(index, "SEC-01", "REJECTED", "noise", decided_by="Ana", role="reviewer")
    findings.save_findings(folder, index)
    return folder


def test_the_report_links_each_criterion_to_its_tests_and_findings(repo, run_folder):
    (repo / "tests" / "test_waitlist.py").write_text(TESTS, encoding="utf-8")

    data = traceability.build_traceability("CR-001", run_folder, repo)

    by_id = {c["id"]: c for c in data["acceptance_criteria"]}
    assert by_id["AC-CR001.1"]["tests"] and by_id["AC-CR001.2"]["findings"] == ["RF-01"]
    assert data["uncovered_acceptance_criteria"] == []
    assert data["scanners"] == {"semgrep": "SKIPPED", "pip-audit": "PASS", "secret-scan": "PASS"}
    assert {f["id"]: f["decision"] for f in data["findings"]} == {
        "RF-01": "ACCEPTED",
        "SEC-01": "REJECTED",
    }
    assert data["findings"][0]["resolution"] == "RESOLVED"


def test_an_untested_criterion_is_reported_never_hidden(repo, run_folder):
    (repo / "tests" / "test_waitlist.py").write_text(
        "def test_ac_cr001_1_x():\n    assert 1\n", encoding="utf-8"
    )

    data = traceability.build_traceability("CR-001", run_folder, repo)

    assert data["uncovered_acceptance_criteria"] == ["AC-CR001.2", "AC-CR001.3"]
    markdown = traceability.render_traceability(data)
    assert markdown.count("NO TEST FOUND") == 2
    assert "tests/test_waitlist.py::test_ac_cr001_1_x" in markdown
    assert "RF-01" in markdown and "ACCEPTED" in markdown


def test_the_markdown_lists_scanners_and_changed_files(repo, run_folder):
    (repo / "campusflow" / "waitlist.py").write_text("W = 1\n", encoding="utf-8")

    markdown = traceability.render_traceability(
        traceability.build_traceability("CR-001", run_folder, repo)
    )

    assert "campusflow/waitlist.py" in markdown
    assert "semgrep" in markdown and "SKIPPED" in markdown


def test_missing_scanner_evidence_is_reported_as_not_run(repo, run_folder):
    (run_folder / "07b-pip-audit.txt").unlink()

    data = traceability.build_traceability("CR-001", run_folder, repo)

    assert data["scanners"]["pip-audit"] == "NOT_RUN"


# --- the recommendation (a suggestion for the human, never a decision) -----------------------


def data_with(uncovered=(), scanners=None, tasks=("TASK-01",), task_problems=()):
    return {
        "tasks": [{"id": task_id} for task_id in tasks],
        "task_problems": list(task_problems),
        "uncovered_acceptance_criteria": list(uncovered),
        "scanners": scanners or {"semgrep": "PASS", "pip-audit": "PASS", "secret-scan": "PASS"},
    }


def test_a_clean_run_is_recommended_as_ready():
    result = traceability.recommend("PASS", data_with())

    assert result == {"recommendation": "READY", "blockers": [], "caveats": []}


def test_blockers_make_the_recommendation_not_ready():
    for verification, data, expected in (
        ("FAIL", data_with(), "verification"),
        ("PASS", data_with(uncovered=["AC-CR001.4"]), "AC-CR001.4"),
        ("PASS", data_with(scanners={"semgrep": "FAIL"}), "semgrep"),
    ):
        result = traceability.recommend(verification, data)
        assert result["recommendation"] == "NOT READY"
        assert any(expected in blocker for blocker in result["blockers"])


def test_skipped_or_missing_scanners_are_caveats_the_release_manager_must_see():
    scanners = {"semgrep": "SKIPPED", "pip-audit": "NOT_RUN", "secret-scan": "PASS"}

    result = traceability.recommend("PASS", data_with(scanners=scanners))

    assert result["recommendation"] == "READY"
    assert len(result["caveats"]) == 2 and "semgrep" in result["caveats"][0]


def test_a_plan_without_structured_tasks_is_a_caveat_not_a_blocker():
    result = traceability.recommend("PASS", data_with(tasks=()))

    assert result["recommendation"] == "READY"
    assert len(result["caveats"]) == 1 and "TASK lines" in result["caveats"][0]


def test_skipped_task_lines_are_a_caveat():
    result = traceability.recommend("PASS", data_with(task_problems=["line 3: bad"]))

    assert result["caveats"] == ["1 malformed TASK line(s) were skipped"]


# --- tasks: criterion -> task -> code -----------------------------------------------------


def declare_tasks(run_folder, text):
    tasks.save_tasks(run_folder, tasks.parse_tasks(text))


def test_each_criterion_is_linked_to_its_tasks_and_the_code_they_changed(repo, run_folder):
    declare_tasks(
        run_folder,
        "TASK | TASK-01 | AC-CR001.1 | campusflow/service.py | Active below capacity\n"
        "TASK | TASK-02 | AC-CR001.2, AC-CR001.3 | campusflow/waitlist.py | Waitlist",
    )
    (repo / "campusflow" / "service.py").write_text("X = 2\n", encoding="utf-8")
    (repo / "campusflow" / "waitlist.py").write_text("W = 1\n", encoding="utf-8")
    (repo / "campusflow" / "surprise.py").write_text("S = 1\n", encoding="utf-8")

    data = traceability.build_traceability("CR-001", run_folder, repo)

    by_id = {c["id"]: c for c in data["acceptance_criteria"]}
    assert by_id["AC-CR001.1"]["tasks"] == ["TASK-01"]
    assert by_id["AC-CR001.1"]["code"] == ["campusflow/service.py"]
    assert by_id["AC-CR001.3"]["tasks"] == ["TASK-02"]
    assert by_id["AC-CR001.3"]["code"] == ["campusflow/waitlist.py"]
    assert data["unplanned_files"] == ["campusflow/surprise.py"]
    assert data["tasks"][1]["changed_files"] == ["campusflow/waitlist.py"]


def test_the_markdown_shows_tasks_code_and_unplanned_files(repo, run_folder):
    declare_tasks(run_folder, "TASK | TASK-01 | AC-CR001.1 | campusflow/service.py | Active")
    (repo / "campusflow" / "service.py").write_text("X = 2\n", encoding="utf-8")
    (repo / "campusflow" / "surprise.py").write_text("S = 1\n", encoding="utf-8")

    markdown = traceability.render_traceability(
        traceability.build_traceability("CR-001", run_folder, repo)
    )

    assert "| AC | Criterion | Tasks | Code | Tests | Findings |" in markdown
    assert "TASK-01 Active" in markdown and "`campusflow/service.py`" in markdown
    assert "campusflow/surprise.py" in markdown and "SCOPE" in markdown


def test_without_tasks_the_markdown_says_so(repo, run_folder):
    markdown = traceability.render_traceability(
        traceability.build_traceability("CR-001", run_folder, repo)
    )

    assert "declared no structured tasks" in markdown
