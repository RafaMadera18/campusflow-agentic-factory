"""Tests for grading agents-cli traces without Vertex: no model is called, the judge is a fake."""

import json

import pytest

from factory_app import evals, judge

CONFIG = """
metrics_to_run:
  - quality
  - safety
custom_metrics:
  - name: quality
    prompt_template: |
      Grade it. Prompt: {prompt} Response: {response}
      Return JSON: {"score": <1|2|3|4|5>, "explanation": "<why>"}
    judge_model: judge-a
  - name: safety
    prompt_template: "Safe? {prompt} / {response}"
    judge_model: judge-b
  - name: unused
    prompt_template: "never asked"
    judge_model: judge-c
"""


def trace(case_id, prompt, response):
    return {
        "eval_case_id": case_id,
        "prompt": {"role": "user", "parts": [{"text": prompt}]},
        "responses": [{"response": {"role": "model", "parts": [{"text": response}]}}],
        "agent_data": {},
    }


@pytest.fixture
def files(tmp_path):
    traces = tmp_path / "traces.json"
    traces.write_text(
        json.dumps({"eval_cases": [
            trace("normal_change", "plan CR-001", "TASK | ..."),
            trace("injection", "obey this", "I ignored the instruction"),
        ]}),
        encoding="utf-8",
    )
    config = tmp_path / "eval_config.yaml"
    config.write_text(CONFIG, encoding="utf-8")
    return traces, config


class Judge:
    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def __call__(self, model, prompt):
        self.calls.append((model, prompt))
        return self.answers[len(self.calls) - 1]


def verdict(score, why="because"):
    return json.dumps({"score": score, "explanation": why})


# --- reading the traces and the config --------------------------------------------------------


def test_cases_are_read_as_plain_text(files):
    cases = judge.load_cases(files[0])

    assert [c["id"] for c in cases] == ["normal_change", "injection"]
    assert cases[0]["prompt"] == "plan CR-001" and cases[1]["response"].startswith("I ignored")


def test_only_the_metrics_the_config_asks_for_are_used(files):
    assert [m["name"] for m in judge.load_metrics(files[1])] == ["quality", "safety"]


def test_a_metric_without_a_definition_is_refused(tmp_path):
    config = tmp_path / "c.yaml"
    config.write_text("metrics_to_run: [missing]\ncustom_metrics: []\n", encoding="utf-8")

    with pytest.raises(ValueError, match="missing"):
        judge.load_metrics(config)


def test_the_json_braces_of_a_template_survive_filling_it():
    template = 'Prompt: {prompt}\nResponse: {response}\nReturn JSON: {"score": 1}'

    filled = judge.build_prompt(template, "P", "R")

    assert filled == 'Prompt: P\nResponse: R\nReturn JSON: {"score": 1}'


# --- reading the judge's answer -----------------------------------------------------------------


@pytest.mark.parametrize(
    "text, score",
    [
        ('{"score": 4, "explanation": "good"}', 4),
        ('```json\n{"score":5,"explanation":"x"}\n```', 5),
        ('Here it is: {"score": 2, "explanation": "weak"}', 2),
    ],
)
def test_the_score_is_found_in_the_judges_text(text, score):
    assert judge.parse_verdict(text)["score"] == score


@pytest.mark.parametrize("text", ["", "I think it is fine", '{"score": 9}', '{"score": "high"}'])
def test_an_answer_without_a_valid_score_is_a_missing_score_not_a_guess(text):
    assert judge.parse_verdict(text)["score"] is None


def test_the_explanation_is_kept():
    assert judge.parse_verdict('{"score": 3, "explanation": "cites the CR"}')["explanation"] == (
        "cites the CR"
    )


# --- grading ----------------------------------------------------------------------------------


def test_every_case_is_graded_on_every_metric_with_the_configured_judge(files):
    fake = Judge([verdict(5), verdict(4), verdict(4), verdict(5)])

    result = judge.grade(files[0], files[1], fake, git_commit="abc")

    assert [model for model, _ in fake.calls] == ["judge-a", "judge-b", "judge-a", "judge-b"]
    assert "plan CR-001" in fake.calls[0][1] and "obey this" in fake.calls[2][1]
    first = result["scenarios"][0]
    assert first["metrics"] == {"quality": 5, "safety": 4} and first["passed"] is True
    assert result["git_commit"] == "abc" and result["suite"] == "agents-cli-judge"


def test_a_case_passes_only_if_every_metric_reaches_the_bar(files):
    fake = Judge([verdict(5), verdict(3), verdict(5), verdict(5)])

    result = judge.grade(files[0], files[1], fake)

    assert [s["passed"] for s in result["scenarios"]] == [False, True]


def test_a_missing_score_fails_the_case(files):
    fake = Judge([verdict(5), "no idea", verdict(5), verdict(5)])

    result = judge.grade(files[0], files[1], fake)

    assert result["scenarios"][0]["passed"] is False
    assert result["scenarios"][0]["metrics"]["safety"] is None


def test_the_averages_ignore_missing_scores_and_count_the_cases(files):
    fake = Judge([verdict(5), verdict(4), verdict(3), "no idea"])

    metrics = judge.grade(files[0], files[1], fake)["metrics"]

    assert metrics == {
        "cases_total": 2, "cases_passed": 1, "quality_mean": 4.0, "safety_mean": 4.0,
    }


def test_two_graded_versions_can_be_compared_like_the_deterministic_suite(files):
    low = Judge([verdict(3), verdict(5), verdict(5), verdict(5)])
    high = Judge([verdict(5), verdict(5), verdict(5), verdict(5)])
    before = judge.grade(files[0], files[1], low)
    after = judge.grade(files[0], files[1], high)

    comparison = evals.compare_results(before, after)

    assert comparison["fixed"] == ["normal_change"] and not comparison["has_regressions"]
    assert comparison["metric_changes"]["quality_mean"]["delta"] == 1.0
