"""Findings produced by deterministic checks instead of a model.

A scanner that fails, or a change the plan never announced, must not depend on an agent
noticing it. This module turns those facts into findings that go through the same human
decision as any other:

* ``scanner``: secret scan, Semgrep and pip-audit results (ids ``SCAN-01``...);
* ``scope``: product files changed that no task of the plan declares (ids ``SCOPE-01``...).

Both are recomputed on every review. ``sync_findings`` adds the new ones, closes the ones that
disappeared (no model needed to confirm a clean scan) and reopens an authorized one that is
still there, so a failing check keeps blocking the review until a human decides or it is fixed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import findings, tasks, traceability

SCANNER_FILES = ("07a-semgrep.txt", "07b-pip-audit.txt", "07c-secret-scan.txt")
DETERMINISTIC_SOURCES = ("scanner", "scope")
SCANNER_STATUS = re.compile(r"^(?:SCANNER|SECRET SCAN):\s*(\w+)")
SECRET_LOCATION = re.compile(r"^(?P<path>.+?):(?P<line>\d+): (?P<rule>.+)$")
TRACKED_ENV = re.compile(r"^(?P<path>.+): environment file is tracked by git$")
SEMGREP_SEVERITY = {"ERROR": "MUST_FIX", "WARNING": "SHOULD_FIX"}  # INFO is not reported


def scanner_candidates(folder: Path) -> list[dict]:
    """Findings from the scanner evidence files of the run. Skipped scanners give none."""
    candidates: list[dict] = []
    for name, parser in (
        ("07a-semgrep.txt", _semgrep),
        ("07b-pip-audit.txt", _pip_audit),
        ("07c-secret-scan.txt", _secret_scan),
    ):
        path = Path(folder) / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        status = SCANNER_STATUS.match(text.strip())
        if status and status.group(1) in ("PASS", "FAIL"):
            candidates += parser(text, name)
    return candidates


def scope_candidates(folder: Path, repo_root: Path) -> list[dict]:
    """Product files changed that no declared task covers.

    Without declared tasks the scope cannot be judged, so nothing is reported here; the
    traceability and the evidence summary show that gap instead. Test files are never flagged.
    """
    declared = tasks.load_tasks(folder)
    if not declared:
        return []
    extra = tasks.load_extra_scope(folder)  # files the Tech Lead added when approving the plan
    candidates = []
    for path in traceability.changed_files(repo_root)["product"]:
        if not tasks.in_scope(declared, extra, path):
            candidates.append(
                _candidate(
                    "scope",
                    f"scope:{path}",
                    "SHOULD_FIX",
                    f"{path} changed but no task in the plan declares it",
                    "tasks.json lists no task that covers this file: either the plan was "
                    "incomplete or the change goes beyond it",
                )
            )
    return candidates


def sync_findings(
    index: list[dict],
    candidates: list[dict],
    review_round: int,
    sources: tuple[str, ...] = DETERMINISTIC_SOURCES,
) -> None:
    """Bring the findings of the given sources in line with what the checks report now."""
    current = {candidate["fingerprint"] for candidate in candidates}
    for record in index:
        if record["source"] not in sources or record["resolution"] == "RESOLVED":
            continue
        if record.get("fingerprint") not in current:
            record["resolution"] = "RESOLVED"
            record["history"].append(
                {
                    "round": review_round,
                    "event": "RESOLVED_BY_CHECK",
                    "evidence": "the deterministic check no longer reports it",
                }
            )
        elif record in findings.authorized(index):
            # A human asked for a fix and the check still reports the problem.
            record["history"].append(
                {
                    "round": review_round,
                    "event": "NOT_RESOLVED",
                    "previous_decision": record["decision"],
                    "evidence": "the deterministic check still reports it",
                }
            )
            record["decision"] = None

    known = {
        record["fingerprint"]
        for record in index
        if record["source"] in sources
        and record.get("fingerprint")
        and record["resolution"] != "RESOLVED"
    }
    for candidate in candidates:
        if candidate["source"] in sources and candidate["fingerprint"] not in known:
            known.add(candidate["fingerprint"])
            finding_id = _next_id(index, findings.ID_PREFIXES[candidate["source"]])
            index.append(
                findings.new_record(
                    {**candidate, "id": finding_id}, review_round=review_round
                )
            )


def _next_id(index: list[dict], prefix: str) -> str:
    numbers = [
        int(record["id"].split("-")[1])
        for record in index
        if record["id"].startswith(f"{prefix}-")
    ]
    return f"{prefix}-{max(numbers, default=0) + 1:02d}"


def _candidate(source: str, fingerprint: str, severity: str, title: str, evidence: str) -> dict:
    return {
        "fingerprint": fingerprint,
        "source": source,
        "severity": severity,
        "title": title,
        "evidence": evidence,
    }


# --- one parser per scanner ----------------------------------------------------------------------
def _secret_scan(text: str, filename: str) -> list[dict]:
    candidates = []
    for line in text.splitlines()[1:]:
        location = SECRET_LOCATION.match(line)
        tracked = TRACKED_ENV.match(line)
        if location:
            where = f"{location['path']}:{location['line']}"
            title = f"Possible secret in {where} ({location['rule']})"
            fingerprint = f"secret:{where}:{location['rule']}"
        elif tracked:
            title = f"{tracked['path']} is an environment file tracked by git"
            fingerprint = f"secret:tracked:{tracked['path']}"
        else:
            continue
        candidates.append(
            _candidate(
                "scanner", fingerprint, "MUST_FIX", title,
                f"{filename}: pattern match; the value itself is never printed",
            )
        )
    return candidates


def _semgrep(text: str, filename: str) -> list[dict]:
    data = _json_from(text)
    candidates = []
    for result in (data or {}).get("results", []):
        severity = SEMGREP_SEVERITY.get(result.get("extra", {}).get("severity", ""))
        if not severity:
            continue
        where = f"{result['path']}:{result['start']['line']}"
        candidates.append(
            _candidate(
                "scanner",
                f"semgrep:{result['check_id']}:{where}",
                severity,
                f"Semgrep {result['check_id']} in {where}",
                f"{filename}: {result['extra'].get('message', '')[:200]}",
            )
        )
    return candidates


def _pip_audit(text: str, filename: str) -> list[dict]:
    data = _json_from(text)
    dependencies = data.get("dependencies", []) if isinstance(data, dict) else (data or [])
    candidates = []
    for dependency in dependencies:
        for vuln in dependency.get("vulns", []):
            name, version = dependency["name"], dependency["version"]
            fixes = ", ".join(vuln.get("fix_versions", [])) or "none published"
            candidates.append(
                _candidate(
                    "scanner",
                    f"pip-audit:{name}:{version}:{vuln['id']}",
                    "MUST_FIX",
                    f"{name} {version} has a known vulnerability ({vuln['id']})",
                    f"{filename}: fix versions: {fixes}",
                )
            )
    return candidates


def _json_from(text: str):
    """The first JSON document in a scanner output (header lines and stderr are ignored)."""
    start = min((i for i in (text.find("{"), text.find("[")) if i != -1), default=-1)
    if start == -1:
        return None
    try:
        return json.JSONDecoder().raw_decode(text[start:])[0]
    except json.JSONDecodeError:
        return None
