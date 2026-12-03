"""Record a correction a person made by hand to a stuck run, and verify it.

Usage:
  # 1. edit campusflow/ or tests/ yourself, on the run's branch
  # 2. then:
  python scripts/record_fix.py CR-006 "removed an unused import" --by Rafa --role tech_lead

Only for a run stuck in VERIFICATION_FAILED or FIX_VERIFICATION_FAILED, or cut short in
CODING_COMPLETE (before its verification). It records who changed
what and why (05b-human-fixes.json), runs the same Verification Gate as for the Coder (pytest,
ruff, the weakened-tests guard) and moves the run on only if it is green. No model is called.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/record_fix.py` import factory_app

from factory_app import human_fix_runner, run_state  # noqa: E402


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Record a correction made by hand.")
    parser.add_argument("change_id", help="for example CR-006")
    parser.add_argument("reason", help="what you corrected and why (required)")
    parser.add_argument("--by", required=True, help="name of the person who edited the code")
    parser.add_argument("--role", required=True, help="tech_lead or reviewer")
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()
    try:
        result = human_fix_runner.run_human_fix(
            args.change_id, args.reason, decided_by=args.by, role=args.role.lower()
        )
    except run_state.RunStateError as error:
        raise SystemExit(f"Correction NOT recorded: {error}") from error
    print(f"{result.change_id}: {result.status}")
    print(f"Changed files: {', '.join(result.files)}")
    if result.status in (run_state.VERIFICATION_PASSED, run_state.FIX_VERIFICATION_PASSED):
        print(f"Verification passed. Next: python scripts/run_review.py {result.change_id}")
    else:
        print(
            "The Verification Gate is still red (see 07-verification.txt or "
            "12-re-verification.txt). Correct the code and record it again."
        )


if __name__ == "__main__":
    main()
