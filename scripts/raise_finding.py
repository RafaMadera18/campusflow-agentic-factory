"""Raise a review finding the independent reviewers missed.

Usage:
  python scripts/raise_finding.py CR-001 MUST_FIX "Cancel and promote is not atomic" \
      "service.py:78 inner commit() calls make the transaction a no-op" \
      --by Rafa --role reviewer

Only while the review is open (AWAITING_REVIEW_DECISIONS). The finding gets an id like HF-01
and waits for a decision like any other (`scripts/decide_finding.py`); an accepted one is fixed
by the Coder and rechecked by the Reviewer in the re-review.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/raise_finding.py` import factory_app

from factory_app import findings, run_state  # noqa: E402


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Raise a finding the agents missed.")
    parser.add_argument("change_id", help="for example CR-001")
    parser.add_argument("severity", help=f"one of {list(findings.SEVERITIES)}")
    parser.add_argument("title", help="short title of the problem")
    parser.add_argument("evidence", help="where it is and how you know (file:line, a test)")
    parser.add_argument("--by", required=True, help="name of the person who raises it")
    parser.add_argument("--role", required=True, help="reviewer")
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()
    try:
        finding_id = run_state.record_human_finding(
            args.change_id.upper(),
            severity=args.severity.upper(),
            title=args.title,
            evidence=args.evidence,
            decided_by=args.by,
            role=args.role.lower(),
        )
    except run_state.RunStateError as error:
        raise SystemExit(f"Finding NOT recorded: {error}") from error
    print(f"Recorded {finding_id}. It waits for a decision:")
    change_id = args.change_id.upper()
    print(
        f'  python scripts/decide_finding.py {change_id} {finding_id} ACCEPTED "<why>" '
        "--by <name> --role reviewer"
    )


if __name__ == "__main__":
    main()
