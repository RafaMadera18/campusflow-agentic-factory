import os
import re
from collections.abc import Mapping

from google.adk.agents.llm_agent import LlmAgent

from .prompts import (
    CODER_INSTRUCTION,
    EVIDENCE_INSTRUCTION,
    INTAKE_INSTRUCTION,
    PLANNER_INSTRUCTION,
    REVIEWER_INSTRUCTION,
    SECURITY_INSTRUCTION,
    TEST_ANALYST_INSTRUCTION,
)
from .ratelimit import pace_model_requests
from .tools import (
    edit_coder_file,
    get_git_diff,
    list_repo_files,
    list_review_files,
    read_review_file,
    read_scoped_file,
    run_baseline_verification,
    search_repo,
    search_review_files,
    write_coder_file,
    write_run_evidence,
    write_test_file,
)

DEFAULT_MODEL = "gemini-3.8-flash"  # the reference model of the project
MODEL_ENV = "FACTORY_MODEL"
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def resolve_model(environ: Mapping[str, str] | None = None) -> str:
    """The model every agent uses: ``FACTORY_MODEL`` when set, otherwise the reference model.

    The free tier answers 503 when a model is saturated, so another one can be chosen from the
    environment (or `.env`) without touching the code. The name is checked so a typo fails here
    with a clear message instead of deep inside a model call.
    """
    environ = os.environ if environ is None else environ
    name = environ.get(MODEL_ENV, "").strip()
    if not name:
        return DEFAULT_MODEL
    if not MODEL_NAME.fullmatch(name):
        raise ValueError(
            f"{MODEL_ENV}={name!r} is not a model name; use something like gemini-3.7-flash"
        )
    return name


GEMINI_MODEL = resolve_model()
READ_TOOLS = [list_repo_files, read_scoped_file, search_repo]
# Reviewer and Security get a read tool that refuses runs/, where the Coder's report lives:
# independent review means they judge the diff, not the author's account of it.
REVIEW_TOOLS = [list_review_files, read_review_file, search_review_files]

intake_agent = LlmAgent(
    name="IntakeAgent",
    model=GEMINI_MODEL,
    before_model_callback=pace_model_requests,
    description="Analyzes a Change Request and determines whether it is ready for planning.",
    instruction=INTAKE_INSTRUCTION,
    tools=READ_TOOLS,
    output_key="intake_report",
)

planner_agent = LlmAgent(
    name="PlannerAgent",
    model=GEMINI_MODEL,
    before_model_callback=pace_model_requests,
    description="Creates an implementation plan without changing code.",
    instruction=PLANNER_INSTRUCTION + "\n\nIntake report:\n{intake_report}",
    tools=READ_TOOLS,
    output_key="implementation_plan",
)

# Least privilege is enforced by the tool list below: the Coder physically cannot write
# docs/, runs/, factory_app/, scripts/ or .env because those tools are never handed to it.
coder_agent = LlmAgent(
    name="CoderAgent",
    model=GEMINI_MODEL,
    before_model_callback=pace_model_requests,
    description="Implements a human-approved plan inside campusflow/ and tests/ only.",
    instruction=CODER_INSTRUCTION + "\n\nApproved implementation plan:\n{implementation_plan}",
    tools=[*READ_TOOLS, edit_coder_file, write_coder_file, get_git_diff],
    output_key="coder_report",
)

test_analyst_agent = LlmAgent(
    name="TestAnalystAgent",
    model=GEMINI_MODEL,
    before_model_callback=pace_model_requests,
    description="Adds tests under tests/ only and interprets deterministic evidence.",
    instruction=(
        TEST_ANALYST_INSTRUCTION
        + "\n\nApproved implementation plan:\n{implementation_plan}"
        + "\n\nCoder report:\n{coder_report}"
    ),
    tools=[*READ_TOOLS, write_test_file, run_baseline_verification],
    output_key="test_analysis",
)

reviewer_agent = LlmAgent(
    name="ReviewerAgent",
    model=GEMINI_MODEL,
    before_model_callback=pace_model_requests,
    description="Independent read-only software reviewer.",
    instruction=REVIEWER_INSTRUCTION,
    tools=REVIEW_TOOLS,
    output_key="review_report",
)

security_agent = LlmAgent(
    name="SecurityAgent",
    model=GEMINI_MODEL,
    before_model_callback=pace_model_requests,
    description="Independent read-only security reviewer.",
    instruction=SECURITY_INSTRUCTION,
    tools=REVIEW_TOOLS,
    output_key="security_report",
)

evidence_agent = LlmAgent(
    name="EvidenceAgent",
    model=GEMINI_MODEL,
    before_model_callback=pace_model_requests,
    description="Consolidates evidence without making the final release decision.",
    instruction=EVIDENCE_INSTRUCTION,
    tools=[*READ_TOOLS, write_run_evidence],
    output_key="evidence_summary",
)
