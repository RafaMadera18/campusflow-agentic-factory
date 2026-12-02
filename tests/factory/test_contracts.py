from pathlib import Path

from factory_app import agents

ROOT = Path(__file__).resolve().parents[2]

CODER_ALLOWED = {
    "list_repo_files",
    "read_scoped_file",
    "search_repo",  # read-only text search, same roots as reading
    "write_coder_file",
    "edit_coder_file",
    "get_git_diff",
}
TESTER_ALLOWED = {
    "list_repo_files",
    "read_scoped_file",
    "search_repo",
    "write_test_file",
    "run_baseline_verification",
}


REVIEWER_ALLOWED = {"list_review_files", "read_review_file", "search_review_files"}


def _tool_names(agent):
    return {tool.__name__ for tool in agent.tools}


def test_required_repository_contract_files_exist():
    required = [
        "AGENTS.md",
        "docs/REQUIREMENTS.md",
        "docs/SPEC.md",
        "docs/ARCHITECTURE.md",
        "docs/REPO_MAP.md",
        "factory_app/agent.py",
        "factory_app/agents.py",
        "factory_app/tools.py",
    ]
    missing = [path for path in required if not (ROOT / path).is_file()]
    assert not missing, f"Missing contract files: {missing}"


def test_change_requests_exist():
    assert len(list((ROOT / "change_requests").glob("CR-*.md"))) >= 5


def test_env_is_gitignored():
    assert ".env" in (ROOT / ".gitignore").read_text(encoding="utf-8")


def test_coder_and_tester_have_exactly_the_tools_of_their_contract():
    assert _tool_names(agents.coder_agent) == CODER_ALLOWED
    assert _tool_names(agents.test_analyst_agent) == TESTER_ALLOWED


def test_reviewer_and_security_are_read_only_and_cannot_read_run_evidence():
    # Independence in code: they get the review tools, which refuse runs/ (the Coder's report).
    for agent in (agents.reviewer_agent, agents.security_agent):
        assert _tool_names(agent) == REVIEWER_ALLOWED
        assert not any(name.startswith("write") for name in _tool_names(agent))


def test_planning_agents_cannot_write_anything():
    for agent in (agents.intake_agent, agents.planner_agent):
        assert not any(name.startswith("write") for name in _tool_names(agent))


def test_review_agents_are_told_the_finding_format_the_factory_reads():
    from factory_app import prompts

    for instruction, finding_id in (
        (prompts.REVIEWER_INSTRUCTION, "RF-01"),
        (prompts.SECURITY_INSTRUCTION, "SEC-01"),
    ):
        assert f"FINDING | {finding_id} | MUST_FIX" in instruction
        assert "FINDINGS: NONE" in instruction and "RECHECK" in instruction


def test_the_coder_is_told_to_cite_acceptance_criteria_in_test_names():
    from factory_app import prompts

    assert "test_ac_cr001_2" in prompts.CODER_INSTRUCTION
    assert "acceptance criterion id" in prompts.TEST_ANALYST_INSTRUCTION
