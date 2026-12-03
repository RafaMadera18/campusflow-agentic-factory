"""A person corrects the code of a stuck run, and the factory records it and verifies it.

When the Verification Gate stays red after the Coder spent its retries, the person had two moves:
guide the agents again (``amend_plan``) or edit the code by hand, which left the run marked as
failed with no way to continue and no trace of who changed what. This is the second move done
properly: the person edits ``campusflow/`` or ``tests/`` in the working tree, then records the
correction here. The factory

* writes it in ``05b-human-fixes.json`` (and its ``.md``): who, role, why, which files and a
  digest of the change, plus what the verification said;
* runs the same deterministic Verification Gate as for the Coder (pytest, ruff, the
  weakened-tests guard), so a human cannot skip it either; and
* moves the run on only if that gate is green.

No model is called. The reviewers still judge the diff and never read this evidence.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import run_state, tools, verification
from .run_state import (
    CODING_COMPLETE,
    FIX_VERIFICATION_FAILED,
    FIX_VERIFICATION_PASSED,
    RUNS_DIR,
    VERIFICATION_FAILED,
    VERIFICATION_PASSED,
    RunStateError,
)

__all__ = ["HUMAN_FIX_FILE", "HumanFixResult", "run_human_fix"]

HUMAN_FIX_FILE = "05b-human-fixes.json"
HUMAN_FIX_ROLES = ("tech_lead", "reviewer")  # the people who answer for the code of a run
# stuck status -> (evidence file the verification goes to, status when it passes).
# CODING_COMPLETE is a run cut short after the Coder and before its verification (a rate limit,
# a lost connection, a process stopped): the same gate decides, with the person's edit in the tree.
STUCK = {
    VERIFICATION_FAILED: ("07-verification.txt", VERIFICATION_PASSED),
    CODING_COMPLETE: ("07-verification.txt", VERIFICATION_PASSED),
    FIX_VERIFICATION_FAILED: ("12-re-verification.txt", FIX_VERIFICATION_PASSED),
}


@dataclass(frozen=True)
class HumanFixResult:
    change_id: str
    status: str
    files: list[str]
    gate: dict


def run_human_fix(
    change_id: str,
    reason: str,
    *,
    decided_by: str,
    role: str,
    runs_dir: Path = RUNS_DIR,
    verifier: Callable[[], dict] | None = None,
    diff_fn: Callable[[], dict] | None = None,
) -> HumanFixResult:
    """Record a correction made by hand to a stuck run and verify it."""
    change_id = change_id.upper()
    verifier = verifier or verification.run_verification_gate
    diff_fn = diff_fn or tools.get_git_diff
    if role not in HUMAN_FIX_ROLES:
        raise run_state.GateError(
            f"a correction cannot be recorded by role {role!r}; allowed: {list(HUMAN_FIX_ROLES)}"
        )
    if not reason.strip():
        raise run_state.GateError("A human correction needs a reason")
    if not decided_by.strip():
        raise run_state.GateError("decided_by (the person who corrected the code) is required")

    state = run_state.load_state(change_id, runs_dir)
    if state["status"] not in STUCK:
        raise RunStateError(
            f"{change_id} is {state['status']}. A correction by hand is for a stuck run: "
            f"{', '.join(STUCK)}."
        )
    run_state.require_gate_approved(change_id, "plan", runs_dir)

    change = diff_fn()
    if not change.get("ok"):
        raise RunStateError(f"{change_id}: cannot read the change: {change.get('error')}")
    files = changed_files(change.get("status", ""))
    if not files:
        raise RunStateError(
            f"{change_id}: nothing to record: campusflow/ and tests/ have no changes"
        )

    evidence_file, passed_status = STUCK[state["status"]]
    gate = verifier()
    folder = run_state.run_folder(change_id, runs_dir)
    run_state.write_evidence(folder, evidence_file, verification.render_verification(gate))

    passed = bool(gate.get("ok"))
    run_state._append_to_log(
        folder,
        HUMAN_FIX_FILE,
        {
            "change_id": state["change_id"],
            "gate": "verification",
            "kind": "human_fix",
            "reason": reason.strip(),
            "decided_by": decided_by.strip(),
            "role": role,
            "recorded_at": run_state._now(),
            "files": files,
            "diff_sha256": hashlib.sha256(change.get("diff", "").encode("utf-8")).hexdigest(),
            "verification": "PASS" if passed else "FAIL",
        },
    )

    state["verification"] = "PASS" if passed else "FAIL"
    outcome = "verification passed" if passed else "verification failed"
    new_status = passed_status if passed else state["status"]
    run_state.transition(
        state, new_status, f"human fix by {decided_by.strip()} ({role}): {outcome}"
    )
    run_state.save_state(change_id, state, runs_dir)
    return HumanFixResult(change_id, new_status, files, gate)


def changed_files(status: str) -> list[str]:
    """The paths of a ``git status --porcelain`` listing."""
    return [line[3:].strip() for line in status.splitlines() if len(line) > 3]
