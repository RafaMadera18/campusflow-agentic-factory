"""Tests for the Coder's targeted edit tool: replace one exact fragment instead of rewriting a
whole file. A small model that must re-emit a whole file drops code and invents imports; a
targeted edit cannot touch anything it did not name."""

import json
import subprocess

import pytest

from factory_app import cassette, prompts, tools

SERVICE = '''from .errors import CapacityReachedError


class CampusFlowService:
    def create_event(self, title):
        return title

    def list_events(self):
        return []

    def register(self, event_id):
        if self.full:
            raise CapacityReachedError("full")
        return event_id
'''


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / "campusflow").mkdir(parents=True)
    (root / "campusflow" / "service.py").write_text(SERVICE, encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs" / "REQUIREMENTS.md").write_text("# Requirements\n", encoding="utf-8")
    (root / "tests").mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=False)
    monkeypatch.setattr(tools, "REPO_ROOT", root)
    tools.drain_logs()
    return root


def read(repo, name="campusflow/service.py"):
    return (repo / name).read_text(encoding="utf-8")


# --- what an edit does -------------------------------------


def test_an_edit_replaces_one_fragment_and_keeps_everything_else(repo):
    outcome = tools.edit_coder_file(
        "campusflow/service.py",
        'raise CapacityReachedError("full")',
        'raise CapacityReachedError("event is full")',
    )

    assert outcome == {"ok": True, "path": "campusflow/service.py"}
    after = read(repo)
    assert 'raise CapacityReachedError("event is full")' in after
    assert after.replace("event is full", "full") == SERVICE  # nothing else moved
    assert "def list_events" in after  # the method a rewrite would have lost is still there


def test_an_edit_can_add_code_around_an_anchor(repo):
    tools.edit_coder_file(
        "campusflow/service.py",
        "    def register(self, event_id):\n",
        "    def register(self, event_id):\n        self.check(event_id)\n",
    )

    assert "self.check(event_id)" in read(repo)
    assert "def create_event" in read(repo)


# --- what it refuses -------------------------------------


def test_text_that_is_not_in_the_file_is_refused_with_a_hint(repo):
    outcome = tools.edit_coder_file("campusflow/service.py", "def nothing_like_this", "x")

    assert outcome["ok"] is False
    assert "not found" in outcome["error"] and "read_scoped_file" in outcome["error"]
    assert read(repo) == SERVICE


def test_text_that_appears_twice_is_refused_so_the_edit_is_never_ambiguous(repo):
    outcome = tools.edit_coder_file("campusflow/service.py", "    def ", "    async def ")

    assert outcome["ok"] is False and "3 times" in outcome["error"]
    assert read(repo) == SERVICE


def test_an_empty_anchor_is_refused(repo):
    assert tools.edit_coder_file("campusflow/service.py", "", "x")["ok"] is False
    assert read(repo) == SERVICE


def test_editing_a_file_that_does_not_exist_is_refused(repo):
    outcome = tools.edit_coder_file("campusflow/missing.py", "a", "b")

    assert outcome["ok"] is False and "does not exist" in outcome["error"]
    assert not (repo / "campusflow" / "missing.py").exists()


@pytest.mark.parametrize(
    "path",
    [
        "docs/REQUIREMENTS.md",  # outside the Coder's roots, and not python
        "docs/hack.py",
        "campusflow/../docs/REQUIREMENTS.md",
        "campusflow/notes.md",
        "../outside.py",
        "/etc/passwd",
        "",
    ],
)
def test_the_edit_tool_obeys_the_same_least_privilege_rules_as_writing(repo, path):
    before = read(repo, "docs/REQUIREMENTS.md")

    outcome = tools.edit_coder_file(path, "Requirements", "Hacked")

    assert outcome["ok"] is False
    assert read(repo, "docs/REQUIREMENTS.md") == before


def test_non_text_arguments_are_refused_instead_of_crashing(repo):
    assert tools.edit_coder_file("campusflow/service.py", None, "x")["ok"] is False
    assert tools.edit_coder_file("campusflow/service.py", "a", None)["ok"] is False


# --- evidence and replay -------------------------------------


def test_an_edit_is_logged_as_the_resulting_file_so_it_can_be_replayed(repo):
    tools.edit_coder_file("campusflow/service.py", "return title", "return title.strip()")

    _reads, writes = tools.drain_logs()

    assert len(writes) == 1
    assert writes[0]["tool"] == "write_coder_file" and writes[0]["path"] == "campusflow/service.py"
    content = writes[0]["content"]
    assert "return title.strip()" in content and "def list_events" in content


def test_a_refused_edit_leaves_no_trace_in_the_log(repo):
    tools.edit_coder_file("campusflow/service.py", "not there", "x")

    assert tools.drain_logs() == ([], [])


def test_a_recorded_edit_is_recreated_on_replay(tmp_path, repo):
    def coder(prompt, state):
        tools.edit_coder_file("campusflow/service.py", "return title", "return title.strip()")
        return "CODER REPORT"

    record = {"FACTORY_AGENT_MODE": "record", "FACTORY_ALLOW_LIVE": "1", "FACTORY_CASSETTE": "edit"}
    cassette.wrap_agent("CoderAgent", coder, record, tmp_path)("implement", {})
    saved = json.loads((tmp_path / "cassettes" / "edit.json").read_text(encoding="utf-8"))
    (repo / "campusflow" / "service.py").write_text(SERVICE, encoding="utf-8")  # a fresh checkout

    replay = {"FACTORY_AGENT_MODE": "replay", "FACTORY_CASSETTE": "edit"}
    cassette.reset_live_calls()
    cassette.wrap_agent("CoderAgent", lambda p, s: "NEVER", replay, tmp_path)("implement", {})

    assert "return title.strip()" in read(repo)
    assert saved["calls"][0]["writes"][0]["tool"] == "write_coder_file"


# --- who may use it, and what the Coder is told -------------------------------------


def test_the_coder_is_told_to_prefer_small_edits_and_not_to_invent_modules():
    instruction = prompts.CODER_INSTRUCTION

    assert "edit_coder_file" in instruction
    assert "Never rewrite a whole existing file" in instruction
    assert "only import" in instruction and "exists" in instruction
    assert "Never remove existing code" in instruction
