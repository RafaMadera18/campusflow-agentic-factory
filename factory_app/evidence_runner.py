"""Consolidate the evidence of a run and open the human release gate.

Nothing here is written by a model. The summary, the traceability and ``factory-run.json``
are built from files the run already produced (reports, findings, decisions, scanner output)
and from the repository, so the Release Manager decides from facts and not from memory.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import context_manifest, findings, run_state, traceability

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_EVIDENCE = (
    "00-change-request.md",
    "03-implementation-plan.md",
    "07-verification.txt",
    "08-review-report.md",
    "09-security-report.md",
    "10-human-review-decisions.json",
)
SUMMARY_FILE = "14-evidence-summary.md"
DECISION_FILES = (
    "02-human-requirement-decision.json",
    "04-human-plan-approval.json",
    "04b-plan-amendments.json",
    "05b-human-fixes.json",
    "10-human-review-decisions.json",
    "15-release-decision.json",
)
REVIEW_GROUPS = {  # which report and which finding sources make up each independent review
    "review": ("08-review-report.md", ("reviewer", "human", "scope")),
    "security": ("09-security-report.md", ("security", "scanner")),
}


@dataclass(frozen=True)
class EvidenceResult:
    change_id: str
    status: str
    recommendation: str  # READY / NOT READY: a suggestion, the Release Manager decides


def run_evidence(
    change_id: str,
    runs_dir: Path = run_state.RUNS_DIR,
    repo_root: Path = ROOT,
) -> EvidenceResult:
    change_id = change_id.upper()
    state = run_state.load_state(change_id, runs_dir)
    if state["status"] != run_state.READY_TO_CONSOLIDATE:
        raise run_state.RunStateError(
            f"{change_id} is {state['status']}. Evidence consolidation requires "
            f"{run_state.READY_TO_CONSOLIDATE} (the human review must be closed first)."
        )
    folder = run_state.run_folder(change_id, runs_dir)
    missing = [name for name in REQUIRED_EVIDENCE if not (folder / name).is_file()]
    if missing:
        raise run_state.RunStateError(f"{folder.name}: missing evidence: {', '.join(missing)}")

    data = traceability.build_traceability(change_id, folder, repo_root)
    advice = traceability.recommend(state["verification"], data)

    run_state.write_evidence(folder, "traceability.md", traceability.render_traceability(data))
    run_state.write_evidence(folder, SUMMARY_FILE, _render_summary(folder, state, data, advice))

    run_state.transition(
        state,
        run_state.AWAITING_RELEASE_DECISION,
        f"evidence consolidated (recommendation: {advice['recommendation']}), "
        "waiting for a release decision",
    )
    run_state.save_state(change_id, state, runs_dir)
    # Written after the transition so the file shows the state the Release Manager sees.
    run_state.write_evidence(
        folder, "factory-run.json", _render_run_json(folder, state, data, advice)
    )
    return EvidenceResult(change_id, run_state.AWAITING_RELEASE_DECISION, advice["recommendation"])


def refresh_summary(change_id: str, runs_dir: Path = run_state.RUNS_DIR) -> dict:
    """Rebuild the derived summary of a finished run after the accuracy fixes.

    Only ``traceability.md``, ``14-evidence-summary.md`` and ``factory-run.json`` are rewritten,
    from the traceability already stored in ``factory-run.json`` and the evidence files of the
    run. The old versions are archived (``*.attempt-N``) and the decisions, reports and findings
    are not touched. Tests of the factory are dropped from the coverage; nothing is added.
    """
    change_id = change_id.upper()
    folder = run_state.run_folder(change_id, runs_dir)
    state = run_state.load_state(change_id, runs_dir)
    stored = json.loads((folder / "factory-run.json").read_text(encoding="utf-8"))
    data = stored["traceability"]
    for criterion in data["acceptance_criteria"]:
        criterion["tests"] = [t for t in criterion["tests"] if traceability.is_product_test(t)]
    data["uncovered_acceptance_criteria"] = [
        c["id"] for c in data["acceptance_criteria"] if not c["tests"]
    ]
    advice = traceability.recommend(state["verification"], data)
    run_state.write_evidence(folder, "traceability.md", traceability.render_traceability(data))
    run_state.write_evidence(folder, SUMMARY_FILE, _render_summary(folder, state, data, advice))
    run_state.write_evidence(
        folder, "factory-run.json", _render_run_json(folder, state, data, advice)
    )
    for name in DECISION_FILES:  # the readable version of every decision the run recorded
        if (folder / name).is_file():
            run_state.write_markdown_companion(folder / name)
    return advice


def _render_run_json(folder: Path, state: dict, data: dict, advice: dict) -> str:
    """The run summary: the state plus what the evidence of the run shows.

    ``verification``, ``review`` and ``security`` are computed from the files the run wrote, not
    copied from the state, which only says whether verification passed.
    """
    gates = state["human_gates"]
    requirements = gates["requirements"]
    open_intake = (run_state.INTAKE_PENDING, run_state.AWAITING_CLARIFICATION)
    if requirements == "PENDING" and state["status"] not in open_intake:
        requirements = "NOT_REQUIRED"  # the Intake found nothing to clarify
    run = {
        **state,
        "requirements": requirements,
        "plan": gates["plan"],
        "implementation": _stage_done(folder, "05-coder-report.md"),
        "test_analysis": _stage_done(folder, "06-test-analysis.md"),
        "verification": verification_summary(folder, state["verification"]),
        "review": review_summary(folder, "review"),
        "security": review_summary(folder, "security"),
        "evidence": {
            "status": "CONSOLIDATED",
            "summary": SUMMARY_FILE,
            "traceability": "traceability.md",
            "run_summary": "factory-run.json",
        },
        # By role, as the project shows it; factory-state.json keeps them by gate name.
        "human_gates": {
            "product_owner": requirements,
            "tech_lead": gates["plan"],
            "reviewer": gates["review"],
            "release_manager": gates["release"],
        },
        "timing": run_state.timing_summary(state),
        "traceability": data,
        "recommendation": advice,  # a suggestion; the decision is in 15-release-decision.json
    }
    return json.dumps(run, indent=2) + "\n"


def _stage_done(folder: Path, report: str) -> str:
    return "COMPLETE" if (Path(folder) / report).is_file() else "NOT_RUN"


def verification_summary(folder: Path, status: str) -> dict:
    """Status, tests and lint of the LAST verification (the re-verification if there was a fix).

    A number the evidence does not show is ``None``: nothing is invented.
    """
    folder = Path(folder)
    path = folder / "12-re-verification.txt"
    if not path.is_file():
        path = folder / "07-verification.txt"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    passed = re.search(r"(\d+) passed", text)
    failed = re.search(r"(\d+) failed", text)
    if "All checks passed" in text:
        lint = "PASS"
    elif re.search(r"Found \d+ errors?", text):
        lint = "FAIL"
    else:
        lint = "NOT_RUN"
    return {
        "status": status,
        "tests_passed": int(passed.group(1)) if passed else None,
        "tests_failed": int(failed.group(1)) if failed else (0 if passed else None),
        "lint": lint,
    }


def review_summary(folder: Path, group: str) -> dict:
    """What an independent review (``review`` or ``security``) found, from the findings index.

    ``open_must_fix`` counts MUST_FIX findings that no fix resolved and no human rejected as
    invalid; a deferred one stays open, because the risk is accepted and not removed.
    """
    report, sources = REVIEW_GROUPS[group]
    folder = Path(folder)
    if not (folder / report).is_file():
        return {"status": "NOT_RUN"}
    mine = [f for f in findings.load_findings(folder) if f["source"] in sources]
    must = [f for f in mine if f["severity"] == "MUST_FIX"]
    open_must = [f for f in must if _still_open(f)]
    summary = {
        "status": "FINDINGS_OPEN" if open_must else "PASS",
        "must_fix": len(must),
        "should_fix": sum(f["severity"] == "SHOULD_FIX" for f in mine),
        "open_must_fix": len(open_must),
    }
    if group == "security":  # the project counts security findings as high / medium
        summary["high"], summary["medium"] = summary["must_fix"], summary["should_fix"]
    return summary


def _still_open(finding: dict) -> bool:
    decision = finding["decision"]
    rejected = bool(decision) and decision["decision"] == "REJECTED"
    return finding["resolution"] != "RESOLVED" and not rejected


def _render_summary(folder: Path, state: dict, data: dict, advice: dict) -> str:
    index = findings.load_findings(folder)
    lines = [
        f"# Evidence summary: {state['change_id']}",
        "",
        f"- Verification: `{state['verification']}`",
        f"- Review rounds: `{state.get('review_round', 0)}`",
        f"- Findings: {len(index)} total, "
        f"{sum(f['resolution'] == 'RESOLVED' for f in index)} resolved by a fix, "
        f"{sum(_closed_without_fix(f) for f in index)} closed by a human without a fix",
        f"- Acceptance criteria without a test: "
        f"{', '.join(data['uncovered_acceptance_criteria']) or 'none'}",
        "",
        "## Recommendation for the Release Manager",
        "",
        f"**{advice['recommendation']}** (derived from the facts below; the human decides).",
        "",
    ]
    lines += [f"- blocker: {blocker}" for blocker in advice["blockers"]]
    lines += [f"- caveat: {caveat}" for caveat in advice["caveats"]]
    if not advice["blockers"] and not advice["caveats"]:
        lines.append("- no blockers and no caveats")

    accepted_risks = [
        f for f in index if _closed_without_fix(f) and f["severity"] == "MUST_FIX"
    ]
    if accepted_risks:
        lines += ["", "## MUST_FIX findings a human closed without a fix", ""]
        lines += [
            f"- {f['id']} {f['title']}: {f['decision']['decision']} by "
            f"{f['decision']['decided_by']} ({f['decision']['reason']})"
            for f in accepted_risks
        ]

    if context_manifest.load(folder)["calls"]:
        lines += ["", "## Context given to the agents", ""]
        lines += [context_manifest.render(folder).rstrip()]

    lines += ["", "## Evidence files", ""]
    for filename in _evidence_listing(folder):
        lines.append(f"- `{filename}`")
    return "\n".join(lines) + "\n"


def _closed_without_fix(finding: dict) -> bool:
    decision = finding["decision"]
    return bool(decision) and decision["decision"] in ("REJECTED", "DEFERRED")


def _evidence_listing(folder: Path) -> list[str]:
    return sorted(
        path.name for path in folder.iterdir() if path.is_file() and path.name != SUMMARY_FILE
    )
