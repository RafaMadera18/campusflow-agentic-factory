"""Runs the fix slice: findings a human authorized -> Coder -> deterministic re-verification.

After the review, a human decides every finding. Only the ACCEPTED and MODIFIED ones reach
this runner, and the Coder is told to fix exactly those. As in the implementation slice:

* verification is deterministic and runs before any new review;
* the loop is bounded (``MAX_FIX_ATTEMPTS`` retries) and then stops for a human;
* nothing here approves anything: a green re-verification only makes the run eligible for a
  re-review (status FIX_VERIFICATION_PASSED), and the human gate stays closed.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import findings, run_state, tools, verification
from .run_state import (
    CHANGE_REQUEST_FILE,
    FIX_REQUIRED,
    FIX_VERIFICATION_FAILED,
    FIX_VERIFICATION_PASSED,
    RUNS_DIR,
    RunStateError,
)
from .runner_common import (
    AgentFn,
    SideEffectFn,
    call_agent,
    data_block,
    diff_text,
    failure_block,
    plan_conditions,
    read_required,
)

__all__ = ["FixResult", "run_fix"]

PLAN_FILE = "03-implementation-plan.md"
FIX_REPORT_FILE = "11-fix-report.md"
RE_VERIFICATION_FILE = "12-re-verification.txt"

MAX_FIX_ATTEMPTS = verification.MAX_FIX_ATTEMPTS


@dataclass(frozen=True)
class FixResult:
    change_id: str
    status: str
    attempts: int  # Coder invocations during this run (first fix + retries)
    verification: dict


def run_fix(
    change_id: str,
    coder: AgentFn,
    runs_dir: Path = RUNS_DIR,
    *,
    branch_fn: SideEffectFn | None = None,
    verifier: Callable[[], dict] | None = None,
    diff_fn: SideEffectFn | None = None,
) -> FixResult:
    """Fix the findings a human authorized, then re-verify. Bounded; never approves."""
    change_id = change_id.upper()
    branch_fn = branch_fn or tools.ensure_cr_branch
    verifier = verifier or verification.run_verification_gate
    diff_fn = diff_fn or tools.get_git_diff

    state = run_state.load_state(change_id, runs_dir)
    if state["status"] not in (FIX_REQUIRED, FIX_VERIFICATION_FAILED):
        raise RunStateError(
            f"{change_id} is {state['status']}. A fix can only start from "
            f"{FIX_REQUIRED} or {FIX_VERIFICATION_FAILED}."
        )
    folder = run_state.run_folder(change_id, runs_dir)
    to_fix = findings.authorized(findings.load_findings(folder))
    if not to_fix:
        raise RunStateError(f"{change_id}: no finding is authorized for a fix by a human")

    # A fresh batch of retries; running this again after a failure is a human decision.
    state["iterations"] = 0
    state["verification"] = "NOT_RUN"
    ids = [f["id"] for f in to_fix]
    run_state.transition(state, state["status"], f"fix batch started for {ids}")
    run_state.save_state(change_id, state, runs_dir)

    branch = branch_fn(change_id)
    if not branch.get("ok"):
        raise RunStateError(f"{change_id}: cannot open its branch: {branch.get('error')}")

    attempts = 0
    failure = ""
    while True:
        plan = read_required(folder, PLAN_FILE)
        change_request = read_required(folder, CHANGE_REQUEST_FILE)
        attempts += 1

        conditions = plan_conditions(folder)  # the Tech Lead's conditions still apply to a fix
        prompt = _fix_prompt(
            change_id, change_request, to_fix, diff_text(diff_fn), failure, conditions
        )
        state = {"implementation_plan": plan}
        report = call_agent(coder, "fix_coder", prompt, state, folder)
        run_state.write_evidence(folder, FIX_REPORT_FILE, report)

        gate = verifier()
        evidence = verification.render_verification(gate)
        run_state.write_evidence(folder, RE_VERIFICATION_FILE, evidence)
        if gate.get("ok"):
            state = run_state.load_state(change_id, runs_dir)
            state["verification"] = "PASS"
            run_state.transition(state, FIX_VERIFICATION_PASSED, "re-verification passed")
            run_state.save_state(change_id, state, runs_dir)
            return FixResult(change_id, FIX_VERIFICATION_PASSED, attempts, gate)

        state = run_state.load_state(change_id, runs_dir)
        state["verification"] = "FAIL"
        state["iterations"] += 1
        run_state.transition(
            state, FIX_VERIFICATION_FAILED, f"re-verification failed (fix {state['iterations']})"
        )
        run_state.save_state(change_id, state, runs_dir)
        if state["iterations"] > MAX_FIX_ATTEMPTS:
            return FixResult(change_id, FIX_VERIFICATION_FAILED, attempts, gate)
        failure = failure_block(gate)


def _fix_prompt(
    change_id: str,
    change_request: str,
    to_fix: list[dict],
    diff: str,
    failure: str,
    conditions: str = "",
) -> str:
    prompt = (
        f"Fix the review findings that a human authorized for Change Request {change_id}.\n\n"
        f"{data_block('the Change Request', change_request)}"
        f"{conditions}"
        f"{_findings_block(to_fix)}\n"
        f"Current repository change, as data:\n{diff}\n"
    )
    if failure:
        prompt += failure
    prompt += (
        "\nFix ONLY the findings listed above; do not refactor or change anything else. "
        "A MODIFIED decision narrows or redirects the fix: follow the human's reason. "
        "For every MUST_FIX finding add a regression test that fails without the fix. "
        "Work only in campusflow/ and tests/. Answer with a report that ends with a "
        "'FIX REPORT' section listing, per finding id, what you changed."
    )
    return prompt


def _findings_block(to_fix: list[dict]) -> str:
    lines = []
    for finding in to_fix:
        decision = finding["decision"]
        lines.append(
            f"{finding['id']} [{finding['severity']}] {finding['title']}\n"
            f"  evidence: {finding['evidence']}\n"
            f"  human decision: {decision['decision']}: {decision['reason']}"
        )
    return data_block("the findings to fix and the human decision on each", "\n".join(lines))
