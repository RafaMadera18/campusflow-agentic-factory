"""Grade the traces of `agents-cli eval generate` with the Gemini Developer API (no GCP project).

Usage:
  agents-cli eval generate --dataset tests/eval/datasets/basic-dataset.json   # makes the traces
  python scripts/grade_traces.py TRACES.json --out a.json
  python scripts/compare_evals.py a.json b.json

Why not `agents-cli eval run`: its grading step needs a Google Cloud project (Vertex), which the
mandatory path of the project rules out. This sends each trace to a judge model with the same
metrics as tests/eval/eval_config.yaml, through the free API key. It costs one request per
case and metric, so it asks for FACTORY_ALLOW_LIVE=1 like every script that calls a model.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/grade_traces.py` import factory_app

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from factory_app import evals, judge, retry  # noqa: E402

PAUSE_SECONDS = 6.0  # keeps a free-tier key under its requests-per-minute limit


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Grade agents-cli traces without Vertex.")
    parser.add_argument("traces", help="a traces_*.json file made by `agents-cli eval generate`")
    parser.add_argument("--config", default=str(ROOT / "tests/eval/eval_config.yaml"))
    parser.add_argument("--out", required=True, help="where to write the results (JSON)")
    return parser.parse_args()


def gemini_judge(model: str, prompt: str) -> str:
    from google import genai

    client = genai.Client()  # reads GOOGLE_API_KEY / GEMINI_API_KEY

    def call() -> str:
        return client.models.generate_content(model=model, contents=prompt).text or ""

    answer = retry.call_with_retries(call)
    time.sleep(PAUSE_SECONDS)
    return answer


def current_commit() -> str | None:
    done = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True, check=False
    )
    return done.stdout.strip() or None


def main() -> int:
    args = parse_arguments()
    if os.environ.get("FACTORY_ALLOW_LIVE") != "1":
        raise SystemExit(
            "This calls Gemini (one request per case and metric). Set FACTORY_ALLOW_LIVE=1."
        )
    results = judge.grade(
        Path(args.traces), Path(args.config), gemini_judge, git_commit=current_commit()
    )
    evals.write_results(results, Path(args.out))
    for scenario in results["scenarios"]:
        mark = "PASS" if scenario["passed"] else "FAIL"
        print(f"{mark}  {scenario['id']}: {scenario['observed']}")
    print(results["metrics"])
    print(f"Saved to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
