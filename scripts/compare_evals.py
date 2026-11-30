"""Compare two saved evaluation results: what got fixed, what broke, how the metrics moved.

Usage: python scripts/compare_evals.py evals/results/baseline.json evals/results/improved.json

Exits 1 when a scenario that passed before fails now. Costs nothing: it only reads two files.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/compare_evals.py` import factory_app

from factory_app import evals  # noqa: E402


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python scripts/compare_evals.py baseline.json improved.json")
    baseline, improved = (json.loads(Path(p).read_text(encoding="utf-8")) for p in sys.argv[1:])
    comparison = evals.compare_results(baseline, improved)

    print(f"baseline: {baseline.get('git_commit')}  ->  improved: {improved.get('git_commit')}")
    for label in ("fixed", "regressed", "unchanged", "added", "removed"):
        print(f"{label:>10}: {', '.join(comparison[label]) or '-'}")
    print("\nMetric changes:")
    for name, change in comparison["metric_changes"].items():
        print(f"  {name}: {change['before']} -> {change['after']} ({change['delta']:+})")
    if not comparison["metric_changes"]:
        print("  none")
    return 1 if comparison["has_regressions"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
