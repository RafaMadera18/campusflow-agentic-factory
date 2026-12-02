"""Checks to run before a live demonstration of the factory.

The defense runs the factory live on a Change Request nobody prepared. What goes wrong on that
day is rarely the code: a key that is not set, Docker switched off, a model answering 503, a daily
quota already spent. Each check here answers one such question with OK, WARN or FAIL and says
what to do. The functions take what they need as arguments, so the tests change nothing and call
no model; ``scripts/preflight.py`` wires them to the real machine.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

OK, WARN, FAIL = "OK", "WARN", "FAIL"
KEY_NAMES = ("GOOGLE_API_KEY", "GEMINI_API_KEY")
FALLBACK_MODELS = ("gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite")
CASSETTES_FOR_DEMO = ("cr-001", "cr-002", "cr-003-v2", "cr-005")
SEMGREP_IMAGE = "semgrep/semgrep"


@dataclass(frozen=True)
class Check:
    name: str
    status: str
    detail: str


def key_is_set(environ: Mapping[str, str]) -> Check:
    """A key is present. Its value is never printed."""
    for name in KEY_NAMES:
        if environ.get(name, "").strip():
            return Check("API key", OK, f"{name} is set")
    return Check("API key", FAIL, f"set {KEY_NAMES[0]} in .env (Google AI Studio key)")


def key_is_not_tracked(tracked_files: Iterable[str]) -> Check:
    leaked = [name for name in tracked_files if Path(name).name == ".env"]
    if leaked:
        return Check("Key not in git", FAIL, f"{leaked[0]} is tracked by git")
    return Check("Key not in git", OK, ".env is not tracked")


def working_tree_is_clean(status_lines: list[str], branch: str) -> Check:
    code = [line for line in status_lines if not line.startswith("??")]
    if branch != "main":
        return Check("Git", WARN, f"on branch {branch!r}; start the demo from main")
    if code:
        return Check("Git", WARN, f"{len(code)} modified file(s); commit or stash them first")
    return Check("Git", OK, "main, no modified tracked files")


def docker_is_ready(
    docker_found: bool, docker_running: bool, images: list[str]
) -> Check:
    """Semgrep needs Docker on Windows, and the image is large: pull it before the demo."""
    if not docker_found:
        return Check("Semgrep (Docker)", WARN, "docker not found: the SAST scan will be SKIPPED")
    if not docker_running:
        return Check("Semgrep (Docker)", WARN, "start Docker Desktop, or the scan is SKIPPED")
    if not any(image.startswith(SEMGREP_IMAGE) for image in images):
        pull = f"run `docker pull {SEMGREP_IMAGE}` now; the first pull is slow"
        return Check("Semgrep (Docker)", WARN, pull)
    return Check("Semgrep (Docker)", OK, f"{SEMGREP_IMAGE} is available")


def cassettes_are_present(cassette_dir: Path, names: Iterable[str] = CASSETTES_FOR_DEMO) -> Check:
    missing = [name for name in names if not (Path(cassette_dir) / f"{name}.json").is_file()]
    if missing:
        return Check("Cassettes", WARN, f"missing: {', '.join(missing)} (the fallback demo)")
    return Check("Cassettes", OK, "the recorded runs are there for the fallback")


def runs_are_not_in_the_way(runs_dir: Path, change_id: str | None) -> Check:
    """`start_run.py` refuses a CR that already has a folder."""
    if change_id and (Path(runs_dir) / change_id.upper()).exists():
        return Check("Run folder", FAIL, f"runs/{change_id.upper()} exists; use another id")
    return Check("Run folder", OK, "free")


def model_that_answers(
    ask: Callable[[str], str | None], models: Iterable[str] = FALLBACK_MODELS
) -> list[Check]:
    """Ask each model for one word. ``ask`` returns None when it answered, else the reason.

    Costs one request per model tried, and stops at the first that answers: that is the one to
    put in ``FACTORY_MODEL``.
    """
    checks = []
    for model in models:
        failure = ask(model)
        if failure is None:
            checks.append(Check(f"Model {model}", OK, f"answers: use FACTORY_MODEL={model}"))
            break
        checks.append(Check(f"Model {model}", WARN, _short(failure)))
    else:
        checks.append(Check("Models", FAIL, "none answered: rehearse with the cassettes instead"))
    return checks


def _short(reason: str) -> str:
    if re.search(r"\b429\b|RESOURCE_EXHAUSTED", reason):
        return "429: quota spent (the free daily limit is per model)"
    if re.search(r"\b503\b|UNAVAILABLE", reason):
        return "503: saturated right now"
    return reason[:100]


def worst(checks: Iterable[Check]) -> str:
    statuses = {check.status for check in checks}
    return FAIL if FAIL in statuses else WARN if WARN in statuses else OK
