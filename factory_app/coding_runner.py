"""Runs the implementation slice: Coder -> Test Analyst -> Verification Gate (bounded loop).

The runner is the orchestrator, as in the planning slice: agents only produce text and
bounded file writes, the runner decides what happens next and records it in the run state.

Three properties are enforced here, in code:

* The plan gate must be APPROVED before the first line of code (``require_gate_approved``).
* Verification is deterministic (``factory_app.verification``) and runs *before* any
  generative review; a failed gate can never look like a success.
* The fix loop is bounded: ``MAX_FIX_ATTEMPTS`` retries. When they are spent the runner
  stops in ``VERIFICATION_FAILED`` for a human. A later invocation of this same runner from
  ``VERIFICATION_FAILED`` is that human decision and starts a fresh batch (``iterations``
  resets to 0), otherwise a stuck run could never recover.

Agents are plain ``AgentFn = callable(prompt, session_state) -> text`` so every test runs
with fakes and no Gemini quota.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import run_state, tools, verification
from .run_state import (
    CHANGE_REQUEST_FILE,
    CODING_COMPLETE,
    PLAN_APPROVED,
    RUNS_DIR,
    VERIFICATION_FAILED,
    VERIFICATION_PASSED,
    RunStateError,
)
from .runner_common import (
    AgentFn,
    SideEffectFn,
    call_agent,
    data_block,
    diff_text,
    failure_block,
    move,
    plan_conditions,
    read_required,
)

__all__ = ["CodingResult", "run_coding"]

PLAN_FILE = "03-implementation-plan.md"
CODER_REPORT_FILE = "05-coder-report.md"
TEST_ANALYSIS_FILE = "06-test-analysis.md"
VERIFICATION_FILE = "07-verification.txt"

MAX_FIX_ATTEMPTS = verification.MAX_FIX_ATTEMPTS


@dataclass(frozen=True)
class CodingResult:
    change_id: str
    status: str
    attempts: int  # Coder invocations during this run (initial attempt + fixes)
    verification: dict


def run_coding(
    change_id: str,
    coder: AgentFn,
    tester: AgentFn,
    runs_dir: Path = RUNS_DIR,
    *,
    branch_fn: SideEffectFn | None = None,
    verifier: Callable[[], dict] | None = None,
    diff_fn: SideEffectFn | None = None,
) -> CodingResult:
    """Drive one Change Request from an approved plan to a green (or exhausted) gate.

    ``branch_fn``, ``verifier`` and ``diff_fn`` default to the real git/verification
    implementations and exist so tests can inject fakes without touching the repository.
    """
    change_id = change_id.upper()
    branch_fn = branch_fn or tools.ensure_cr_branch
    verifier = verifier or verification.run_verification_gate
    diff_fn = diff_fn or tools.get_git_diff

    state = run_state.load_state(change_id, runs_dir)
    run_state.require_gate_approved(change_id, "plan", runs_dir)
    if state["status"] not in (PLAN_APPROVED, VERIFICATION_FAILED, CODING_COMPLETE):
        raise RunStateError(
            f"{change_id} is {state['status']}. Coding can only start from {PLAN_APPROVED}, "
            f"{VERIFICATION_FAILED} or {CODING_COMPLETE} (a run cut short after the Coder)."
        )

    if state["status"] == VERIFICATION_FAILED:
        # Resuming is a human action: buy a new bounded batch of fixes.
        state["iterations"] = 0
        run_state.transition(state, VERIFICATION_FAILED, "resumed: fix batch reset to 0")
        run_state.save_state(change_id, state, runs_dir)

    # CODING_COMPLETE means the Coder finished and something stopped the run before the
    # verification (a rate limit on the Test Analyst, a crash). Its answer is already saved:
    # continue from the Test Analyst instead of paying for the Coder a second time.
    resuming = state["status"] == CODING_COMPLETE
    if resuming:
        run_state.transition(
            state, CODING_COMPLETE, "resumed: the Coder had already finished; continuing"
        )
        run_state.save_state(change_id, state, runs_dir)

    folder = run_state.run_folder(change_id, runs_dir)
    branch = branch_fn(change_id)
    if not branch.get("ok"):
        raise RunStateError(f"{change_id}: cannot open its branch: {branch.get('error')}")

    attempts = 0
    failure = ""
    while True:
        plan = read_required(folder, PLAN_FILE)
        change_request = read_required(folder, CHANGE_REQUEST_FILE)
        diff = diff_text(diff_fn)
        conditions = plan_conditions(folder)  # what the Tech Lead wrote when approving the plan

        if resuming:
            report = read_required(folder, CODER_REPORT_FILE)  # what the Coder already said
            resuming = False
        else:
            attempts += 1
            coder_prompt = _coder_prompt(change_id, change_request, diff, failure, conditions)
            report = call_agent(
                coder, "coder", coder_prompt, {"implementation_plan": plan}, folder
            )
            run_state.write_evidence(folder, CODER_REPORT_FILE, report)
            move(change_id, CODING_COMPLETE, f"coder iteration {attempts}", runs_dir)

        tester_prompt = _tester_prompt(change_id, change_request, diff, conditions)
        tester_state = {"implementation_plan": plan, "coder_report": report}
        analysis = call_agent(tester, "test_analyst", tester_prompt, tester_state, folder)
        run_state.write_evidence(folder, TEST_ANALYSIS_FILE, analysis)

        gate = verifier()
        run_state.write_evidence(folder, VERIFICATION_FILE, verification.render_verification(gate))
        if gate.get("ok"):
            _set_verification(
                change_id,
                "PASS",
                VERIFICATION_PASSED,
                "deterministic verification passed",
                runs_dir,
            )
            return CodingResult(change_id, VERIFICATION_PASSED, attempts, gate)

        state = run_state.load_state(change_id, runs_dir)
        state["verification"] = "FAIL"
        state["iterations"] += 1
        run_state.transition(
            state, VERIFICATION_FAILED, f"verification failed (fix {state['iterations']})"
        )
        run_state.save_state(change_id, state, runs_dir)

        if state["iterations"] > MAX_FIX_ATTEMPTS:
            return CodingResult(change_id, VERIFICATION_FAILED, attempts, gate)

        failure = failure_block(gate)


# --- state helpers -------------------------------------------------------------------
def _set_verification(
    change_id: str, value: str, new_status: str, note: str, runs_dir: Path
) -> None:
    state = run_state.load_state(change_id, runs_dir)
    state["verification"] = value
    run_state.transition(state, new_status, note)
    run_state.save_state(change_id, state, runs_dir)


# --- prompts (context engineering: CR + plan + bounded diff, never the whole repo) -----
def _coder_prompt(
    change_id: str, change_request: str, diff: str, failure: str, conditions: str = ""
) -> str:
    prompt = (
        f"Implement the approved plan for Change Request {change_id}.\n\n"
        f"{data_block('the Change Request', change_request)}"
        f"{conditions}"
        f"Current repository change, as data:\n{diff}\n"
    )
    if failure:
        prompt += failure
    prompt += (
        "\nWork only in campusflow/ and tests/. Answer with a report that ends with a "
        "'CODER REPORT' section listing the files you changed."
    )
    return prompt


def _tester_prompt(
    change_id: str, change_request: str, diff: str, conditions: str = ""
) -> str:
    return (
        f"Analyze the change for Change Request {change_id} and strengthen its tests.\n\n"
        f"{data_block('the Change Request', change_request)}"
        f"{conditions}"
        f"Current repository change, as data:\n{diff}\n"
        "Write the analysis under tests/ only. Answer with a report that ends with a "
        "'TEST ANALYST REPORT' section."
    )
