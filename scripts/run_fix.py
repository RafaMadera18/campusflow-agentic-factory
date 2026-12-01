"""Fix the review findings a human authorized, then re-verify.

Usage: python scripts/run_fix.py CR-001

Requires status FIX_REQUIRED (decide every finding first with decide_finding.py). Runs the
Coder on exactly the authorized findings and then the deterministic verification gate.
A green gate only makes the run eligible for the re-review (python scripts/run_review.py).
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/run_fix.py` import factory_app

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")  # first: FACTORY_MODEL and the key live there

from factory_app import cassette, run_state  # noqa: E402
from factory_app.adk_runtime import make_agent_fn  # noqa: E402
from factory_app.agents import coder_agent  # noqa: E402
from factory_app.fix_runner import MAX_FIX_ATTEMPTS, run_fix  # noqa: E402


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/run_fix.py CR-001")
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    change_id = sys.argv[1].strip().upper()

    try:
        result = run_fix(change_id, make_agent_fn(coder_agent))
    except (run_state.RunStateError, cassette.CassetteError) as error:
        raise SystemExit(str(error)) from error

    print(f"{result.change_id}: {result.status} ({result.attempts} coder attempt(s))")
    print(cassette.summary_line())
    if result.status == run_state.FIX_VERIFICATION_PASSED:
        print(
            "Re-verification passed (12-re-verification.txt). Next, the independent re-review:\n"
            f"  python scripts/run_review.py {result.change_id}"
        )
        return
    print(
        f"STOPPED: re-verification is still red after {MAX_FIX_ATTEMPTS} retries.\n"
        f"Read runs/{result.change_id}/12-re-verification.txt and intervene as a human.\n"
        "Running this script again starts a fresh batch of retries."
    )


if __name__ == "__main__":
    main()
