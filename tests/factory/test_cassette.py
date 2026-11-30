"""Tests for record/replay of agent responses. No model is ever called: the "live" agent is a
fake function, so these tests also prove that replay and the safety switch cost nothing."""

import json
import subprocess

import pytest

from factory_app import cassette, tools
from factory_app.cassette import CassetteError, CassetteMismatch, LiveCallsNotAllowed

RECORD = {"FACTORY_AGENT_MODE": "record", "FACTORY_ALLOW_LIVE": "1", "FACTORY_CASSETTE": "demo"}
REPLAY = {"FACTORY_AGENT_MODE": "replay", "FACTORY_CASSETTE": "demo"}


class FakeLive:
    """Stands in for a Gemini-backed agent and counts how many times it was called."""

    def __init__(self, *answers):
        self.answers = list(answers) or ["ANSWER"]
        self.calls = []

    def __call__(self, prompt, state):
        self.calls.append((prompt, state))
        return self.answers[min(len(self.calls) - 1, len(self.answers) - 1)]


@pytest.fixture(autouse=True)
def fresh_counter():
    cassette.reset_live_calls()


@pytest.fixture
def root(tmp_path):
    return tmp_path


def wrap(live, environ, root, name="CoderAgent"):
    return cassette.wrap_agent(name, live, environ, root)


# --- the safety switch: nothing reaches Gemini unless it is explicitly allowed --------------


def test_live_calls_are_refused_unless_explicitly_allowed(root):
    live = FakeLive()
    ask = wrap(live, {}, root)  # mode defaults to live, no FACTORY_ALLOW_LIVE

    with pytest.raises(LiveCallsNotAllowed, match="FACTORY_ALLOW_LIVE"):
        ask("prompt", {})

    assert live.calls == []
    assert cassette.live_calls() == 0


def test_recording_is_also_a_live_call_and_needs_the_switch(root):
    live = FakeLive()
    ask = wrap(live, {"FACTORY_AGENT_MODE": "record"}, root)

    with pytest.raises(LiveCallsNotAllowed):
        ask("prompt", {})

    assert live.calls == []


def test_an_allowed_live_call_goes_through_and_is_counted(root):
    live = FakeLive("hello")
    ask = wrap(live, {"FACTORY_ALLOW_LIVE": "1"}, root)

    assert ask("prompt", {"k": "v"}) == "hello"

    assert live.calls == [("prompt", {"k": "v"})]
    assert cassette.live_calls() == 1
    assert not (root / "cassettes").exists()  # plain live mode leaves nothing behind


def test_an_unknown_mode_is_refused(root):
    with pytest.raises(CassetteError, match="mode"):
        wrap(FakeLive(), {"FACTORY_AGENT_MODE": "maybe"}, root)


# --- record, then replay for free ----------------------------------------------------------------


def test_a_recorded_response_is_replayed_without_calling_the_agent_or_needing_the_switch(root):
    record = wrap(FakeLive("THE PLAN"), RECORD, root, "PlannerAgent")
    record("create the plan", {"intake_report": "x"})
    cassette.reset_live_calls()
    live = FakeLive("SHOULD NEVER BE USED")

    answer = wrap(live, REPLAY, root, "PlannerAgent")("create the plan", {"intake_report": "x"})

    assert answer == "THE PLAN"
    assert live.calls == [] and cassette.live_calls() == 0


def test_the_cassette_file_keeps_the_response_but_not_the_prompt(root):
    prompt = "SECRET-LOOKING TEXT " + "x" * 50
    wrap(FakeLive("R"), RECORD, root)(prompt, {"intake_report": "big"})

    saved = json.loads((root / "cassettes" / "demo.json").read_text(encoding="utf-8"))

    call = saved["calls"][0]
    assert call["agent"] == "CoderAgent" and call["response"] == "R"
    assert call["prompt_chars"] == len(prompt) and call["state_keys"] == ["intake_report"]
    assert "SECRET-LOOKING" not in json.dumps(saved)  # only a fingerprint of the prompt is kept


def test_numbers_such_as_timings_do_not_break_the_replay(root):
    wrap(FakeLive("R"), RECORD, root)("verification: 5 passed in 0.31s", {})

    answer = wrap(FakeLive(), REPLAY, root)("verification: 5 passed in 0.19s", {})

    assert answer == "R"  # the run is the same; only the timing changed


def test_a_prompt_that_really_changed_fails_loudly_instead_of_returning_a_wrong_answer(root):
    wrap(FakeLive("R"), RECORD, root)("plan for the waitlist", {})

    with pytest.raises(CassetteMismatch) as error:
        wrap(FakeLive(), REPLAY, root)("plan for the CSV export", {})

    message = str(error.value)
    assert "CoderAgent" in message and "FACTORY_AGENT_MODE=record" in message
    assert "money" in message  # re-recording is a paid call; the message says so


def test_replaying_without_a_cassette_says_so(root):
    with pytest.raises(CassetteError, match="no cassette"):
        wrap(FakeLive(), REPLAY, root)("prompt", {})


def test_different_prompts_of_one_agent_each_get_their_own_response(root):
    record = wrap(FakeLive("first", "second"), RECORD, root)
    record("attempt A", {})
    record("attempt B", {})

    replay = wrap(FakeLive(), REPLAY, root)

    assert replay("attempt B", {}) == "second"
    assert replay("attempt A", {}) == "first"


def test_the_same_prompt_recorded_twice_replays_in_order_and_then_repeats_the_last(root):
    record = wrap(FakeLive("one", "two"), RECORD, root)
    record("same prompt", {})
    record("same prompt", {})

    replay = wrap(FakeLive(), REPLAY, root)

    assert [replay("same prompt", {}) for _ in range(3)] == ["one", "two", "two"]


# --- side effects of the agents' tools -----------------------------------------------------------


@pytest.fixture
def repo(tmp_path, monkeypatch):
    project = tmp_path / "project"
    (project / "docs").mkdir(parents=True)
    (project / "docs" / "REQUIREMENTS.md").write_text("# Requirements\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=project, check=False)
    monkeypatch.setattr(tools, "REPO_ROOT", project)
    tools.drain_logs()
    return project


def test_the_files_a_coder_wrote_are_recreated_on_replay(root, repo):
    def coder(prompt, state):
        tools.write_coder_file("campusflow/waitlist.py", "WAITLIST = True\n")
        return "CODER REPORT"

    wrap(coder, RECORD, root)("implement", {})
    (repo / "campusflow" / "waitlist.py").unlink()  # a fresh checkout: the file is gone

    answer = wrap(FakeLive(), REPLAY, root)("implement", {})

    assert answer == "CODER REPORT"
    assert (repo / "campusflow" / "waitlist.py").read_text(encoding="utf-8") == "WAITLIST = True\n"


def test_replayed_writes_still_obey_the_least_privilege_rules(root, repo):
    def coder(prompt, state):
        tools.write_coder_file("campusflow/ok.py", "X = 1\n")
        return "REPORT"

    wrap(coder, RECORD, root)("implement", {})
    path = root / "cassettes" / "demo.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["calls"][0]["writes"][0]["path"] = "docs/REQUIREMENTS.md"  # a tampered cassette
    path.write_text(json.dumps(saved), encoding="utf-8")

    with pytest.raises(CassetteError, match="write refused"):
        wrap(FakeLive(), REPLAY, root)("implement", {})

    assert (repo / "docs" / "REQUIREMENTS.md").read_text(encoding="utf-8") == "# Requirements\n"


def test_a_replay_cannot_run_an_arbitrary_tool(root, repo):
    wrap(FakeLive("R"), RECORD, root)("implement", {})
    path = root / "cassettes" / "demo.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    foreign_tool = {"tool": "run_baseline_verification", "path": "x", "content": ""}
    saved["calls"][0]["writes"] = [foreign_tool]
    path.write_text(json.dumps(saved), encoding="utf-8")

    with pytest.raises(CassetteError, match="not a write tool"):
        wrap(FakeLive(), REPLAY, root)("implement", {})


def test_the_files_an_agent_read_are_remembered_for_the_context_manifest(root, repo):
    def planner(prompt, state):
        tools.read_scoped_file("docs/REQUIREMENTS.md")
        return "PLAN"

    wrap(planner, RECORD, root, "PlannerAgent")("plan", {})
    tools.drain_logs()  # forget what the live call logged

    wrap(FakeLive(), REPLAY, root, "PlannerAgent")("plan", {})

    reads, _writes = tools.drain_logs()
    assert reads == [{"path": "docs/REQUIREMENTS.md", "chars": len("# Requirements\n")}]
