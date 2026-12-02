"""Tests for findings a human reviewer raises: a defect the agents missed.

The independent reviewers can report FINDINGS: NONE on code that breaks a condition the Tech Lead
set. The person doing the review must be able to say so inside the factory, with a name and a
role, so the finding goes through the same decision, fix, re-verification and re-review path as
any other. No model is called here."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from factory_app import findings, review_runner, run_state

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = "service.py:78 cancel(): inner commit() calls make the 'with connection' block a no-op"


@pytest.fixture
def runs_dir(tmp_path):
    return tmp_path / "runs"


@pytest.fixture
def folder(runs_dir, tmp_path):
    source = tmp_path / "CR-001.md"
    source.write_text("# CR-001", encoding="utf-8")
    run_state.create_run("CR-001", source, runs_dir)
    return run_state.run_folder("CR-001", runs_dir)


def set_status(runs_dir, status, **extra):
    state = run_state.load_state("CR-001", runs_dir)
    state.update(extra)
    run_state.transition(state, status, "test setup")
    run_state.save_state("CR-001", state, runs_dir)


@pytest.fixture
def in_review(folder, runs_dir):
    """The agents reported nothing and the run waits for the reviewer's decisions."""
    findings.save_findings(folder, [])
    set_status(runs_dir, run_state.AWAITING_REVIEW_DECISIONS, review_round=1)
    return folder


def raise_finding(runs_dir, **overrides):
    arguments = {
        "severity": "MUST_FIX",
        "title": "Cancel and promote is not atomic",
        "evidence": EVIDENCE,
        "decided_by": "Rafa",
        "role": "reviewer",
        "runs_dir": runs_dir,
    }
    arguments.update(overrides)
    return run_state.record_human_finding("CR-001", **arguments)


# --- raising a finding --------------------------------------------------------------------


def test_a_human_finding_gets_its_own_id_and_waits_for_a_decision(in_review, runs_dir):
    finding_id = raise_finding(runs_dir)

    assert finding_id == "HF-01"
    record = findings.load_findings(in_review)[0]
    assert record["source"] == "human" and record["severity"] == "MUST_FIX"
    assert record["title"] == "Cancel and promote is not atomic"
    assert record["evidence"] == EVIDENCE
    assert record["decision"] is None and record["round_opened"] == 1
    assert [f["id"] for f in findings.undecided(findings.load_findings(in_review))] == ["HF-01"]


def test_ids_continue_and_never_clash_with_the_agents(in_review, runs_dir):
    index = findings.load_findings(in_review)
    findings.add_findings(
        index,
        [{"id": "RF-01", "source": "reviewer", "severity": "SHOULD_FIX", "title": "t",
          "evidence": "e"}],
        review_round=1,
    )
    findings.save_findings(in_review, index)

    assert raise_finding(runs_dir) == "HF-01"
    assert raise_finding(runs_dir, title="Second one") == "HF-02"


def test_who_raised_it_is_recorded_in_the_human_decision_log(in_review, runs_dir):
    raise_finding(runs_dir)

    log = json.loads((in_review / "10-human-review-decisions.json").read_text(encoding="utf-8"))
    entry = log["decisions"][0]
    assert entry["finding_id"] == "HF-01" and entry["kind"] == "raised"
    assert entry["decided_by"] == "Rafa" and entry["role"] == "reviewer"
    assert entry["recorded_at"]


def test_the_run_stays_in_review_and_the_history_notes_it(in_review, runs_dir):
    raise_finding(runs_dir)

    state = run_state.load_state("CR-001", runs_dir)
    assert state["status"] == run_state.AWAITING_REVIEW_DECISIONS
    assert "HF-01" in state["history"][-1]["note"] and "Rafa" in state["history"][-1]["note"]


def test_the_review_cannot_be_approved_while_the_finding_is_undecided(in_review, runs_dir):
    raise_finding(runs_dir)

    with pytest.raises(run_state.GateError, match="HF-01"):
        run_state.record_decision(
            "CR-001", "review", "APPROVED", "ok", decided_by="Rafa", role="reviewer",
            runs_dir=runs_dir,
        )


# --- what it refuses --------------------------------------------------------------------


@pytest.mark.parametrize(
    "status",
    [
        run_state.VERIFICATION_PASSED,
        run_state.FIX_REQUIRED,
        run_state.AWAITING_RELEASE_DECISION,
        run_state.READY_FOR_HUMAN_MERGE,
    ],
)
def test_a_finding_can_only_be_raised_while_the_review_is_open(in_review, runs_dir, status):
    set_status(runs_dir, status)

    with pytest.raises(run_state.GateError, match="AWAITING_REVIEW_DECISIONS"):
        raise_finding(runs_dir)

    assert findings.load_findings(in_review) == []


def test_only_the_reviewer_role_can_raise_one(in_review, runs_dir):
    with pytest.raises(run_state.GateError, match="role"):
        raise_finding(runs_dir, role="coder")


@pytest.mark.parametrize(
    "overrides",
    [{"title": " "}, {"evidence": ""}, {"decided_by": " "}, {"severity": "HUGE"}],
)
def test_title_evidence_person_and_a_known_severity_are_mandatory(in_review, runs_dir, overrides):
    with pytest.raises(run_state.GateError):
        raise_finding(runs_dir, **overrides)

    assert findings.load_findings(in_review) == []


def test_a_pipe_in_the_text_cannot_break_the_agents_line_format(in_review, runs_dir):
    raise_finding(runs_dir, title="a | b", evidence="c | d")

    record = findings.load_findings(in_review)[0]
    assert "|" not in record["title"] and "|" not in record["evidence"]


# --- it goes through the normal path -----------------------------------------------------


def test_the_reviewer_decides_it_and_a_fix_is_authorized(in_review, runs_dir):
    raise_finding(runs_dir)

    status = run_state.record_finding_decision(
        "CR-001", "HF-01", "ACCEPTED", "Real bug", decided_by="Rafa", role="reviewer",
        runs_dir=runs_dir,
    )

    assert status == run_state.FIX_REQUIRED
    assert [f["id"] for f in findings.authorized(findings.load_findings(in_review))] == ["HF-01"]


def test_a_human_finding_is_rechecked_by_the_reviewer_agent(in_review, runs_dir):
    raise_finding(runs_dir)
    run_state.record_finding_decision(
        "CR-001", "HF-01", "ACCEPTED", "Real bug", decided_by="Rafa", role="reviewer",
        runs_dir=runs_dir,
    )
    index = findings.load_findings(in_review)
    to_recheck = findings.authorized(index)

    context = review_runner._ReviewContext("CR", "plan", "diff", "ok", index, to_recheck)

    assert "<findings_to_recheck>" in context.prompt("reviewer")
    assert "HF-01 [MUST_FIX]" in context.prompt("reviewer")
    assert "<findings_to_recheck>" not in context.prompt("security")


def test_the_re_review_closes_a_human_finding_when_the_reviewer_confirms_the_fix(
    in_review, runs_dir
):
    raise_finding(runs_dir)
    run_state.record_finding_decision(
        "CR-001", "HF-01", "ACCEPTED", "Real bug", decided_by="Rafa", role="reviewer",
        runs_dir=runs_dir,
    )
    index = findings.load_findings(in_review)
    reviewer_report = "RECHECK | HF-01 | RESOLVED | one transaction now\nFINDINGS: NONE"

    review_runner._update_findings(
        in_review, index, findings.authorized(index), reviewer_report, "FINDINGS: NONE", 2
    )

    assert findings.load_findings(in_review)[0]["resolution"] == "RESOLVED"


def test_a_re_review_that_forgets_the_human_finding_is_refused(in_review, runs_dir):
    raise_finding(runs_dir)
    run_state.record_finding_decision(
        "CR-001", "HF-01", "ACCEPTED", "Real bug", decided_by="Rafa", role="reviewer",
        runs_dir=runs_dir,
    )
    index = findings.load_findings(in_review)

    with pytest.raises(run_state.RunStateError, match="HF-01"):
        review_runner._update_findings(
            in_review, index, findings.authorized(index),
            "FINDINGS: NONE", "FINDINGS: NONE", 2,
        )


def test_the_agents_may_not_use_the_human_prefix(in_review):
    with pytest.raises(findings.FindingsFormatError):
        findings.parse_report("FINDING | HF-01 | MUST_FIX | t | e", "reviewer")


# --- the command line ---------------------------------------------------------------------


def load_script():
    path = ROOT / "scripts" / "raise_finding.py"
    spec = importlib.util.spec_from_file_location("raise_finding_script", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_script_passes_everything_to_the_recorder(monkeypatch, capsys):
    script = load_script()
    calls = []

    def fake_record(change_id, **kwargs):
        calls.append((change_id, kwargs))
        return "HF-01"

    monkeypatch.setattr(script.run_state, "record_human_finding", fake_record)
    monkeypatch.setattr(
        sys, "argv",
        ["raise_finding.py", "CR-001", "MUST_FIX", "Not atomic", EVIDENCE,
         "--by", "Rafa", "--role", "Reviewer"],
    )

    script.main()

    change_id, kwargs = calls[0]
    assert change_id == "CR-001" and kwargs["severity"] == "MUST_FIX"
    assert kwargs["title"] == "Not atomic" and kwargs["evidence"] == EVIDENCE
    assert kwargs["decided_by"] == "Rafa" and kwargs["role"] == "reviewer"
    assert "HF-01" in capsys.readouterr().out


def test_the_script_reports_a_refusal_instead_of_a_traceback(monkeypatch):
    script = load_script()

    def refuse(*args, **kwargs):
        raise run_state.GateError("review is closed")

    monkeypatch.setattr(script.run_state, "record_human_finding", refuse)
    monkeypatch.setattr(
        sys, "argv",
        ["raise_finding.py", "CR-001", "MUST_FIX", "t", "e", "--by", "Rafa", "--role", "reviewer"],
    )

    with pytest.raises(SystemExit, match="NOT recorded: review is closed"):
        script.main()
