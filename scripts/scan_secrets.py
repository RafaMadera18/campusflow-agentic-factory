"""Scan the repository for secrets. Exits 1 when something looks like one.

Usage: python scripts/scan_secrets.py

Same scan the review stage runs (`factory_app.review_runner.secret_scan`): real secret shapes
in tracked and not-yet-committed files, never printing the values. Costs nothing and calls no
model, so it also runs in CI.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/scan_secrets.py` import factory_app

from factory_app import review_runner  # noqa: E402


def main() -> int:
    report = review_runner.secret_scan(ROOT)
    print(report)
    return 0 if report.startswith("SECRET SCAN: PASS") else 1


if __name__ == "__main__":
    raise SystemExit(main())
