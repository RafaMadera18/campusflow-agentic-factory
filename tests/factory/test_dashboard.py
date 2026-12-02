"""Tests for the static dashboard of the runs. It reads files only: no model, no server."""

import json

import pytest

from factory_app import dashboard, findings, run_state


@pytest.fixture
def runs_dir(tmp_path):
    return tmp_path / "runs"


def make_run(runs_dir, tmp_path, change_id="CR-001"):
    source = tmp_path / f"{change_id}.md"
    source.write_text(f"# {change_id}", encoding="utf-8")
    run_state.create_run(change_id, source, runs_dir)
    return run_state.run_folder(change_id, runs_dir)


def test_a_run_that_has_only_started_still_appears(runs_dir, tmp_path):
    make_run(runs_dir, tmp_path)

    runs = dashboard.load_runs(runs_dir)

    assert [r["id"] for r in runs] == ["CR-001"] and runs[0]["status"] == "INTAKE_PENDING"
    assert runs[0]["decisions"] == [] and runs[0]["links"] == []
    assert "No human decision recorded yet" in dashboard.render(runs)


def test_a_folder_without_a_state_file_is_ignored(runs_dir, tmp_path):
    make_run(runs_dir, tmp_path)
    (runs_dir / "notes").mkdir()
    (runs_dir / "dashboard.html").write_text("old", encoding="utf-8")

    assert [r["id"] for r in dashboard.load_runs(runs_dir)] == ["CR-001"]


def test_runs_are_listed_in_order(runs_dir, tmp_path):
    for change_id in ("CR-005", "CR-002", "CR-003"):
        make_run(runs_dir, tmp_path, change_id)

    assert [r["id"] for r in dashboard.load_runs(runs_dir)] == ["CR-002", "CR-003", "CR-005"]


def test_who_decided_what_comes_from_the_decision_files(runs_dir, tmp_path):
    folder = make_run(runs_dir, tmp_path)
    state = run_state.load_state("CR-001", runs_dir)
    run_state.transition(state, run_state.AWAITING_PLAN_APPROVAL, "test setup")
    run_state.save_state("CR-001", state, runs_dir)
    run_state.record_decision(
        "CR-001", "plan", "APPROVED", "ok", decided_by="Ana", role="tech_lead", runs_dir=runs_dir
    )
    (folder / "03-implementation-plan.md").write_text("# Plan", encoding="utf-8")

    run = dashboard.load_runs(runs_dir)[0]
    page = dashboard.render([run])

    assert run["decisions"] == [
        {"gate": "plan", "decision": "APPROVED", "decided_by": "Ana", "role": "tech_lead"}
    ]
    assert "<td>Ana</td>" in page and "<td>tech_lead</td>" in page
    assert ("plan", "03-implementation-plan.md") in run["links"]
    assert 'href="CR-001/03-implementation-plan.md"' in page
    assert "14-evidence-summary" not in page  # only files that exist are linked


def test_findings_and_their_decisions_are_counted(runs_dir, tmp_path):
    folder = make_run(runs_dir, tmp_path)
    index = []
    must_fix = {"severity": "MUST_FIX", "title": "t", "evidence": "e", "source": "reviewer"}
    findings.add_findings(
        index, [{"id": "RF-01", **must_fix}, {"id": "RF-02", **must_fix}], review_round=1
    )
    findings.set_decision(index, "RF-02", "REJECTED", "not real", decided_by="Ana", role="reviewer")
    findings.save_findings(folder, index)

    run = dashboard.load_runs(runs_dir)[0]

    assert run["findings"] == 2 and run["open_must_fix"] == 1


def test_a_consolidated_run_shows_its_real_summary(runs_dir, tmp_path):
    folder = make_run(runs_dir, tmp_path)
    summary = {
        "verification": {
            "status": "PASS", "tests_passed": 497, "tests_failed": 0, "lint": "PASS",
        },
        "review": {"status": "PASS"},
        "security": {"status": "FINDINGS_OPEN"},
        "timing": {"elapsed_seconds": 1800},
    }
    (folder / "factory-run.json").write_text(json.dumps(summary), encoding="utf-8")

    page = dashboard.render(dashboard.load_runs(runs_dir))

    assert "497 tests, lint PASS" in page and "FINDINGS_OPEN" in page and "30 min" in page


def test_text_written_by_people_or_models_cannot_inject_html(runs_dir, tmp_path):
    folder = make_run(runs_dir, tmp_path)
    decision = {"decision": "APPROVED", "role": "tech_lead", "decided_by": "<script>x()</script>"}
    (folder / "04-human-plan-approval.json").write_text(json.dumps(decision), encoding="utf-8")

    page = dashboard.render(dashboard.load_runs(runs_dir))

    assert "<script>x()</script>" not in page
    assert "&lt;script&gt;x()&lt;/script&gt;" in page


def test_the_page_works_without_runs():
    assert "No runs yet" in dashboard.render([])
