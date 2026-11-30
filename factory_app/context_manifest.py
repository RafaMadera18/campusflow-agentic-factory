"""The context manifest: what every agent was given and what it read.

Context engineering is graded, and "we do not send the whole repository" needs evidence.
For every agent call the runner records, in ``runs/<CR-ID>/context-manifest.json``:

* the sections of the prompt (``<git_diff>``, ``<docs/REQUIREMENTS.md>``...) with their sizes;
* the session state handed to the agent, with sizes;
* the files the agent read through its tools, and the files it wrote.

Only names and sizes are stored, never the text, so the manifest is safe to keep with the
other evidence and cheap to show in a defense (``scripts/show_context.py``).
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

MANIFEST_FILE = "context-manifest.json"
SECTION = re.compile(
    r"<(?P<name>[\w./-]+)(?P<attrs>[^>]*)>\n(?P<body>.*?)\n</(?P=name)>", re.DOTALL
)
SOURCE_ATTRIBUTE = re.compile(r'source="([^"]*)"')


def sections_of(prompt: str) -> list[dict]:
    """The tagged blocks of a prompt, in order, with their size in characters."""
    sections = []
    for match in SECTION.finditer(prompt):
        name = match.group("name")
        source = SOURCE_ATTRIBUTE.search(match.group("attrs"))
        if source:
            name = f"{name}: {source.group(1)}"
        sections.append({"name": name, "chars": len(match.group("body"))})
    return sections


def instruction_chars(prompt: str, sections: list[dict]) -> int:
    """Characters of the prompt outside the tagged sections: the instructions themselves."""
    return len(prompt) - sum(section["chars"] for section in sections)


def record_call(
    folder: Path,
    stage: str,
    prompt: str,
    state: dict,
    reads: list[dict],
    writes: list[dict],
) -> None:
    """Append one entry to the manifest of the run (names and sizes only)."""
    sections = sections_of(prompt)
    entry = {
        "stage": stage,
        "at": datetime.now(timezone.utc).isoformat(),
        "prompt_chars": len(prompt),
        "instruction_chars": instruction_chars(prompt, sections),
        "sections": sections,
        "state": {key: len(str(value)) for key, value in state.items()},
        "files_read": reads,
        "files_written": [write["path"] for write in writes],
    }
    manifest = load(folder)
    manifest["calls"].append(entry)
    (Path(folder) / MANIFEST_FILE).write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def load(folder: Path) -> dict:
    path = Path(folder) / MANIFEST_FILE
    if not path.is_file():
        return {"calls": []}
    return json.loads(path.read_text(encoding="utf-8"))


def render(folder: Path) -> str:
    """A readable table of the manifest, for the terminal and for the evidence summary."""
    calls = load(folder)["calls"]
    if not calls:
        return "No context was recorded for this run (no agent has been called yet).\n"
    lines = [
        "| Stage | Prompt chars | Instructions | Sections | Files read | Files written |",
        "|---|---|---|---|---|---|",
    ]
    for call in calls:
        sections = ", ".join(f"{s['name']} ({s['chars']})" for s in call["sections"]) or "-"
        read = ", ".join(f"{f['path']} ({f['chars']})" for f in call["files_read"]) or "-"
        written = ", ".join(call["files_written"]) or "-"
        lines.append(
            f"| {call['stage']} | {call['prompt_chars']} | {call['instruction_chars']} | "
            f"{sections} | {read} | {written} |"
        )
    return "\n".join(lines) + "\n"
