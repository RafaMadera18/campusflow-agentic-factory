"""Grade the traces of ``agents-cli eval generate`` with the Gemini Developer API.

``agents-cli eval run`` generates the traces locally with the API key, but its grading step uses
the Vertex evaluation service and asks for a Google Cloud project, which the mandatory path of
the project rules out ($0, no billing). The traces are plain JSON, so this module reads them
and asks a judge model the same questions as ``tests/eval/eval_config.yaml`` through the free
API. The model call is a plain function so the tests never call a model.

The result has the shape of the deterministic suite (scenarios with ``id`` and ``passed``, and
metrics), so ``scripts/compare_evals.py`` compares two versions of the factory without changes.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

import yaml

PASSING_SCORE = 4  # of 5: a case passes a metric when the judge gives at least this
SCORE_PATTERN = re.compile(r'"score"\s*:\s*([1-5])\b')
EXPLANATION_PATTERN = re.compile(r'"explanation"\s*:\s*"((?:[^"\\]|\\.)*)"', re.DOTALL)

JudgeFn = Callable[[str, str], str]  # (judge model, prompt) -> the judge's text


def load_cases(trace_path: Path) -> list[dict]:
    """The cases of a trace file as ``{id, prompt, response}``, all text."""
    data = json.loads(Path(trace_path).read_text(encoding="utf-8"))
    cases = []
    for case in data["eval_cases"]:
        cases.append(
            {
                "id": case["eval_case_id"],
                "prompt": _text(case["prompt"]),
                "response": _text(case["responses"][0]["response"]) if case["responses"] else "",
            }
        )
    return cases


def _text(message: dict) -> str:
    return "".join(part.get("text", "") for part in message.get("parts", []))


def load_metrics(config_path: Path) -> list[dict]:
    """The custom metrics of the eval config that ``metrics_to_run`` asks for."""
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    wanted = config.get("metrics_to_run", [])
    metrics = {m["name"]: m for m in config.get("custom_metrics", [])}
    unknown = [name for name in wanted if name not in metrics]
    if unknown:
        raise ValueError(f"metrics without a definition in the config: {unknown}")
    return [metrics[name] for name in wanted]


def build_prompt(template: str, prompt: str, response: str) -> str:
    """Fill the ``{prompt}`` and ``{response}`` placeholders.

    ``str.format`` cannot be used: the templates contain JSON braces of their own.
    """
    return template.replace("{prompt}", prompt).replace("{response}", response)


def parse_verdict(text: str) -> dict:
    """The judge's score (1-5) and explanation; an answer without a score is a failure."""
    found = SCORE_PATTERN.search(text or "")
    if not found:
        return {"score": None, "explanation": "the judge did not return a score"}
    explanation = EXPLANATION_PATTERN.search(text)
    return {
        "score": int(found.group(1)),
        "explanation": explanation.group(1).strip() if explanation else "",
    }


def grade(
    trace_path: Path,
    config_path: Path,
    judge: JudgeFn,
    *,
    git_commit: str | None = None,
    now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> dict:
    """Grade every case with every metric; the same shape as a suite result."""
    cases = load_cases(trace_path)
    metrics = load_metrics(config_path)
    scenarios = []
    for case in cases:
        scores: dict[str, int | None] = {}
        explanations: dict[str, str] = {}
        for metric in metrics:
            prompt = build_prompt(metric["prompt_template"], case["prompt"], case["response"])
            verdict = parse_verdict(judge(metric["judge_model"], prompt))
            scores[metric["name"]] = verdict["score"]
            explanations[metric["name"]] = verdict["explanation"]
        passed = all(score is not None and score >= PASSING_SCORE for score in scores.values())
        scenarios.append(
            {
                "id": case["id"],
                "name": case["id"].replace("_", " "),
                "expectation": f"every metric at {PASSING_SCORE}/5 or more",
                "passed": passed,
                "observed": "; ".join(f"{name}={score}" for name, score in scores.items()),
                "metrics": scores,
                "explanations": explanations,
            }
        )
    return {
        "suite": "agents-cli-judge",
        "created_at": now().isoformat(),
        "git_commit": git_commit,
        "judge_models": sorted({m["judge_model"] for m in metrics}),
        "scenarios": scenarios,
        "metrics": _averages(scenarios, [m["name"] for m in metrics]),
    }


def _averages(scenarios: list[dict], names: list[str]) -> dict:
    result: dict[str, float | int] = {
        "cases_total": len(scenarios),
        "cases_passed": sum(s["passed"] for s in scenarios),
    }
    for name in names:
        scores = [s["metrics"][name] for s in scenarios if s["metrics"][name] is not None]
        result[f"{name}_mean"] = round(sum(scores) / len(scores), 2) if scores else 0
    return result
