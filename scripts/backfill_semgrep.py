"""Add a Semgrep scan to runs that were reviewed on a machine where Semgrep could not run.

Usage:
  python scripts/backfill_semgrep.py CR-001 CR-002 ...

Runs Semgrep once (installed, or through Docker) on the current checkout and writes
``07a-semgrep-backfill.txt`` in each run folder. The original ``07a-semgrep.txt`` (SKIPPED) is
not touched: the backfill says it was made after the run, on which commit, and that it covers
the final state of the code, which includes the changes of later runs.
"""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/backfill_semgrep.py` import factory_app

from factory_app import review_runner, run_state  # noqa: E402

BACKFILL_FILE = "07a-semgrep-backfill.txt"


def header(commit: str) -> str:
    return (
        "BACKFILL: this scan was made after the run, not during its review.\n"
        f"Commit: {commit}\n"
        f"Made at: {datetime.now(timezone.utc).isoformat()}\n"
        "Covers: the final state of campusflow/, factory_app/ and scripts/ at that commit, "
        "which includes the changes of later runs.\n"
        "The original 07a-semgrep.txt of the run is kept as it was.\n\n"
    )


def backfill(change_ids: list[str], report: str, commit: str, runs_dir: Path) -> list[Path]:
    written = []
    for change_id in change_ids:
        folder = run_state.run_folder(change_id, runs_dir)
        if not (folder / "factory-state.json").is_file():
            raise SystemExit(f"{change_id}: run not found")
        path = folder / BACKFILL_FILE
        path.write_text(header(commit) + report, encoding="utf-8")
        written.append(path)
    return written


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python scripts/backfill_semgrep.py CR-001 [CR-002 ...]")
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True, check=False
    ).stdout.strip()
    report = review_runner.run_semgrep(ROOT)
    if not report.startswith("SCANNER: PASS") and not report.startswith("SCANNER: FAIL"):
        raise SystemExit(f"Semgrep did not run, nothing written:\n{report}")
    ids = [name.upper() for name in sys.argv[1:]]
    for path in backfill(ids, report, commit, run_state.RUNS_DIR):
        print(f"written: {path.relative_to(ROOT)}")
    print(report.splitlines()[0])


if __name__ == "__main__":
    main()
