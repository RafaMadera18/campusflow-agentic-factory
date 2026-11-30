"""Record the human decision on ONE review finding.

Usage:
  python scripts/decide_finding.py CR-001 RF-01 ACCEPTED "Real bug, fix it" --by Ana --role reviewer

Decisions: ACCEPTED, REJECTED, MODIFIED (accept but narrow or redirect the fix: say how in the
reason) and DEFERRED. When every finding has a decision, accepted and modified ones authorize
the Coder to fix exactly those (`python scripts/run_fix.py CR-001`).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/decide_finding.py` import factory_app

from factory_app import findings, run_state  # noqa: E402


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Record the human decision on one finding.")
    parser.add_argument("change_id", help="for example CR-001")
    parser.add_argument("finding_id", help="for example RF-01 or SEC-01")
    parser.add_argument("decision", help=f"one of {list(findings.DECISIONS)}")
    parser.add_argument("reason", help="why the human decided this (required)")
    parser.add_argument("--by", required=True, help="name of the person who decides")
    parser.add_argument("--role", required=True, help="reviewer")
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()
    change_id = args.change_id.upper()
    try:
        status = run_state.record_finding_decision(
            change_id,
            args.finding_id.upper(),
            args.decision.upper(),
            args.reason,
            decided_by=args.by,
            role=args.role.lower(),
        )
    except run_state.RunStateError as error:
        raise SystemExit(f"Decision NOT recorded: {error}") from error

    print(f"Recorded {args.finding_id.upper()}: {args.decision.upper()}. Run status: {status}")
    folder = run_state.run_folder(change_id)
    waiting = findings.undecided(findings.load_findings(folder))
    if waiting:
        print(f"Still waiting for a decision: {[f['id'] for f in waiting]}")
    elif status == run_state.FIX_REQUIRED:
        print(f"Fixes authorized. Next: python scripts/run_fix.py {change_id}")
    else:
        print(
            "Every finding is decided and none needs a fix. Close the review with:\n"
            f'  python scripts/approve_gate.py {change_id} review APPROVED "<why>" '
            "--by <name> --role reviewer"
        )


if __name__ == "__main__":
    main()
