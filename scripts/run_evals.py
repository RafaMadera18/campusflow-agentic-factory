"""Run the evaluation suite of the factory, or read the metrics of a real run.

Usage:
  python scripts/run_evals.py                                   all scenarios, print a table
  python scripts/run_evals.py --only E02 E05                    only those scenarios
  python scripts/run_evals.py --out evals/results/baseline.json save the results as JSON
  python scripts/run_evals.py --real-run CR-003                 metrics read from a real run

The scenarios use scripted agents: no Gemini call, no cost, a few seconds. Exits 1 when any
scenario fails. Compare two saved results with scripts/compare_evals.py.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/run_evals.py` import factory_app

from factory_app import evals, run_state  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the factory itself.")
    parser.add_argument("--only", nargs="+", metavar="ID", help="scenario ids, for example E02")
    parser.add_argument("--out", help="write the results to this JSON file")
    parser.add_argument("--real-run", metavar="CR-ID", help="read the metrics of a real run")
    args = parser.parse_args()

    if args.real_run:
        return _real_run(args.real_run.upper(), args.out)

    try:
        results = evals.run_suite(only=args.only)
    except ValueError as error:
        raise SystemExit(str(error)) from error

    for scenario in results["scenarios"]:
        mark = "PASS" if scenario["passed"] else "FAIL"
        print(f"{mark}  {scenario['id']}  {scenario['name']}")
        print(f"      expected: {scenario['expectation']}")
        print(f"      observed: {scenario['observed']}")
    print("\nMetrics:")
    for name, value in results["metrics"].items():
        print(f"  {name}: {value}")
    if args.out:
        evals.write_results(results, Path(args.out))
        print(f"\nSaved to {args.out}")
    metrics = results["metrics"]
    return 0 if metrics["scenarios_passed"] == metrics["scenarios_total"] else 1


def _real_run(change_id: str, out: str | None) -> int:
    folder = run_state.run_folder(change_id)
    if not folder.is_dir():
        raise SystemExit(f"Run not found: {change_id}")
    metrics = evals.run_metrics(folder)
    print(json.dumps(metrics, indent=2))
    if out:
        evals.write_results({"suite": f"real-run-{change_id}", "metrics": metrics}, Path(out))
        print(f"Saved to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
