"""Consolidate the evidence of a run and open the human release gate.

Nothing here is written by a model. The summary, the traceability and ``factory-run.json``
are built from files the run already produced (reports, findings, decisions, scanner output)
and from the repository, so the Release Manager decides from facts and not from memory.
"""

from __future__ import annotations

import json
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
    run_state.write_evidence(folder, "factory-run.json", _render_run_json(state, data, advice))
    return EvidenceResult(change_id, run_state.AWAITING_RELEASE_DECISION, advice["recommendation"])


def _render_run_json(state: dict, data: dict, advice: dict) -> str:
    run = {
        **state,
        "traceability": data,
        "recommendation": advice,  # a suggestion; the decision is in 15-release-decision.json
    }
    return json.dumps(run, indent=2) + "\n"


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
