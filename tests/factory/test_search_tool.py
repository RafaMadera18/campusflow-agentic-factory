"""Tests for the read-only search tool: find where something is without reading whole files.

The project asks the agents to discover and select context (REPO_MAP / search) instead of
receiving the repository. Listing and reading were there; a content search was not, so an agent
had to open files to find a function. The search obeys the same roots as reading: the reviewers
cannot search ``runs/``, nothing hidden is searched, and results are short."""

import pytest

from factory_app import agents, tools


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    files = {
        "campusflow/service.py": (
            "class CampusFlowService:\n    def register(self, event_id):\n        return event_id\n"
        ),
        "campusflow/api.py": "from .service import CampusFlowService\n# register route\n",
        "tests/test_service.py": "def test_register():\n    assert True\n",
        "docs/SPEC.md": "Registration rules: register once.\n",
        "runs/CR-001/05-coder-report.md": "I changed register to hide a bug.\n",
        ".env": "GOOGLE_API_KEY=register-secret-value\n",
        "campusflow/logo.png": "register",
    }
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(tools, "REPO_ROOT", root)
    tools.drain_logs()
    return root


def paths(result):
    return {match["path"] for match in result["matches"]}


# --- what it finds ---------------------------------------------------------------------------


def test_it_finds_where_a_name_appears_with_file_line_and_text(repo):
    result = tools.search_repo("def register")

    assert result["ok"] is True
    first = result["matches"][0]
    assert first["path"] == "campusflow/service.py" and first["line"] == 2
    assert "def register(self, event_id)" in first["text"]


def test_the_search_ignores_case(repo):
    assert "campusflow/service.py" in paths(tools.search_repo("CAMPUSFLOWSERVICE"))


def test_a_prefix_narrows_the_search(repo):
    result = tools.search_repo("register", prefix="tests")

    assert paths(result) == {"tests/test_service.py"}


def test_nothing_found_is_an_empty_list_not_an_error(repo):
    assert tools.search_repo("nothing_like_this") == {"ok": True, "matches": [], "truncated": False}


# --- what it never reaches -------------------------------------------------------------------


def test_hidden_files_and_binary_files_are_never_searched(repo):
    found = paths(tools.search_repo("register"))

    assert ".env" not in found and "campusflow/logo.png" not in found
    assert "secret-value" not in str(tools.search_repo("register-secret"))


def test_the_planning_and_coding_agents_can_search_runs_like_they_can_read_it(repo):
    assert "runs/CR-001/05-coder-report.md" in paths(tools.search_repo("hide a bug"))


def test_the_reviewers_cannot_search_what_the_coder_wrote_about_itself(repo):
    result = tools.search_review_files("hide a bug")

    assert result["ok"] is True and result["matches"] == []
    refused = tools.search_review_files("register", prefix="runs")
    assert refused["ok"] is False and "not allowed" in refused["error"]


def test_a_prefix_cannot_escape_the_repository_or_the_allowed_roots(repo):
    for prefix in ("../", "/etc", "..\..", ".git", "outside"):
        assert tools.search_repo("register", prefix=prefix)["ok"] is False


# --- it stays short --------------------------------------------------------------------------


def test_a_query_that_is_too_short_is_refused(repo):
    result = tools.search_repo("a")

    assert result["ok"] is False and "at least" in result["error"]


def test_the_results_are_capped_and_say_so(repo):
    (repo / "campusflow" / "many.py").write_text(
        "\n".join(f"register_{n} = {n}" for n in range(200)), encoding="utf-8"
    )

    result = tools.search_repo("register_")

    assert len(result["matches"]) == tools.SEARCH_MAX_MATCHES and result["truncated"] is True


def test_a_long_line_is_cut(repo):
    (repo / "campusflow" / "long.py").write_text("x = 'register' + '" + "y" * 1000 + "'\n")

    result = tools.search_repo("register' +")

    assert len(result["matches"][0]["text"]) <= tools.SEARCH_SNIPPET_CHARS


# --- it is recorded like any other read ---------------------------------------------------------


def test_the_files_that_matched_are_logged_for_the_context_manifest(repo):
    tools.search_repo("register")

    reads, writes = tools.drain_logs()

    assert {entry["path"] for entry in reads} >= {"campusflow/service.py", "tests/test_service.py"}
    assert writes == []


# --- who has it -------------------------------------------------------------------------------


def names(agent):
    return {getattr(tool, "__name__", str(tool)) for tool in agent.tools}


def test_every_agent_that_reads_can_search_and_the_reviewers_only_their_own_roots():
    assert "search_repo" in names(agents.intake_agent)
    assert "search_repo" in names(agents.planner_agent)
    assert "search_repo" in names(agents.coder_agent)
    for reviewer in (agents.reviewer_agent, agents.security_agent):
        assert "search_review_files" in names(reviewer)
        assert "search_repo" not in names(reviewer)
