"""Build a static HTML dashboard of the runs.

Usage:
  python scripts/build_dashboard.py                  # writes runs/dashboard.html
  python scripts/build_dashboard.py --out my.html

Open the file in a browser. It reads only `runs/`, calls no model and starts no server.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/build_dashboard.py` import factory_app

from factory_app import dashboard, run_state  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the dashboard of the runs.")
    parser.add_argument("--out", default=str(run_state.RUNS_DIR / "dashboard.html"))
    args = parser.parse_args()
    runs = dashboard.load_runs(run_state.RUNS_DIR)
    Path(args.out).write_text(dashboard.render(runs), encoding="utf-8")
    print(f"{len(runs)} run(s) written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
