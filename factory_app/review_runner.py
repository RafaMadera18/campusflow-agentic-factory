"""Independent Reviewer + Security stage: the first review and the re-review after a fix.

Both agents run in separate sessions and see only the requirements, the Change Request, the
plan, the diff and the verification evidence. They never see the Coder's report. Each ends
its report with FINDING lines (see ``factory_app.findings``) so a human can decide every
finding one by one.

* First review (status VERIFICATION_PASSED): findings are saved as OPEN.
* Re-review (status FIX_VERIFICATION_PASSED): each finding a human authorized the Coder to
  fix is rechecked (RESOLVED or NOT_RESOLVED) and any new problem is reported.

Either way the run ends in AWAITING_REVIEW_DECISIONS: the factory never closes a review.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import deterministic_findings, findings, run_state, tools
from .runner_common import AgentFn, SideEffectFn, call_agent, diff_text, read_required

ROOT = Path(__file__).resolve().parents[1]
SCANNER_TIMEOUT = 300

REVIEW_REPORT_FILE = "08-review-report.md"
SECURITY_REPORT_FILE = "09-security-report.md"
RE_REVIEW_FILE = "13-re-review.md"
VERIFICATION_FILE = "07-verification.txt"
RE_VERIFICATION_FILE = "12-re-verification.txt"
CONTRACT_DOCS = ("docs/REQUIREMENTS.md", "docs/SPEC.md", "docs/ARCHITECTURE.md")


@dataclass(frozen=True)
class ReviewResult:
    change_id: str
    status: str
    review_round: int = 1
    open_findings: int = 0  # findings now waiting for a human decision


def run_review(
    change_id: str,
    reviewer: AgentFn,
    security: AgentFn,
    runs_dir: Path = run_state.RUNS_DIR,
    *,
    scanner_runner: SideEffectFn | None = None,
    diff_fn=None,
    repo_root: Path = ROOT,
) -> ReviewResult:
    """Run the deterministic scanners and the two independent read-only agents."""
    change_id = change_id.upper()
    state = run_state.load_state(change_id, runs_dir)
    allowed = (run_state.VERIFICATION_PASSED, run_state.FIX_VERIFICATION_PASSED)
    if state["status"] not in allowed:
        raise run_state.RunStateError(
            f"{change_id} is {state['status']}. Review requires VERIFICATION_PASSED "
            "(first review) or FIX_VERIFICATION_PASSED (re-review)."
        )
    if state["verification"] != "PASS":
        raise run_state.RunStateError(f"{change_id}: verification evidence is not PASS.")

    is_re_review = state["status"] == run_state.FIX_VERIFICATION_PASSED
    review_round = state.get("review_round", 0) + 1
    folder = run_state.run_folder(change_id, runs_dir)
    verification_file = RE_VERIFICATION_FILE if is_re_review else VERIFICATION_FILE
    change_request = read_required(folder, run_state.CHANGE_REQUEST_FILE)
    plan = read_required(folder, "03-implementation-plan.md")
    verification = read_required(folder, verification_file)

    scanner_results = (scanner_runner or run_scanners)(repo_root)
    for filename, content in scanner_results.items():
        run_state.write_evidence(folder, filename, content)
    diff = (diff_fn or _git_diff_text)()

    index = findings.load_findings(folder)
    recheck = findings.authorized(index) if is_re_review else []

    # Scanner failures and changes outside the plan are facts, not opinions: they become
    # findings without asking a model, and they keep blocking the review until decided.
    candidates = deterministic_findings.scanner_candidates(
        folder
    ) + deterministic_findings.scope_candidates(folder, repo_root)
    deterministic_findings.sync_findings(index, candidates, review_round)
    context = _ReviewContext(change_request, plan, diff, verification, index, recheck)

    stage = f"review round {review_round}"
    review_report = call_agent(
        reviewer, f"reviewer ({stage})", context.prompt("reviewer"), {}, folder
    )
    security_report = call_agent(
        security, f"security ({stage})", context.prompt("security", scanner_results), {}, folder
    )
    _save_reports(folder, is_re_review, review_report, security_report, review_round)

    _update_findings(folder, index, recheck, review_report, security_report, review_round)

    state = run_state.load_state(change_id, runs_dir)
    state["review_round"] = review_round
    state["human_gates"]["review"] = "PENDING"
    waiting = len(findings.undecided(index))
    kind = "re-review" if is_re_review else "review"
    run_state.transition(
        state,
        run_state.AWAITING_REVIEW_DECISIONS,
        f"independent {kind} round {review_round} done: {waiting} finding(s) await a human",
    )
    run_state.save_state(change_id, state, runs_dir)
    return ReviewResult(change_id, run_state.AWAITING_REVIEW_DECISIONS, review_round, waiting)


def _save_reports(
    folder: Path, is_re_review: bool, review_report: str, security_report: str, review_round: int
) -> None:
    """Keep what the agents said as evidence before anything tries to parse it."""
    if is_re_review:
        combined = (
            f"# Re-review, round {review_round}\n\n"
            f"## Reviewer\n\n{review_report.strip()}\n\n"
            f"## Security\n\n{security_report.strip()}\n"
        )
        run_state.write_evidence(folder, RE_REVIEW_FILE, combined)
    else:
        run_state.write_evidence(folder, REVIEW_REPORT_FILE, review_report)
        run_state.write_evidence(folder, SECURITY_REPORT_FILE, security_report)


def _update_findings(
    folder: Path,
    index: list[dict],
    recheck: list[dict],
    review_report: str,
    security_report: str,
    review_round: int,
) -> None:
    """Read both reports (failing closed) and store what they found."""
    try:
        parsed = [
            findings.parse_report(
                report,
                source,
                expected_rechecks=[f["id"] for f in recheck if findings.rechecker(f) == source],
            )
            for source, report in (("reviewer", review_report), ("security", security_report))
        ]
        for report in parsed:
            findings.apply_rechecks(index, report.rechecks, review_round)
            findings.add_findings(index, report.findings, review_round)
    except findings.FindingsError as error:
        raise run_state.RunStateError(
            f"{error}. The raw reports are saved as evidence; run the review again."
        ) from error
    findings.save_findings(folder, index)


class _ReviewContext:
    """Everything an independent reviewer may see, and how it is presented."""

    def __init__(
        self,
        change_request: str,
        plan: str,
        diff: str,
        verification: str,
        index: list[dict],
        recheck: list[dict],
    ) -> None:
        self.change_request = change_request
        self.plan = plan
        self.diff = diff
        self.verification = verification
        self.taken_ids = [f["id"] for f in index]
        self.recheck = recheck

    def prompt(self, source: str, scanner_results: dict[str, str] | None = None) -> str:
        role = "Software Review" if source == "reviewer" else "Security Review"
        parts = [f"Perform a {role} of the Change Request using only the evidence below."]
        parts += [_contract_doc(name) for name in CONTRACT_DOCS]
        parts += [
            f"<change_request>\n{self.change_request.strip()}\n</change_request>",
            f"<implementation_plan>\n{self.plan.strip()}\n</implementation_plan>",
            f"<git_diff>\n{self.diff}\n</git_diff>",
            f"<verification>\n{self.verification.strip()}\n</verification>",
        ]
        if scanner_results:
            scanners = "\n\n".join(f"{n}:\n{c.strip()}" for n, c in scanner_results.items())
            parts.append(f"<scanner_evidence>\n{scanners}\n</scanner_evidence>")
        mine = [f for f in self.recheck if findings.rechecker(f) == source]
        if mine:
            parts.append(_recheck_block(mine))
        parts.append(_format_rules(source, [f["id"] for f in mine], self.taken_ids))
        return "\n\n".join(part for part in parts if part) + "\n"


def _contract_doc(name: str) -> str:
    path = ROOT / name
    if not path.is_file():
        return ""
    return f"<{name}>\n{path.read_text(encoding='utf-8')[:40_000]}\n</{name}>"


def _recheck_block(authorized: list[dict]) -> str:
    lines = ["<findings_to_recheck>"]
    for finding in authorized:
        decision = finding["decision"]
        lines.append(
            f"{finding['id']} [{finding['severity']}] {finding['title']}\n"
            f"  evidence: {finding['evidence']}\n"
            f"  human decision: {decision['decision']}: {decision['reason']}"
        )
    lines.append("</findings_to_recheck>")
    return "\n".join(lines)


def _format_rules(source: str, recheck_ids: list[str], taken_ids: list[str]) -> str:
    prefix = findings.ID_PREFIXES[source]
    rules = [
        "Classify findings, cite evidence and do not modify code. End your report with "
        "machine-readable lines, because the factory reads them:",
        f"FINDING | {prefix}-01 | MUST_FIX | short title | evidence (file:line, test or scanner)",
        f"Severities: {', '.join(findings.SEVERITIES)}. Number your findings {prefix}-01, "
        f"{prefix}-02... If there is nothing to report, write exactly: FINDINGS: NONE",
    ]
    if recheck_ids:
        rules += [
            "This is a re-review. For EACH finding in <findings_to_recheck> write one line:",
            "RECHECK | <id> | RESOLVED or NOT_RESOLVED | evidence from the diff or the tests",
            f"Then report only NEW problems as FINDING lines. Never reuse these ids: "
            f"{taken_ids}.",
        ]
    elif taken_ids:
        rules.append(f"Never reuse these ids: {taken_ids}.")
    return "\n".join(rules)


# --- scanners --------------------------------------------------------------------------------
def run_scanners(repo_root: Path = ROOT) -> dict[str, str]:
    """Run available deterministic scanners; missing tools are explicit SKIPPED evidence."""
    return {
        "07a-semgrep.txt": run_semgrep(repo_root),
        "07b-pip-audit.txt": _run_scanner(
            repo_root,
            "pip-audit",
            ["pip-audit", "--format", "json", "--progress-spinner", "off"],
        ),
        "07c-secret-scan.txt": secret_scan(repo_root),
    }


SEMGREP_ARGS = ["--config", "p/python", "--metrics", "off", "--json"]
SEMGREP_TARGETS = ["campusflow", "factory_app", "scripts"]  # the code, not .venv, runs or tests
SEMGREP_IMAGE = "semgrep/semgrep"
DOCKER_TIMEOUT = 900  # the first run pulls the image


def run_semgrep(repo_root: Path = ROOT) -> str:
    """SAST with Semgrep: the installed tool, or the official container when it is not installed.

    Semgrep does not run on native Windows, where every run used to report SKIPPED and the
    Security evidence had no SAST. With Docker running, the repository is mounted read-only in
    the official image, so the scan cannot change anything. When neither is available the
    evidence says so explicitly and the consolidation lists it as a caveat.
    """
    if shutil.which("semgrep") is not None:
        command = ["semgrep", "scan", *SEMGREP_ARGS, *SEMGREP_TARGETS]
        return _run_scanner(repo_root, "semgrep", command)
    if shutil.which("docker") is None:
        return (
            "SCANNER: SKIPPED\nTool: semgrep\n"
            "Reason: neither semgrep nor docker is available\n"
        )
    if not _docker_running():
        return "SCANNER: SKIPPED\nTool: semgrep\nReason: docker is installed but not running\n"
    command = [
        "docker", "run", "--rm", "-v", f"{repo_root}:/src:ro", "-w", "/src",
        SEMGREP_IMAGE, "semgrep", "scan", *SEMGREP_ARGS, *SEMGREP_TARGETS,
    ]
    return _run_scanner(
        repo_root, "docker", command, tool="semgrep", timeout=DOCKER_TIMEOUT,
        via=f"docker image {SEMGREP_IMAGE}, repository mounted read-only",
    )


def _docker_running() -> bool:
    try:
        completed = subprocess.run(
            ["docker", "info"], text=True, capture_output=True, timeout=30, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return completed.returncode == 0


def _run_scanner(
    repo_root: Path,
    executable: str,
    command: list[str],
    *,
    tool: str | None = None,
    timeout: int = SCANNER_TIMEOUT,
    via: str | None = None,
) -> str:
    tool = tool or executable
    if shutil.which(executable) is None:
        return f"SCANNER: SKIPPED\nTool: {tool}\nReason: executable not available\n"
    try:
        completed = subprocess.run(
            command,
            cwd=repo_root,
            text=True,
            encoding="utf-8",  # scanners print UTF-8; the Windows default (cp1252) cannot read it
            errors="replace",
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"SCANNER: SKIPPED\nTool: {tool}\nReason: {error}\n"
    via_line = f"Via: {via}\n" if via else ""
    return (
        f"SCANNER: {'PASS' if completed.returncode == 0 else 'FAIL'}\n"
        f"Tool: {tool}\n"
        f"{via_line}"
        f"Exit code: {completed.returncode}\n\n"
        f"{(completed.stdout or '').rstrip()}\n"
        f"{(completed.stderr or '').rstrip()}\n"
    )


SECRET_SCAN_SUFFIXES = {".py", ".toml", ".json", ".md", ".yaml", ".yml", ".txt", ".cfg", ".ini"}
SECRET_SCAN_MAX_BYTES = 1_000_000
# A real secret has a recognizable shape or a literal value. Merely naming a variable
# (`GOOGLE_API_KEY` in a README, a docstring or a test) is not a secret.
SECRET_RULES = (
    ("Google API key", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    (
        "hard-coded credential",
        re.compile(
            r"""(?i)\b[A-Z0-9_]*(?:API_?KEY|SECRET|TOKEN|PASSWORD|PASSWD)[A-Z0-9_]*"""
            r"""\s*[:=]\s*["']([^"'\s]{12,})["']"""
        ),
    ),
)
PLACEHOLDER_WORDS = ("your", "example", "placeholder", "changeme", "xxxx", "dummy", "<", "...")


def secret_scan(repo_root: Path = ROOT) -> str:
    """Pattern-based scan of tracked and not-yet-committed files (git-ignored files skipped).

    The report names file, line and rule but never prints the value, so the evidence file
    and the prompts that include it cannot leak what they are warning about. It is a
    pattern scan, not a replacement for a dedicated secret scanner.
    """
    listing = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=repo_root,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    if listing.returncode != 0:
        return f"SECRET SCAN: SKIPPED\nReason: not a git repository ({listing.stderr.strip()})\n"

    found = []
    scanned = 0
    for name in sorted(set(listing.stdout.splitlines())):
        path = repo_root / name
        if Path(name).name == ".env":
            found.append(f"{name}: environment file is tracked by git")
        if path.suffix not in SECRET_SCAN_SUFFIXES or not path.is_file():
            continue
        if path.stat().st_size > SECRET_SCAN_MAX_BYTES:
            continue
        scanned += 1
        found += _secret_findings(name, path)

    if not found:
        return (
            "SECRET SCAN: PASS\n"
            f"Checked {scanned} text files against {len(SECRET_RULES)} patterns.\n"
        )
    return (
        "SECRET SCAN: FAIL\nPotential secrets (values are never printed):\n"
        + "\n".join(found)
        + "\n"
    )


def _secret_findings(name: str, path: Path) -> list[str]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    found = []
    for number, line in enumerate(lines, start=1):
        for rule, pattern in SECRET_RULES:
            match = pattern.search(line)
            if match and not _is_placeholder(match):
                found.append(f"{name}:{number}: {rule}")
    return found


def _is_placeholder(match: re.Match) -> bool:
    value = match.group(1) if match.groups() else ""
    return any(word in value.lower() for word in PLACEHOLDER_WORDS)


def _git_diff_text() -> str:
    """The Coder's change as the reviewers see it, including the files it just created.

    A plain ``git diff HEAD`` hides new untracked files, so a reviewer would never see the
    new tests or modules; ``tools.get_git_diff`` appends them.
    """
    return diff_text(tools.get_git_diff)
