"""Run the independent review and security review (first review, or re-review after a fix).

Usage: python scripts/run_review.py CR-001

Needs VERIFICATION_PASSED (first review) or FIX_VERIFICATION_PASSED (re-review). The agents
only report; a human decides every finding with decide_finding.py.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/run_review.py` import factory_app

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")  # first: FACTORY_MODEL and the key live there

from factory_app import cassette, findings, run_state  # noqa: E402
from factory_app.adk_runtime import make_agent_fn  # noqa: E402
from factory_app.agents import reviewer_agent, security_agent  # noqa: E402
from factory_app.review_runner import run_review  # noqa: E402


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/run_review.py CR-001")
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    change_id = sys.argv[1].strip().upper()

    try:
        result = run_review(
            change_id,
            make_agent_fn(reviewer_agent),
            make_agent_fn(security_agent),
        )
    except (run_state.RunStateError, cassette.CassetteError) as error:
        raise SystemExit(str(error)) from error

    print(f"{result.change_id}: {result.status} (review round {result.review_round})")
    print(cassette.summary_line())
    waiting = findings.undecided(findings.load_findings(run_state.run_folder(change_id)))
    if not waiting:
        print(
            "No finding is waiting for a decision. The reviewer closes the review with:\n"
            f'  python scripts/approve_gate.py {change_id} review APPROVED "<why>" '
            "--by <name> --role reviewer"
        )
        return
    print(f"{len(waiting)} finding(s) wait for a human decision:")
    for finding in waiting:
        print(f"  {finding['id']} [{finding['severity']}] {finding['title']}")
    print(
        "Decide each one (ACCEPTED / REJECTED / MODIFIED / DEFERRED) with:\n"
        f'  python scripts/decide_finding.py {change_id} <id> <decision> "<why>" '
        "--by <name> --role reviewer"
    )


if __name__ == "__main__":
    main()
