"""Show what each agent of a run was given and what it read (names and sizes, never text).

Usage: python scripts/show_context.py CR-001

Reads runs/<CR-ID>/context-manifest.json, which every runner fills as it calls an agent.
Costs nothing: it calls no model.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/show_context.py` import factory_app

from factory_app import context_manifest, run_state  # noqa: E402


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/show_context.py CR-001")
    change_id = sys.argv[1].strip().upper()
    folder = run_state.run_folder(change_id)
    if not folder.is_dir():
        raise SystemExit(f"Run not found: {change_id}")
    print(context_manifest.render(folder))


if __name__ == "__main__":
    main()
