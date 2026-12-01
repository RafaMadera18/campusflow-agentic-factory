"""Tests for choosing the Gemini model with FACTORY_MODEL, without touching the code.

The reference model stays the default. A saturated or unavailable model (the free tier answers
503 under demand) can be swapped from the environment, and every cassette and summary says
which model was used.
"""

import json
from pathlib import Path

import pytest

from factory_app import agents, cassette

ROOT = Path(__file__).resolve().parents[2]
LIVE_SCRIPTS = ("run_planning.py", "run_coding.py", "run_review.py", "run_fix.py")


# --- resolving the model -------------------------------------------------------------------------


def test_the_reference_model_is_the_default():
    assert agents.resolve_model({}) == "gemini-3.8-flash"
    assert agents.DEFAULT_MODEL == "gemini-3.8-flash"


def test_factory_model_overrides_the_default():
    assert agents.resolve_model({"FACTORY_MODEL": "gemini-3.7-flash"}) == "gemini-3.7-flash"


@pytest.mark.parametrize("blank", ["", "   "])
def test_a_blank_value_falls_back_to_the_default(blank):
    assert agents.resolve_model({"FACTORY_MODEL": blank}) == agents.DEFAULT_MODEL


def test_spaces_around_the_name_are_ignored():
    assert agents.resolve_model({"FACTORY_MODEL": "  gemini-3.5-flash-lite \n"}) == (
        "gemini-3.5-flash-lite"
    )


@pytest.mark.parametrize(
    "bad", ["models/gemini-3.7-flash", "gemini 3.7", "gemini-3.7-flash; rm -rf", "../x", "-flash"]
)
def test_a_value_that_is_not_a_model_name_is_refused_with_a_clear_message(bad):
    with pytest.raises(ValueError, match="FACTORY_MODEL"):
        agents.resolve_model({"FACTORY_MODEL": bad})


def test_every_agent_uses_the_one_resolved_model():
    every_agent = [
        agents.intake_agent,
        agents.planner_agent,
        agents.coder_agent,
        agents.test_analyst_agent,
        agents.reviewer_agent,
        agents.security_agent,
        agents.evidence_agent,
    ]

    assert {agent.model for agent in every_agent} == {agents.GEMINI_MODEL}


# --- a model chosen in .env must be seen before the agents are built -----------------------


@pytest.mark.parametrize("script", LIVE_SCRIPTS)
def test_scripts_load_the_env_file_before_importing_the_agents(script):
    # The model is read when factory_app.agents is imported, so .env must already be loaded.
    source = (ROOT / "scripts" / script).read_text(encoding="utf-8")

    assert source.index("load_dotenv(ROOT") < source.index("from factory_app.agents import")


def test_the_example_env_file_documents_the_option_without_enabling_it():
    example = (ROOT / ".env.example").read_text(encoding="utf-8")

    assert "# FACTORY_MODEL=" in example
    assert "\nFACTORY_MODEL=" not in example  # commented out: the reference model is the default


# --- which model was used is part of the evidence -------------------------------------------


def test_a_recorded_call_keeps_the_model_it_used(tmp_path):
    ask = cassette.wrap_agent(
        "CoderAgent",
        lambda prompt, state: "R",
        {"FACTORY_AGENT_MODE": "record", "FACTORY_ALLOW_LIVE": "1", "FACTORY_CASSETTE": "demo"},
        tmp_path,
        model="gemini-3.7-flash",
    )
    cassette.reset_live_calls()

    ask("prompt", {})

    saved = json.loads((tmp_path / "cassettes" / "demo.json").read_text(encoding="utf-8"))
    assert saved["calls"][0]["model"] == "gemini-3.7-flash"


def test_the_cost_line_names_the_model(tmp_path):
    cassette.reset_live_calls()
    ask = cassette.wrap_agent(
        "CoderAgent", lambda prompt, state: "R", {"FACTORY_ALLOW_LIVE": "1"}, tmp_path,
        model="gemini-3.7-flash",
    )

    ask("one", {})
    ask("two", {})

    line = cassette.summary_line()
    assert "2" in line and "gemini-3.7-flash" in line


def test_the_cost_line_without_calls_still_says_so():
    cassette.reset_live_calls()

    assert cassette.summary_line() == "No Gemini calls were made in this run."
