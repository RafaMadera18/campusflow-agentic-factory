"""Tests for findings produced by deterministic checks (scanners, scope), not by a model."""

import json
import subprocess

import pytest

from factory_app import deterministic_findings as det
from factory_app import findings, review_runner, run_state, tasks

SECRET_FAIL = (
    "SECRET SCAN: FAIL\nPotential secrets (values are never printed):\n"
    "campusflow/config.py:7: Google API key\n"
    ".env: environment file is tracked by git\n"
)
SEMGREP = (
    "SCANNER: FAIL\nTool: semgrep\nExit code: 1\n\n"
    + json.dumps(
        {
            "results": [
                {"check_id": "python.sql-injection", "path": "campusflow/repository.py",
                 "start": {"line": 40},
                 "extra": {"severity": "ERROR", "message": "SQL built by +"}},
                {"check_id": "python.weak-hash", "path": "campusflow/api.py",
                 "start": {"line": 9}, "extra": {"severity": "WARNING", "message": "md5"}},
                {"check_id": "style.note", "path": "campusflow/api.py",
                 "start": {"line": 1}, "extra": {"severity": "INFO", "message": "fyi"}},
            ]
        }
    )
    + "\nsome stderr noise\n"
)
PIP_AUDIT = "SCANNER: FAIL\nTool: pip-audit\nExit code: 1\n\n" + json.dumps(
    {"dependencies": [
        {"name": "flask", "version": "1.0", "vulns": [
            {"id": "PYSEC-1", "fix_versions": ["2.0"], "description": "bad"}]},
        {"name": "ok", "version": "1", "vulns": []},
    ]}
)


def _git(root, *args):
    return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, check=False)


@pytest.fixture
def folder(tmp_path):
    runs_dir = tmp_path / "runs"
    source = tmp_path / "CR-001.md"
    source.write_text("# CR-001\n- AC-CR001.1: below capacity is active.", encoding="utf-8")
    run_state.create_run("CR-001", source, runs_dir)
    return run_state.run_folder("CR-001", runs_dir)


def write_scanners(folder, semgrep="SCANNER: SKIPPED\nTool: semgrep\n",
                   pip_audit="SCANNER: SKIPPED\nTool: pip-audit\n",
                   secret="SECRET SCAN: PASS\nChecked 3 files.\n"):
    (folder / "07a-semgrep.txt").write_text(semgrep, encoding="utf-8")
    (folder / "07b-pip-audit.txt").write_text(pip_audit, encoding="utf-8")
    (folder / "07c-secret-scan.txt").write_text(secret, encoding="utf-8")


# --- turning scanner evidence into findings ----------------------------------------------------


def test_clean_or_skipped_scanners_produce_no_findings(folder):
    write_scanners(folder)

    assert det.scanner_candidates(folder) == []


def test_a_secret_scan_failure_becomes_a_must_fix_per_location(folder):
    write_scanners(folder, secret=SECRET_FAIL)

    candidates = det.scanner_candidates(folder)

    assert [c["severity"] for c in candidates] == ["MUST_FIX", "MUST_FIX"]
    assert "campusflow/config.py:7" in candidates[0]["title"]
    assert "Google API key" in candidates[0]["title"]
    assert ".env" in candidates[1]["title"] and "tracked" in candidates[1]["title"]
    assert all(c["source"] == "scanner" for c in candidates)


def test_semgrep_errors_and_warnings_become_findings_and_info_is_ignored(folder):
    write_scanners(folder, semgrep=SEMGREP)

    candidates = det.scanner_candidates(folder)

    assert [(c["severity"], "campusflow/" in c["title"]) for c in candidates] == [
        ("MUST_FIX", True),
        ("SHOULD_FIX", True),
    ]
    assert "sql-injection" in candidates[0]["title"]
    assert "SQL built by +" in candidates[0]["evidence"]


def test_pip_audit_vulnerabilities_become_findings(folder):
    write_scanners(folder, pip_audit=PIP_AUDIT)

    candidates = det.scanner_candidates(folder)

    assert len(candidates) == 1
    assert "flask 1.0" in candidates[0]["title"] and "PYSEC-1" in candidates[0]["title"]
    assert "2.0" in candidates[0]["evidence"]  # the fix version is part of the evidence


def test_an_unreadable_scanner_output_gives_no_findings_instead_of_crashing(folder):
    write_scanners(folder, semgrep="SCANNER: FAIL\nTool: semgrep\n\nnot json at all")

    assert det.scanner_candidates(folder) == []


# --- scope: changes the plan never announced ---------------------------------------------------


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "campusflow").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "campusflow" / "service.py").write_text("X = 1\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "factory@example.com")
    _git(root, "config", "user.name", "Factory")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "base")
    return root


def declare(folder, files):
    line = f"TASK | TASK-01 | AC-CR001.1 | {files} | the task"
    tasks.save_tasks(folder, tasks.parse_tasks(line))


def test_a_product_file_the_plan_never_declared_is_flagged(folder, repo):
    declare(folder, "campusflow/service.py")
    (repo / "campusflow" / "service.py").write_text("X = 2\n", encoding="utf-8")
    (repo / "campusflow" / "api.py").write_text("Y = 1\n", encoding="utf-8")  # a surprise

    candidates = det.scope_candidates(folder, repo)

    assert len(candidates) == 1
    assert candidates[0]["source"] == "scope" and candidates[0]["severity"] == "SHOULD_FIX"
    assert "campusflow/api.py" in candidates[0]["title"]


def test_declared_files_new_tests_and_directories_are_in_scope(folder, repo):
    declare(folder, "campusflow/")
    (repo / "campusflow" / "waitlist.py").write_text("W = 1\n", encoding="utf-8")
    (repo / "tests" / "test_surprise.py").write_text("def test_x():\n    assert 1\n")

    assert det.scope_candidates(folder, repo) == []  # tests are never flagged: they are cheap


def test_without_declared_tasks_the_scope_cannot_be_judged(folder, repo):
    (repo / "campusflow" / "api.py").write_text("Y = 1\n", encoding="utf-8")

    assert det.scope_candidates(folder, repo) == []  # the missing tasks are a caveat elsewhere


# --- keeping the findings index in sync --------------------------------------------------------


def cand(fingerprint, source="scanner", severity="MUST_FIX"):
    return {
        "fingerprint": fingerprint,
        "source": source,
        "severity": severity,
        "title": f"title {fingerprint}",
        "evidence": "evidence",
    }


def test_new_candidates_become_open_findings_with_their_own_ids():
    index = []

    det.sync_findings(index, [cand("a"), cand("b"), cand("c", "scope", "SHOULD_FIX")], 1)

    assert [f["id"] for f in index] == ["SCAN-01", "SCAN-02", "SCOPE-01"]
    assert all(f["decision"] is None and f["resolution"] is None for f in index)
    assert [f["round_opened"] for f in index] == [1, 1, 1]


def test_syncing_the_same_candidates_again_adds_nothing():
    index = []
    det.sync_findings(index, [cand("a")], 1)

    det.sync_findings(index, [cand("a")], 2)

    assert [f["id"] for f in index] == ["SCAN-01"]


def test_a_finding_that_disappears_is_resolved_without_asking_a_model():
    index = []
    det.sync_findings(index, [cand("a"), cand("b")], 1)

    det.sync_findings(index, [cand("b")], 2)

    resolved = {f["id"]: f["resolution"] for f in index}
    assert resolved == {"SCAN-01": "RESOLVED", "SCAN-02": None}
    assert index[0]["history"][0]["round"] == 2


def test_an_authorized_finding_that_is_still_there_is_reopened_for_a_human():
    index = []
    det.sync_findings(index, [cand("a")], 1)
    findings.set_decision(index, "SCAN-01", "ACCEPTED", "fix it", decided_by="Ana", role="reviewer")

    det.sync_findings(index, [cand("a")], 2)

    assert index[0]["decision"] is None and index[0]["resolution"] is None
    assert index[0]["history"][0]["event"] == "NOT_RESOLVED"
    assert index[0]["history"][0]["previous_decision"]["decision"] == "ACCEPTED"


def test_a_rejected_finding_that_is_still_there_stays_rejected():
    index = []
    det.sync_findings(index, [cand("a")], 1)
    findings.set_decision(index, "SCAN-01", "REJECTED", "noise", decided_by="Ana", role="reviewer")

    det.sync_findings(index, [cand("a")], 2)

    assert index[0]["decision"]["decision"] == "REJECTED" and len(index) == 1


def test_a_problem_that_comes_back_after_being_resolved_is_a_new_finding():
    index = []
    det.sync_findings(index, [cand("a")], 1)
    det.sync_findings(index, [], 2)

    det.sync_findings(index, [cand("a")], 3)

    states = [(f["id"], f["resolution"]) for f in index]
    assert states == [("SCAN-01", "RESOLVED"), ("SCAN-02", None)]


def test_syncing_one_source_leaves_the_findings_of_the_others_alone():
    index = []
    det.sync_findings(index, [cand("a"), cand("s", "scope", "SHOULD_FIX")], 1)

    det.sync_findings(index, [], 2, sources=("scanner",))

    assert {f["id"]: f["resolution"] for f in index} == {"SCAN-01": "RESOLVED", "SCOPE-01": None}


# --- inside the review: a failing scanner blocks the review until a human decides --------------


class FakeAgent:
    def __init__(self, answer):
        self.answer = answer

    def __call__(self, prompt, state):
        return self.answer


def make_scanners(secret):
    def runner(_repo_root):
        return {
            "07a-semgrep.txt": "SCANNER: SKIPPED\nTool: semgrep\n",
            "07b-pip-audit.txt": "SCANNER: SKIPPED\nTool: pip-audit\n",
            "07c-secret-scan.txt": secret,
        }

    return runner


def run_round(runs_dir, secret, repo_root):
    return review_runner.run_review(
        "CR-001",
        FakeAgent("FINDINGS: NONE"),
        FakeAgent("FINDINGS: NONE"),
        runs_dir,
        scanner_runner=make_scanners(secret),
        diff_fn=lambda: "diff",
        repo_root=repo_root,
    )


@pytest.fixture
def verified_run(tmp_path):
    runs_dir = tmp_path / "runs"
    source = tmp_path / "CR-001.md"
    source.write_text("# CR-001\n- AC-CR001.1: below capacity is active.", encoding="utf-8")
    run_state.create_run("CR-001", source, runs_dir)
    folder = run_state.run_folder("CR-001", runs_dir)
    (folder / "03-implementation-plan.md").write_text("# Plan", encoding="utf-8")
    (folder / "07-verification.txt").write_text("VERIFICATION: PASS\n", encoding="utf-8")
    state = run_state.load_state("CR-001", runs_dir)
    state["verification"] = "PASS"
    run_state.transition(state, run_state.VERIFICATION_PASSED, "test setup")
    run_state.save_state("CR-001", state, runs_dir)
    return runs_dir, folder


def test_a_failing_secret_scan_opens_a_finding_that_blocks_closing_the_review(
    verified_run, repo
):
    runs_dir, _folder = verified_run

    result = run_round(runs_dir, SECRET_FAIL, repo)

    assert result.open_findings == 2  # both agents said "nothing"; the scanner did not
    with pytest.raises(run_state.GateError, match="SCAN-01"):
        run_state.record_decision(
            "CR-001", "review", "APPROVED", "looks fine", decided_by="Ana", role="reviewer",
            runs_dir=runs_dir,
        )


def test_fixing_the_scanner_problem_closes_the_finding_at_the_re_review(verified_run, repo):
    runs_dir, folder = verified_run
    run_round(runs_dir, SECRET_FAIL, repo)
    for finding_id in ("SCAN-01", "SCAN-02"):
        run_state.record_finding_decision(
            "CR-001", finding_id, "ACCEPTED", "remove it", decided_by="Ana", role="reviewer",
            runs_dir=runs_dir,
        )
    assert run_state.load_state("CR-001", runs_dir)["status"] == run_state.FIX_REQUIRED
    (folder / "12-re-verification.txt").write_text("VERIFICATION: PASS\n", encoding="utf-8")
    state = run_state.load_state("CR-001", runs_dir)
    run_state.transition(state, run_state.FIX_VERIFICATION_PASSED, "fix verified")
    run_state.save_state("CR-001", state, runs_dir)

    result = run_round(runs_dir, "SECRET SCAN: PASS\nChecked 3 files.\n", repo)

    assert result.open_findings == 0
    index = findings.load_findings(folder)
    states = {f["id"]: f["resolution"] for f in index}
    assert states == {"SCAN-01": "RESOLVED", "SCAN-02": "RESOLVED"}
    run_state.record_decision(
        "CR-001", "review", "APPROVED", "scanner is clean now", decided_by="Ana", role="reviewer",
        runs_dir=runs_dir,
    )
    assert run_state.load_state("CR-001", runs_dir)["status"] == run_state.READY_TO_CONSOLIDATE


def test_a_change_outside_the_plan_opens_a_scope_finding_in_the_review(verified_run, repo):
    runs_dir, folder = verified_run
    declare(folder, "campusflow/service.py")
    (repo / "campusflow" / "api.py").write_text("Y = 1\n", encoding="utf-8")

    result = run_round(runs_dir, "SECRET SCAN: PASS\nChecked 3 files.\n", repo)

    assert result.open_findings == 1
    assert [f["id"] for f in findings.load_findings(folder)] == ["SCOPE-01"]
