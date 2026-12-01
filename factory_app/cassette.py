"""Record and replay agent responses, and keep real model calls opt-in.

Gemini costs money, so the factory never reaches it by accident. Every agent function made
by ``adk_runtime.make_agent_fn`` goes through ``wrap_agent``, which has three modes chosen
with ``FACTORY_AGENT_MODE``:

* ``live`` (default): call Gemini. Refused unless ``FACTORY_ALLOW_LIVE=1`` is set.
* ``record``: call Gemini like ``live`` and save the answer in ``cassettes/<name>.json``.
* ``replay``: answer from the cassette. It never calls the model, so it is free and needs no
  key, which makes it the way to rehearse a defense or compare two versions of the factory.

A cassette is picked with ``FACTORY_CASSETTE`` (default ``default``). Replay finds a recorded
answer by agent name and a fingerprint of the prompt (digits ignored, so a timing such as
"0.31s" does not matter). A prompt that really changed is a loud ``CassetteMismatch``, never a
wrong answer. The file stores a fingerprint of the prompt, not the prompt itself.

An agent also acts through tools. The cassette stores the files a Coder or Test Analyst wrote
and the files any agent read; replay writes the files again, through the same least-privilege
tools, and re-logs the reads for the context manifest.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path

from . import tools

ROOT = Path(__file__).resolve().parents[1]

MODE_ENV = "FACTORY_AGENT_MODE"
ALLOW_ENV = "FACTORY_ALLOW_LIVE"
NAME_ENV = "FACTORY_CASSETTE"
MODES = ("live", "record", "replay")
WRITE_TOOLS = ("write_coder_file", "write_test_file")

AgentFn = Callable[[str, dict], str]
logger = logging.getLogger(__name__)
_live_calls = 0
_models_used: set[str] = set()


class CassetteError(Exception):
    """A cassette could not be read, matched or replayed."""


class LiveCallsNotAllowed(CassetteError):
    """A real Gemini call was attempted without the explicit switch."""


class CassetteMismatch(CassetteError):
    """The prompt no longer matches anything that was recorded."""


def live_calls() -> int:
    """How many real model calls (live or record) this process has made."""
    return _live_calls


def reset_live_calls() -> None:
    global _live_calls
    _live_calls = 0
    _models_used.clear()


def summary_line() -> str:
    """One line for the end of a script, so nobody is surprised by what a run cost."""
    if _live_calls:
        models = ", ".join(sorted(_models_used)) or "unknown model"
        return f"Gemini agent sessions started in this run: {_live_calls} (model: {models})"
    return "No Gemini calls were made in this run."


def wrap_agent(
    agent_name: str,
    live_fn: AgentFn,
    environ: Mapping[str, str] | None = None,
    root: Path = ROOT,
    model: str = "",
) -> AgentFn:
    """Return the agent function to give a runner: live, recording or replaying."""
    environ = os.environ if environ is None else environ
    mode = environ.get(MODE_ENV, "live").strip().lower()
    if mode not in MODES:
        raise CassetteError(f"{MODE_ENV}={mode!r} is not a mode; use one of {list(MODES)}")
    path = Path(root) / "cassettes" / f"{environ.get(NAME_ENV, 'default').strip()}.json"
    used: set[int] = set()  # recorded calls this wrapper already replayed

    def ask(prompt: str, state: dict) -> str:
        if mode == "replay":
            return _replay(path, agent_name, prompt, state, used)
        _require_switch(environ, agent_name, mode)
        _count_live_call(agent_name, mode, model)
        if mode == "live":
            return live_fn(prompt, state)
        # Only what this call did: the logs are not cleared, the runner reads them afterwards.
        reads_before, writes_before = len(tools.READ_LOG), len(tools.WRITE_LOG)
        response = live_fn(prompt, state)
        reads = tools.READ_LOG[reads_before:]
        writes = tools.WRITE_LOG[writes_before:]
        _record(path, agent_name, model, prompt, state, response, writes, reads)
        return response

    return ask


def _require_switch(environ: Mapping[str, str], agent_name: str, mode: str) -> None:
    if environ.get(ALLOW_ENV, "").strip() != "1":
        raise LiveCallsNotAllowed(
            f"{agent_name}: a {mode} call would use Gemini, which costs money. Nothing was "
            f"called. Set {ALLOW_ENV}=1 to allow it, or use {MODE_ENV}=replay with a recorded "
            "cassette (free)."
        )


def _count_live_call(agent_name: str, mode: str, model: str) -> None:
    global _live_calls
    _live_calls += 1
    if model:
        _models_used.add(model)
    logger.warning(
        "[gemini] %s (%s): %s call #%s", agent_name, model or "unknown model", mode, _live_calls
    )


# --- storage ---------------------------------------------------------------------------------
def fingerprint(prompt: str) -> str:
    """Hash of the prompt with every number blanked, so timings and counters do not matter."""
    return hashlib.sha256(re.sub(r"\d+", "#", prompt).encode("utf-8")).hexdigest()


def _load(path: Path) -> dict:
    if not path.is_file():
        return {"version": 1, "calls": []}
    return json.loads(path.read_text(encoding="utf-8"))


def _record(
    path: Path,
    agent_name: str,
    model: str,
    prompt: str,
    state: dict,
    response: str,
    writes: list[dict],
    reads: list[dict],
) -> None:
    cassette = _load(path)
    cassette["calls"].append(
        {
            "agent": agent_name,
            "model": model,
            "fingerprint": fingerprint(prompt),
            "prompt_chars": len(prompt),
            "state_keys": sorted(state),
            "response": response,
            "writes": writes,
            "reads": reads,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cassette, indent=2), encoding="utf-8")


def _replay(path: Path, agent_name: str, prompt: str, state: dict, used: set[int]) -> str:
    if not path.is_file():
        raise CassetteError(
            f"no cassette at {path}. Record one first with {MODE_ENV}=record and {ALLOW_ENV}=1 "
            "(that calls Gemini and costs money)."
        )
    calls = _load(path)["calls"]
    wanted = fingerprint(prompt)
    matches = [
        index
        for index, call in enumerate(calls)
        if call["agent"] == agent_name and call["fingerprint"] == wanted
    ]
    if not matches:
        raise CassetteMismatch(
            f"{agent_name}: this prompt is not in {path.name}; the run is no longer the one that "
            f"was recorded. Re-recording ({MODE_ENV}=record) would call Gemini and cost money."
        )
    unused = [index for index in matches if index not in used]
    chosen = unused[0] if unused else matches[-1]  # past the end, keep repeating the last answer
    used.add(chosen)
    call = calls[chosen]
    _replay_side_effects(call)
    return call["response"]


def _replay_side_effects(call: dict) -> None:
    for write in call.get("writes", []):
        if write["tool"] not in WRITE_TOOLS:
            raise CassetteError(f"{write['tool']!r} is not a write tool; the cassette was altered")
        outcome = getattr(tools, write["tool"])(write["path"], write["content"])
        if not outcome["ok"]:
            raise CassetteError(f"replayed write refused for {write['path']}: {outcome['error']}")
    tools.READ_LOG.extend(call.get("reads", []))
