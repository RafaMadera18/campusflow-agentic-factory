"""Add guidance from the Tech Lead to an approved plan when the agents are stuck.

Usage:
  python scripts/amend_plan.py CR-002 "API tests must not share one SQLite connection across
  threads" --by Rafa --role tech_lead [--scope-files campusflow/repository.py]

Only allowed while the run is stuck (VERIFICATION_FAILED or FIX_VERIFICATION_FAILED). The
approval is never edited: the amendment is a new signed entry in 04b-plan-amendments.json that
reaches the Coder and the Test Analyst the next time they run.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/amend_plan.py` import factory_app

from factory_app import run_state  # noqa: E402


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Amend an approved plan of a stuck run.")
    parser.add_argument("change_id", help="for example CR-002")
    parser.add_argument("instruction", help="what the agents must do differently (required)")
    parser.add_argument("--by", required=True, help="name of the person who decides")
    parser.add_argument("--role", required=True, help="tech_lead or product_owner")
    parser.add_argument(
        "--scope-files",
        nargs="+",
        metavar="PATH",
        help="extra files the guidance requires that the plan never listed",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()
    try:
        path = run_state.record_plan_amendment(
            args.change_id,
            args.instruction,
            decided_by=args.by,
            role=args.role.lower(),
            scope_files=args.scope_files,
        )
    except run_state.RunStateError as error:
        raise SystemExit(f"Amendment NOT recorded: {error}") from error
    status = run_state.load_state(args.change_id)["status"]
    print(f"Recorded. Evidence: {path.relative_to(ROOT)}")
    print(f"Run status is still {status}; run the stage again so the agents get the amendment.")


if __name__ == "__main__":
    main()
