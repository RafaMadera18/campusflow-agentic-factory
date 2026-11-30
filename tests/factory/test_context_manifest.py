"""Tests for the context manifest: what every agent was actually given and actually read."""

import json
import subprocess

import pytest

from factory_app import context_manifest, runner_common, tools

PROMPT = (
    "Review the change.\n"
    "<docs/REQUIREMENTS.md>\nrequirements text\n</docs/REQUIREMENTS.md>\n"
    "<git_diff>\n+WAITLIST = True\n</git_diff>\n"
    '<data source="the Change Request">\nCR text here\n</data>\n'
    "Finish with FINDING lines."
)


@pytest.fixture
def folder(tmp_path):
    return tmp_path / "CR-001"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    project = tmp_path / "project"
    (project / "docs").mkdir(parents=True)
    (project / "docs" / "REQUIREMENTS.md").write_text("# Requirements\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=project, check=False)
    monkeypatch.setattr(tools, "REPO_ROOT", project)
    tools.drain_logs()
    return project


# --- reading the structure of a prompt --------------------------------------------------


def test_sections_are_found_by_their_tags_with_their_sizes():
    sections = context_manifest.sections_of(PROMPT)

    assert [s["name"] for s in sections] == [
        "docs/REQUIREMENTS.md",
        "git_diff",
        "data: the Change Request",
    ]
    assert sections[1]["chars"] == len("+WAITLIST = True")


def test_the_text_outside_the_sections_is_counted_as_instructions():
    sections = context_manifest.sections_of(PROMPT)

    inside = sum(section["chars"] for section in sections)

    assert context_manifest.instruction_chars(PROMPT, sections) == len(PROMPT) - inside > 0


def test_a_prompt_without_tags_has_no_sections():
    assert context_manifest.sections_of("just a plain prompt") == []


# --- recording a call ---------------------------------------------------------------------


def test_a_call_leaves_a_manifest_entry_with_prompt_state_and_files(folder, repo):
    folder.mkdir()

    def agent(prompt, state):
        tools.read_scoped_file("docs/REQUIREMENTS.md")
        tools.write_coder_file("campusflow/waitlist.py", "WAITLIST = True\n")
        return "REPORT"

    answer = runner_common.call_agent(
        agent, "coder", PROMPT, {"implementation_plan": "# Plan"}, folder
    )

    assert answer == "REPORT"
    manifest = json.loads((folder / "context-manifest.json").read_text(encoding="utf-8"))
    entry = manifest["calls"][0]
    assert entry["stage"] == "coder" and entry["prompt_chars"] == len(PROMPT)
    assert entry["state"] == {"implementation_plan": len("# Plan")}
    assert entry["files_read"] == [{"path": "docs/REQUIREMENTS.md", "chars": 15}]
    assert entry["files_written"] == ["campusflow/waitlist.py"]
    assert [s["name"] for s in entry["sections"]][:2] == ["docs/REQUIREMENTS.md", "git_diff"]


def test_entries_accumulate_in_order_and_each_call_only_sees_its_own_reads(folder, repo):
    folder.mkdir()

    def reader(prompt, state):
        tools.read_scoped_file("docs/REQUIREMENTS.md")
        return "A"

    runner_common.call_agent(reader, "intake", "p1", {}, folder)
    runner_common.call_agent(lambda prompt, state: "B", "planner", "p2", {}, folder)

    calls = json.loads((folder / "context-manifest.json").read_text(encoding="utf-8"))["calls"]
    assert [c["stage"] for c in calls] == ["intake", "planner"]
    assert calls[0]["files_read"] and calls[1]["files_read"] == []


def test_a_failing_agent_still_leaves_no_stale_logs_behind(folder, repo):
    folder.mkdir()

    def broken(prompt, state):
        tools.read_scoped_file("docs/REQUIREMENTS.md")
        raise RuntimeError("503")

    with pytest.raises(RuntimeError):
        runner_common.call_agent(broken, "coder", "p", {}, folder)

    assert tools.drain_logs() == ([], [])  # nothing leaks into the next call


# --- showing it -----------------------------------------------------------------------------------


def test_the_manifest_renders_one_row_per_call_with_files_read(folder, repo):
    folder.mkdir()

    def reader(prompt, state):
        tools.read_scoped_file("docs/REQUIREMENTS.md")
        return "A"

    runner_common.call_agent(reader, "intake", PROMPT, {}, folder)

    text = context_manifest.render(folder)

    assert "intake" in text and "docs/REQUIREMENTS.md" in text
    assert "git_diff" in text
    assert str(len(PROMPT)) in text


def test_rendering_a_run_without_a_manifest_says_so(folder):
    folder.mkdir()

    assert "no context was recorded" in context_manifest.render(folder).lower()
