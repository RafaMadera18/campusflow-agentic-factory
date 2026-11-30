"""Consolidate the evidence of a run and open the human release gate.

Usage: python scripts/consolidate_evidence.py CR-001

Needs status READY_TO_CONSOLIDATE (the human review is closed). Writes the evidence summary,
the traceability and factory-run.json from the run's real evidence, then waits for the
Release Manager.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/consolidate_evidence.py` import factory_app

from factory_app import run_state  # noqa: E402
from factory_app.evidence_runner import run_evidence  # noqa: E402


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/consolidate_evidence.py CR-001")
    change_id = sys.argv[1].strip().upper()
    try:
        result = run_evidence(change_id)
    except run_state.RunStateError as error:
        raise SystemExit(str(error)) from error

    print(f"{result.change_id}: {result.status}")
    print(
        f"Recommendation: {result.recommendation} "
        f"(read runs/{result.change_id}/14-evidence-summary.md for the reasons).\n"
        "The Release Manager decides, whatever the recommendation says:\n"
        f'  python scripts/approve_gate.py {result.change_id} release APPROVED|REJECTED "<why>" '
        "--by <name> --role release_manager"
    )


if __name__ == "__main__":
    main()
