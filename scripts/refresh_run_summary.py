"""Rebuild the derived summary of a finished run: traceability, evidence summary, factory-run.json.

Usage:
  python scripts/refresh_run_summary.py CR-001 [CR-002 ...]

Used after the accuracy fixes of the consolidation (the factory's own tests no longer count as
coverage; review, security and verification are read from the evidence). Reports, findings and
human decisions are not touched and the old files are archived as ``*.attempt-N``.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/refresh_run_summary.py` import factory_app

from factory_app import evidence_runner, run_state  # noqa: E402


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python scripts/refresh_run_summary.py CR-001 [CR-002 ...]")
    for change_id in sys.argv[1:]:
        try:
            advice = evidence_runner.refresh_summary(change_id)
        except (run_state.RunStateError, OSError, KeyError) as error:
            raise SystemExit(f"{change_id}: not refreshed: {error}") from error
        print(f"{change_id.upper()}: summary rebuilt, recommendation {advice['recommendation']}")


if __name__ == "__main__":
    main()
