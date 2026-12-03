"""State of a factory run and its human gates.

Each run lives in ``runs/<CR-ID>/`` and its ``factory-state.json`` is the single source
of truth about where the run is. Two rules keep the factory honest:

* Only a recorded human decision can open a gate. Agents never approve anything.
* Any later stage (for example the Coder) must call ``require_gate_approved`` first and
  is refused while the gate is not APPROVED.

This module is plain Python on purpose: no LLM is involved in these checks.
"""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import findings, tasks

ROOT = Path(__file__).resolve().parents[1]
RUNS_DIR = ROOT / "runs"
STATE_FILE = "factory-state.json"
CHANGE_REQUEST_FILE = "00-change-request.md"

# --- Run statuses (the order below follows a normal run) ------------------------------
INTAKE_PENDING = "INTAKE_PENDING"  # intake has to run (first time, or again after an answer)
AWAITING_CLARIFICATION = "AWAITING_CLARIFICATION"  # gate: Product Owner must clarify the CR
CR_REJECTED = "CR_REJECTED"  # the Product Owner rejected the Change Request
INTAKE_COMPLETE = "INTAKE_COMPLETE"  # checkpoint: intake said PROCEED, planning is pending
AWAITING_PLAN_APPROVAL = "AWAITING_PLAN_APPROVAL"  # gate: Tech Lead must decide on the plan
PLAN_APPROVED = "PLAN_APPROVED"  # the Coder may start
PLAN_CHANGES_REQUESTED = "PLAN_CHANGES_REQUESTED"
PLAN_REJECTED = "PLAN_REJECTED"

# --- Implementation slice (the coding runner moves between these) ---------------------
CODING_COMPLETE = "CODING_COMPLETE"  # Coder + Test Analyst finished one iteration
VERIFICATION_PASSED = "VERIFICATION_PASSED"  # deterministic gate is green; review comes next
VERIFICATION_FAILED = "VERIFICATION_FAILED"  # fix loop (<= MAX_FIX_ATTEMPTS) or stopped run

# --- Review slice ----------------------------------------------------------------------
AWAITING_REVIEW_DECISIONS = "AWAITING_REVIEW_DECISIONS"  # gate: a human decides each finding
FIX_REQUIRED = "FIX_REQUIRED"  # a human authorized fixes; the Coder may touch only those
FIX_VERIFICATION_PASSED = "FIX_VERIFICATION_PASSED"  # fix is green; re-review comes next
FIX_VERIFICATION_FAILED = "FIX_VERIFICATION_FAILED"  # fix loop spent; a human intervenes
READY_TO_CONSOLIDATE = "READY_TO_CONSOLIDATE"  # review closed; evidence can be consolidated

# --- Release slice ---------------------------------------------------------------------
AWAITING_RELEASE_DECISION = "AWAITING_RELEASE_DECISION"  # gate: the Release Manager decides
READY_FOR_HUMAN_MERGE = "READY_FOR_HUMAN_MERGE"  # the most the factory ever reaches
NOT_READY = "NOT_READY"  # a human rejected the change at the review or release gate

# --- Human gates ---------------------------------------------------------------------
DECISIONS = ("APPROVED", "MODIFIED", "REJECTED", "DEFERRED")
ALL_GATES = ("requirements", "plan", "review", "release")


@dataclass(frozen=True)
class GateRule:
    """Who may decide a gate, when, where the evidence goes and what happens next."""

    required_status: str
    allowed_roles: tuple[str, ...]
    evidence_file: str
    status_after: dict[str, str]  # decision -> new status; a missing decision keeps the status
    allowed_decisions: tuple[str, ...] = DECISIONS
    # The evidence file is a log that grows (one entry per decision) instead of being archived.
    keep_log: bool = False
    # Checked before an APPROVED decision; returns why the gate cannot close yet, or None.
    approval_blocker: Callable[[Path], str | None] | None = None


def _review_blocker(folder: Path) -> str | None:
    """The review can only be approved when no finding is waiting for a human."""
    index = findings.load_findings(folder)
    waiting = [f["id"] for f in findings.undecided(index)]
    if waiting:
        return f"findings without a decision: {waiting}. Decide each one first"
    pending_fixes = [f["id"] for f in findings.authorized(index)]
    if pending_fixes:
        return f"authorized fixes are not re-reviewed yet: {pending_fixes}"
    return None


GATE_RULES = {
    "requirements": GateRule(
        required_status=AWAITING_CLARIFICATION,
        allowed_roles=("product_owner",),
        evidence_file="02-human-requirement-decision.json",
        status_after={
            "APPROVED": INTAKE_PENDING,  # clarified: intake runs again with the answer
            "MODIFIED": INTAKE_PENDING,
            "REJECTED": CR_REJECTED,
        },
    ),
    "plan": GateRule(
        required_status=AWAITING_PLAN_APPROVAL,
        allowed_roles=("tech_lead", "product_owner"),
        evidence_file="04-human-plan-approval.json",
        status_after={
            "APPROVED": PLAN_APPROVED,
            "MODIFIED": PLAN_CHANGES_REQUESTED,
            "REJECTED": PLAN_REJECTED,
        },
    ),
    # Each finding is decided on its own (record_finding_decision). This gate decision closes
    # the whole review once no finding is waiting, or rejects the change as a whole.
    "review": GateRule(
        required_status=AWAITING_REVIEW_DECISIONS,
        allowed_roles=("reviewer",),
        evidence_file="10-human-review-decisions.json",
        status_after={"APPROVED": READY_TO_CONSOLIDATE, "REJECTED": NOT_READY},
        allowed_decisions=("APPROVED", "REJECTED", "DEFERRED"),
        keep_log=True,
        approval_blocker=_review_blocker,
    ),
    "release": GateRule(
        required_status=AWAITING_RELEASE_DECISION,
        allowed_roles=("release_manager",),
        evidence_file="15-release-decision.json",
        status_after={"APPROVED": READY_FOR_HUMAN_MERGE, "REJECTED": NOT_READY},
    ),
}
REVIEW_ROLES = GATE_RULES["review"].allowed_roles
REVIEW_LOG_FILE = GATE_RULES["review"].evidence_file


# --- Errors --------------------------------------------------------------------------
class RunStateError(Exception):
    """Base class for every problem with a run's state."""


class RunNotFoundError(RunStateError):
    pass


class RunAlreadyExistsError(RunStateError):
    pass


class GateError(RunStateError):
    """A human decision could not be recorded."""


class GateNotApprovedError(RunStateError):
    """A stage tried to start while its gate is not APPROVED."""


# --- Reading and writing the state ----------------------------------------------------
def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_folder(change_id: str, runs_dir: Path = RUNS_DIR) -> Path:
    return Path(runs_dir) / change_id.upper()


def new_state(change_id: str) -> dict:
    state = {
        "change_id": change_id,
        "created_at": _now(),
        "status": INTAKE_PENDING,
        "human_gates": {gate: "PENDING" for gate in ALL_GATES},
        "verification": "NOT_RUN",
        "review": "NOT_RUN",
        "security": "NOT_RUN",
        "iterations": 0,
        "history": [],
    }
    transition(state, INTAKE_PENDING, "run created")
    return state


def create_run(change_id: str, change_request: Path, runs_dir: Path = RUNS_DIR) -> Path:
    """Create ``runs/<CR-ID>/`` with a copy of the Change Request and a fresh state."""
    change_id = change_id.upper()
    folder = run_folder(change_id, runs_dir)
    if folder.exists():
        raise RunAlreadyExistsError(f"Run already exists: {folder}")
    folder.mkdir(parents=True)
    shutil.copy2(change_request, folder / CHANGE_REQUEST_FILE)
    save_state(change_id, new_state(change_id), runs_dir)
    return folder


def load_state(change_id: str, runs_dir: Path = RUNS_DIR) -> dict:
    path = run_folder(change_id, runs_dir) / STATE_FILE
    if not path.is_file():
        raise RunNotFoundError(f"Run not found: {change_id}")
    state = json.loads(path.read_text(encoding="utf-8"))
    state.setdefault("history", [])  # runs created by the original starter have no history
    return state


def save_state(change_id: str, state: dict, runs_dir: Path = RUNS_DIR) -> None:
    path = run_folder(change_id, runs_dir) / STATE_FILE
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def transition(state: dict, new_status: str, note: str) -> None:
    """Change the status and leave a line in the audit trail."""
    state["status"] = new_status
    state["history"].append({"at": _now(), "to": new_status, "note": note})


def write_evidence(folder: Path, filename: str, content: str) -> Path:
    """Write an evidence file. An existing file is archived, never overwritten.

    ``01-intake-report.md`` becomes ``01-intake-report.attempt-1.md`` (then ``-2``...)
    so the history of what the agents said survives a re-run.
    """
    path = folder / filename
    if path.exists():
        path.rename(_next_archive_path(path))
    path.write_text(content, encoding="utf-8")
    return path


def _next_archive_path(path: Path) -> Path:
    attempt = 1
    while True:
        candidate = path.with_name(f"{path.stem}.attempt-{attempt}{path.suffix}")
        if not candidate.exists():
            return candidate
        attempt += 1


# --- Human gates ---------------------------------------------------------------------
def record_decision(
    change_id: str,
    gate: str,
    decision: str,
    reason: str,
    *,
    decided_by: str,
    role: str,
    runs_dir: Path = RUNS_DIR,
    scope_files: list[str] | None = None,
) -> Path:
    """Record a human decision on a gate and move the run accordingly.

    Returns the path of the evidence file. Raises ``GateError`` when the decision is not
    valid: unknown gate or decision, missing reason or name, a role that does not own the
    gate, or a run that is not waiting for this gate.

    ``scope_files`` is only for approving the plan: extra files the conditions require that the
    plan never listed. They are recorded in the evidence and the scope check honors them.
    """
    rule = _rule_for(gate)
    scope_files = _checked_scope_files(gate, decision, scope_files)
    if decision not in DECISIONS:
        raise GateError(f"Invalid decision {decision!r}. Use one of {list(DECISIONS)}")
    if decision not in rule.allowed_decisions:
        raise GateError(
            f"decision {decision!r} is not allowed on gate {gate!r}; "
            f"use one of {list(rule.allowed_decisions)}"
        )
    if not reason.strip():
        raise GateError("A human decision needs a reason")
    if not decided_by.strip():
        raise GateError("decided_by (the person who decided) is required")
    if role not in rule.allowed_roles:
        raise GateError(
            f"gate {gate!r} cannot be decided by role {role!r}; allowed: {list(rule.allowed_roles)}"
        )

    state = load_state(change_id, runs_dir)
    if state["status"] != rule.required_status:
        raise GateError(
            f"gate {gate!r} can only be decided when the run is {rule.required_status} "
            f"(currently {state['status']})"
        )
    folder = run_folder(change_id, runs_dir)
    if decision == "APPROVED" and rule.approval_blocker is not None:
        blocker = rule.approval_blocker(folder)
        if blocker:
            raise GateError(f"gate {gate!r} cannot be approved yet: {blocker}")

    evidence = {
        "change_id": state["change_id"],
        "gate": gate,
        "finding_id": None,  # only meaningful in the review log, where findings have their own
        "decision": decision,
        "reason": reason.strip(),
        "decided_by": decided_by.strip(),
        "role": role,
        "recorded_at": _now(),
    }
    if scope_files:
        evidence["scope_files"] = scope_files
    if rule.keep_log:
        path = _append_to_log(folder, rule.evidence_file, evidence)
    else:
        evidence.pop("finding_id")
        path = write_evidence(folder, rule.evidence_file, json.dumps(evidence, indent=2))
    write_markdown_companion(path)

    state["human_gates"][gate] = decision
    new_status = rule.status_after.get(decision, state["status"])
    transition(state, new_status, f"{gate} gate: {decision} by {decided_by.strip()} ({role})")
    save_state(change_id, state, runs_dir)
    return path


PLAN_AMENDMENT_FILE = "04b-plan-amendments.json"
AMENDABLE_STATUSES = (VERIFICATION_FAILED, FIX_VERIFICATION_FAILED)


def record_plan_amendment(
    change_id: str,
    instruction: str,
    *,
    decided_by: str,
    role: str,
    runs_dir: Path = RUNS_DIR,
    scope_files: list[str] | None = None,
) -> Path:
    """Add guidance from the Tech Lead to an approved plan when the agents are stuck.

    When the Verification Gate stays red after the Coder spent its retries, a human may
    re-run the stage. Re-running alone changes nothing for the agent, so this lets the person
    say what to do differently. The approval in ``04-human-plan-approval.json`` is never
    edited: every amendment is a new, signed entry in ``04b-plan-amendments.json`` and the
    status of the run does not change. Only allowed while the run is stuck.
    """
    if role not in GATE_RULES["plan"].allowed_roles:
        raise GateError(
            f"plan amendments cannot be made by role {role!r}; "
            f"allowed: {list(GATE_RULES['plan'].allowed_roles)}"
        )
    if not instruction.strip():
        raise GateError("A plan amendment needs an instruction")
    if not decided_by.strip():
        raise GateError("decided_by (the person who decided) is required")
    scope_files = _checked_scope_files("plan", "APPROVED", scope_files)

    state = load_state(change_id, runs_dir)
    if state["human_gates"].get("plan") != "APPROVED":
        raise GateError("a plan amendment needs a plan that a human APPROVED first")
    if state["status"] not in AMENDABLE_STATUSES:
        raise GateError(
            f"a plan amendment is only for a stuck run: {' or '.join(AMENDABLE_STATUSES)} "
            f"(currently {state['status']})"
        )

    entry = {
        "change_id": state["change_id"],
        "gate": "plan",
        "kind": "amendment",
        "instruction": instruction.strip(),
        "decided_by": decided_by.strip(),
        "role": role,
        "recorded_at": _now(),
    }
    if scope_files:
        entry["scope_files"] = scope_files
    path = _append_to_log(run_folder(change_id, runs_dir), PLAN_AMENDMENT_FILE, entry)
    transition(state, state["status"], f"plan amendment by {decided_by.strip()} ({role})")
    save_state(change_id, state, runs_dir)
    return path


def record_human_finding(
    change_id: str,
    *,
    severity: str,
    title: str,
    evidence: str,
    decided_by: str,
    role: str,
    runs_dir: Path = RUNS_DIR,
) -> str:
    """Raise a finding the independent reviewers missed. Returns its id (``HF-01``...).

    The agents can report ``FINDINGS: NONE`` on code that still breaks a condition the Tech
    Lead set. The person doing the review says so here, with a name and a role, and the finding
    takes the same path as any other: it waits for a decision, an accepted one authorizes the
    Coder to fix it, the fix is re-verified and the Reviewer rechecks it. Only while the review
    is open, and the run stays in that status.
    """
    if role not in REVIEW_ROLES:
        raise GateError(
            f"human findings cannot be raised by role {role!r}; allowed: {list(REVIEW_ROLES)}"
        )
    if severity not in findings.SEVERITIES:
        raise GateError(f"severity must be one of {list(findings.SEVERITIES)}, not {severity!r}")
    title, evidence = _plain(title), _plain(evidence)
    if not title or not evidence:
        raise GateError("a human finding needs a title and the evidence for it")
    if not decided_by.strip():
        raise GateError("decided_by (the person who raised it) is required")

    state = load_state(change_id, runs_dir)
    if state["status"] != AWAITING_REVIEW_DECISIONS:
        raise GateError(
            f"findings can only be raised when the run is {AWAITING_REVIEW_DECISIONS} "
            f"(currently {state['status']})"
        )

    folder = run_folder(change_id, runs_dir)
    index = findings.load_findings(folder)
    finding_id = findings.next_id(index, "human")
    review_round = state.get("review_round", 1)
    findings.add_findings(
        index,
        [{"id": finding_id, "source": "human", "severity": severity, "title": title,
          "evidence": evidence}],
        review_round=review_round,
    )
    findings.save_findings(folder, index)
    _append_to_log(
        folder,
        REVIEW_LOG_FILE,
        {
            "change_id": state["change_id"],
            "gate": "review",
            "finding_id": finding_id,
            "kind": "raised",
            "severity": severity,
            "title": title,
            "decided_by": decided_by.strip(),
            "role": role,
            "recorded_at": _now(),
        },
    )
    note = f"finding {finding_id} raised by {decided_by.strip()} ({role})"
    transition(state, state["status"], note)
    save_state(change_id, state, runs_dir)
    return finding_id


def _plain(text: str) -> str:
    """One line without the pipe that separates the fields of an agent's FINDING line."""
    return " ".join(text.replace("|", "/").split())


def record_finding_decision(
    change_id: str,
    finding_id: str,
    decision: str,
    reason: str,
    *,
    decided_by: str,
    role: str,
    runs_dir: Path = RUNS_DIR,
) -> str:
    """Record a human decision (ACCEPTED / REJECTED / MODIFIED / DEFERRED) on ONE finding.

    Returns the new run status. Once every finding has a decision, the accepted or modified
    ones authorize the Coder to fix exactly those (FIX_REQUIRED). When nothing is
    authorized, the reviewer closes the review with the gate decision (``record_decision``).
    """
    if role not in REVIEW_ROLES:
        raise GateError(
            f"finding decisions cannot be made by role {role!r}; allowed: {list(REVIEW_ROLES)}"
        )
    state = load_state(change_id, runs_dir)
    if state["status"] != AWAITING_REVIEW_DECISIONS:
        raise GateError(
            f"findings can only be decided when the run is {AWAITING_REVIEW_DECISIONS} "
            f"(currently {state['status']})"
        )

    folder = run_folder(change_id, runs_dir)
    index = findings.load_findings(folder)
    try:
        record = findings.set_decision(
            index, finding_id, decision, reason, decided_by=decided_by, role=role
        )
    except findings.FindingsError as error:
        raise GateError(str(error)) from error
    findings.save_findings(folder, index)

    entry = {
        "change_id": state["change_id"],
        "gate": "review",
        "finding_id": finding_id,
        **record["decision"],
    }
    _append_to_log(folder, REVIEW_LOG_FILE, entry)

    note = f"finding {finding_id}: {decision} by {decided_by.strip()} ({role})"
    new_status = state["status"]
    if not findings.undecided(index) and findings.authorized(index):
        new_status = FIX_REQUIRED
        state["human_gates"]["review"] = "FIXES_AUTHORIZED"
        note += f"; fixes authorized for {[f['id'] for f in findings.authorized(index)]}"
    transition(state, new_status, note)
    save_state(change_id, state, runs_dir)
    return new_status


def _append_to_log(folder: Path, filename: str, entry: dict) -> Path:
    """Add one decision to a log file that keeps every decision ever recorded."""
    path = folder / filename
    if path.is_file():
        log = json.loads(path.read_text(encoding="utf-8"))
    else:
        log = {"change_id": entry["change_id"], "decisions": []}
    log["decisions"].append(entry)
    path.write_text(json.dumps(log, indent=2), encoding="utf-8")
    write_markdown_companion(path)
    return path


DECISION_TITLES = {
    "02-human-requirement-decision": "Human decision on the requirements (Product Owner)",
    "04-human-plan-approval": "Human decision on the plan (Tech Lead)",
    "04b-plan-amendments": "Amendments of the Tech Lead to the approved plan",
    "05b-human-fixes": "Corrections made by hand to a stuck run",
    "10-human-review-decisions": "Human decisions of the review (Reviewer)",
    "15-release-decision": "Human decision on the release (Release Manager)",
}


def write_markdown_companion(json_path: Path) -> Path:
    """Write the readable ``.md`` next to a decision file (``.json`` stays the record).

    The project lists these artifacts as Markdown. The JSON is what the factory reads, so the
    Markdown is derived from it every time and never edited by hand.
    """
    json_path = Path(json_path)
    data = json.loads(json_path.read_text(encoding="utf-8"))
    entries = data["decisions"] if "decisions" in data else [data]
    title = DECISION_TITLES.get(json_path.stem, json_path.stem)
    change_id = data.get("change_id", json_path.parent.name)
    lines = [f"# {title}", "", f"Change Request: {change_id}", ""]
    for number, entry in enumerate(entries, 1):
        lines.append(f"## {number}. {_entry_heading(entry)}")
        lines.append("")
        for key, value in entry.items():
            if value in (None, "", []) or key == "change_id":
                continue
            shown = ", ".join(map(str, value)) if isinstance(value, list) else value
            lines.append(f"- **{key}**: {shown}")
        lines.append("")
    path = json_path.with_suffix(".md")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _entry_heading(entry: dict) -> str:
    what = entry.get("decision") or entry.get("kind") or entry.get("instruction", "")[:40]
    subject = entry.get("finding_id") or entry.get("gate") or "decision"
    return f"{subject}: {what}"


HUMAN_NOTE = re.compile(
    r"^(\w+ gate: \w+|finding \S+: \w+|finding \S+ raised|plan amendment|human fix) by "
)


def timing_summary(state: dict) -> dict:
    """Approximate time of a run, from the history of its state.

    ``automatic_seconds`` adds the time until each step the factory did on its own (agents,
    verification, scanners); ``human_seconds`` the time until each human decision. A step that
    waited for a person before starting counts that wait, so these are approximations.
    """
    history = state["history"]
    moments = [datetime.fromisoformat(entry["at"]) for entry in history]
    automatic = human = 0.0
    for previous, current, entry in zip(moments, moments[1:], history[1:], strict=False):
        seconds = (current - previous).total_seconds()
        if HUMAN_NOTE.match(entry["note"]):
            human += seconds
        else:
            automatic += seconds
    return {
        "approximate": True,
        "started_at": history[0]["at"] if history else None,
        "last_event_at": history[-1]["at"] if history else None,
        "elapsed_seconds": round((moments[-1] - moments[0]).total_seconds()) if moments else 0,
        "automatic_seconds": round(automatic),
        "human_seconds": round(human),
    }


def _checked_scope_files(gate: str, decision: str, scope_files: list[str] | None) -> list[str]:
    """Validate and normalize the files an approval adds to the scope."""
    if scope_files is None:
        return []
    if gate != "plan":
        raise GateError(f"scope files only apply to the plan gate, not {gate!r}")
    if decision != "APPROVED":
        raise GateError("scope files can only be added when the plan is APPROVED")
    cleaned = []
    for name in scope_files:
        name = name.strip().replace("\\", "/")
        if not name or tasks.is_unsafe_path(name):
            raise GateError(f"invalid scope file {name!r}: use a path inside the repository")
        cleaned.append(name)
    return cleaned


def require_gate_approved(change_id: str, gate: str, runs_dir: Path = RUNS_DIR) -> None:
    """Guard for later stages: raise unless a human APPROVED this gate."""
    decision = load_state(change_id, runs_dir)["human_gates"].get(gate)
    if decision != "APPROVED":
        raise GateNotApprovedError(
            f"{change_id}: gate {gate!r} is {decision}, not APPROVED. "
            "A human must approve it before this stage can run."
        )


def _rule_for(gate: str) -> GateRule:
    if gate not in ALL_GATES:
        raise GateError(f"Unknown gate {gate!r}. Use one of {list(ALL_GATES)}")
    if gate not in GATE_RULES:
        raise GateError(f"gate {gate!r} is not available yet in this milestone")
    return GATE_RULES[gate]
