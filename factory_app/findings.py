"""Structured review findings and the human decisions on them.

The Reviewer and Security agents write free text, but the factory needs to know exactly
which findings exist so a human can decide each one. The agents therefore end their report
with machine-readable lines:

    FINDING | RF-01 | MUST_FIX | short title | evidence (file:line, test, scanner)
    FINDINGS: NONE                                   (when there is nothing to report)
    RECHECK | RF-01 | RESOLVED | evidence            (re-review only)

This module reads those lines (failing closed when they are missing or malformed) and keeps
the index of findings in ``runs/<CR-ID>/findings.json``. It knows nothing about run
statuses: ``run_state`` turns the decisions recorded here into gate transitions.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

FINDINGS_FILE = "findings.json"
SEVERITIES = ("MUST_FIX", "SHOULD_FIX", "OPTIONAL")
DECISIONS = ("ACCEPTED", "REJECTED", "MODIFIED", "DEFERRED")
AUTHORIZES_FIX = ("ACCEPTED", "MODIFIED")  # the only decisions that let the Coder act
VERDICTS = ("RESOLVED", "NOT_RESOLVED")
ID_PREFIXES = {  # a prefix per source keeps ids unique across agents and checks
    "reviewer": "RF",
    "security": "SEC",
    "scanner": "SCAN",  # deterministic: see deterministic_findings.py
    "scope": "SCOPE",
    "human": "HF",  # raised by the person doing the review, see run_state.record_human_finding
}
RECHECKED_BY = {"human": "reviewer"}  # who confirms a fix; the others are checked by themselves

NONE_MARKER = re.compile(r"^FINDINGS:\s*NONE\b", re.IGNORECASE)
FINDING_LINE = re.compile(r"^FINDING\s*\|", re.IGNORECASE)
RECHECK_LINE = re.compile(r"^RECHECK\s*\|", re.IGNORECASE)


class FindingsError(Exception):
    """A finding or a decision about it is not valid."""


class FindingsFormatError(FindingsError):
    """An agent report does not follow the FINDING / RECHECK line format."""


@dataclass(frozen=True)
class ParsedReport:
    findings: list[dict]  # new findings: id, source, severity, title, evidence
    rechecks: dict[str, tuple[str, str]]  # finding id -> (verdict, evidence)


# --- reading agent reports -------------------------------------------------------------------
def parse_report(
    text: str, source: str, *, expected_rechecks: Iterable[str] = ()
) -> ParsedReport:
    """Read the FINDING / RECHECK lines of one agent report.

    Raises ``FindingsFormatError`` when a line is malformed, an id is repeated or has the
    wrong prefix, a RECHECK is missing, or the report says nothing at all. A silent report
    must never look like "no findings".
    """
    prefix = ID_PREFIXES[source]
    new_findings: list[dict] = []
    rechecks: dict[str, tuple[str, str]] = {}
    none_declared = False

    for number, raw in enumerate(text.splitlines(), start=1):
        line = clean_line(raw)
        if NONE_MARKER.match(line):
            none_declared = True
        elif FINDING_LINE.match(line):
            new_findings.append(_parse_finding(line, number, source, prefix))
        elif RECHECK_LINE.match(line):
            finding_id, verdict, evidence = _parse_recheck(line, number)
            rechecks[finding_id] = (verdict, evidence)

    ids = [finding["id"] for finding in new_findings]
    if len(ids) != len(set(ids)):
        raise FindingsFormatError(f"{source} report has a duplicate finding id")
    if none_declared and new_findings:
        raise FindingsFormatError(
            f"{source} report contradicts itself: it says FINDINGS: NONE and lists findings"
        )
    if not none_declared and not new_findings:
        raise FindingsFormatError(
            f"{source} report has neither FINDING lines nor 'FINDINGS: NONE'; "
            "a report that says nothing cannot be treated as clean"
        )

    expected = list(expected_rechecks)
    unknown = sorted(set(rechecks) - set(expected))
    if unknown:
        raise FindingsFormatError(f"{source} report rechecks unknown findings: {unknown}")
    missing = [finding_id for finding_id in expected if finding_id not in rechecks]
    if missing:
        raise FindingsFormatError(f"{source} report is missing a RECHECK for {missing}")
    return ParsedReport(new_findings, rechecks)


def clean_line(raw: str) -> str:
    """Drop the bullets, quotes and backticks a model likes to put around a line."""
    return re.sub(r"^[\s>*`-]+", "", raw).rstrip("` \t")


def _parse_finding(line: str, number: int, source: str, prefix: str) -> dict:
    parts = [part.strip() for part in line.split("|", 4)]
    if len(parts) != 5 or not all(parts):
        raise FindingsFormatError(
            f"{source} report line {number} is not a valid FINDING line "
            "(expected: FINDING | id | severity | title | evidence)"
        )
    _, finding_id, severity, title, evidence = parts
    if not re.fullmatch(rf"{prefix}-\d{{2,3}}", finding_id):
        raise FindingsFormatError(
            f"{source} report line {number}: id {finding_id!r} must look like {prefix}-01"
        )
    severity = severity.upper().replace(" ", "_")
    if severity not in SEVERITIES:
        raise FindingsFormatError(
            f"{source} report line {number}: severity must be one of {list(SEVERITIES)}"
        )
    return {
        "id": finding_id,
        "source": source,
        "severity": severity,
        "title": title,
        "evidence": evidence,
    }


def _parse_recheck(line: str, number: int) -> tuple[str, str, str]:
    parts = [part.strip() for part in line.split("|", 3)]
    if len(parts) != 4 or not all(parts):
        raise FindingsFormatError(
            f"report line {number} is not a valid RECHECK line "
            "(expected: RECHECK | id | verdict | evidence)"
        )
    _, finding_id, verdict, evidence = parts
    verdict = verdict.upper().replace(" ", "_")
    if verdict not in VERDICTS:
        raise FindingsFormatError(
            f"report line {number}: verdict must be one of {list(VERDICTS)}"
        )
    return finding_id, verdict, evidence


# --- the findings index -----------------------------------------------------------------------
def new_record(parsed: dict, review_round: int) -> dict:
    """The stored form of a finding: what the agent said plus the human's side of it."""
    return {
        **parsed,
        "round_opened": review_round,
        "decision": None,  # filled by set_decision: {decision, reason, decided_by, role, ...}
        "resolution": None,  # RESOLVED once a re-review confirms the fix
        "history": [],
    }


def add_findings(index: list[dict], parsed: list[dict], review_round: int) -> None:
    existing = {record["id"] for record in index}
    for finding in parsed:
        if finding["id"] in existing:
            raise FindingsError(f"finding {finding['id']} already exists; ids are never reused")
        index.append(new_record(finding, review_round))


def rechecker(record: dict) -> str:
    """The agent that confirms the fix of a finding in a re-review.

    A finding of the Reviewer or of Security is rechecked by the same one. A human finding has
    no agent of its own: the Reviewer rechecks it, so a fix is never closed by the person who
    asked for it.
    """
    return RECHECKED_BY.get(record["source"], record["source"])


def next_id(index: list[dict], source: str) -> str:
    """The next free id for a source: HF-01, HF-02..."""
    prefix = ID_PREFIXES[source]
    numbers = [
        int(record["id"].split("-")[1]) for record in index if record["id"].startswith(f"{prefix}-")
    ]
    return f"{prefix}-{max(numbers, default=0) + 1:02d}"


def undecided(index: list[dict]) -> list[dict]:
    """Findings still waiting for a human decision."""
    return [f for f in index if f["decision"] is None and f["resolution"] != "RESOLVED"]


def authorized(index: list[dict]) -> list[dict]:
    """Findings a human told the Coder to fix and that a re-review has not closed yet."""
    return [
        f
        for f in index
        if f["decision"] is not None
        and f["decision"]["decision"] in AUTHORIZES_FIX
        and f["resolution"] != "RESOLVED"
    ]


def set_decision(
    index: list[dict],
    finding_id: str,
    decision: str,
    reason: str,
    *,
    decided_by: str,
    role: str,
) -> dict:
    """Record the human decision on one finding. A finding is decided once per round."""
    if decision not in DECISIONS:
        raise FindingsError(f"Invalid decision {decision!r}. Use one of {list(DECISIONS)}")
    if not reason.strip():
        raise FindingsError("A human decision needs a reason")
    if not decided_by.strip():
        raise FindingsError("decided_by (the person who decided) is required")
    record = next((f for f in index if f["id"] == finding_id), None)
    if record is None:
        raise FindingsError(f"finding {finding_id} does not exist")
    if record["decision"] is not None:
        raise FindingsError(f"finding {finding_id} already has a decision")
    record["decision"] = {
        "decision": decision,
        "reason": reason.strip(),
        "decided_by": decided_by.strip(),
        "role": role,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    return record


def apply_rechecks(
    index: list[dict], rechecks: dict[str, tuple[str, str]], review_round: int
) -> None:
    """Apply a re-review: close resolved findings, reopen the ones that are still broken."""
    for finding_id, (verdict, evidence) in rechecks.items():
        record = next((f for f in index if f["id"] == finding_id), None)
        if record is None:
            raise FindingsError(f"finding {finding_id} does not exist")
        if verdict == "RESOLVED":
            record["resolution"] = "RESOLVED"
            continue
        record["history"].append(
            {
                "round": review_round,
                "event": "NOT_RESOLVED",
                "previous_decision": record["decision"],
                "evidence": evidence,
            }
        )
        record["decision"] = None  # a human has to decide again


# --- storage ------------------------------------------------------------------------------------
def load_findings(folder: Path) -> list[dict]:
    path = Path(folder) / FINDINGS_FILE
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def save_findings(folder: Path, index: list[dict]) -> None:
    path = Path(folder) / FINDINGS_FILE
    path.write_text(json.dumps(index, indent=2), encoding="utf-8")
