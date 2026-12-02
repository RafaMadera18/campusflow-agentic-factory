"""Check the machine before a live demonstration of the factory.

Usage:
  python scripts/preflight.py                # no model call
  python scripts/preflight.py --ping         # also asks the models for one word (a few requests)
  python scripts/preflight.py --cr CR-006    # also checks that runs/CR-006 does not exist yet

Exit code 1 only when something FAILS (no key, the run folder is taken, no model answers).
A WARN is something to fix if you can.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))  # lets `python scripts/preflight.py` import factory_app

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from factory_app import preflight  # noqa: E402


def run(*command: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        command, cwd=ROOT, text=True, encoding="utf-8", errors="replace",
        capture_output=True, check=False, timeout=60,
    )


def git_status() -> tuple[list[str], str]:
    status = run("git", "status", "--porcelain").stdout.splitlines()
    branch = run("git", "branch", "--show-current").stdout.strip()
    return status, branch


def docker_state() -> tuple[bool, bool, list[str]]:
    try:
        run("docker", "--version")
    except (OSError, subprocess.TimeoutExpired):
        return False, False, []
    try:
        running = run("docker", "info").returncode == 0
        images = run("docker", "images", "--format", "{{.Repository}}:{{.Tag}}").stdout.split()
    except (OSError, subprocess.TimeoutExpired):
        return True, False, []
    return True, running, images if running else []


def ask_model(model: str) -> str | None:
    from google import genai

    client = genai.Client()  # keep the reference: a client nobody holds is closed when collected
    try:
        client.models.generate_content(model=model, contents="Reply with one word: ok")
    except Exception as error:  # noqa: BLE001 - any failure is the answer
        return str(error)
    return None


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check the machine before a demonstration.")
    parser.add_argument("--ping", action="store_true", help="ask the models for one word")
    parser.add_argument("--cr", help="the Change Request id you are about to run (CR-006)")
    return parser.parse_args()


def main() -> int:
    args = parse_arguments()
    status, branch = git_status()
    tracked = run("git", "ls-files").stdout.splitlines()
    checks = [
        preflight.key_is_set(os.environ),
        preflight.key_is_not_tracked(tracked),
        preflight.working_tree_is_clean(status, branch),
        preflight.docker_is_ready(*docker_state()),
        preflight.cassettes_are_present(ROOT / "cassettes"),
        preflight.runs_are_not_in_the_way(ROOT / "runs", args.cr),
    ]
    if args.ping:
        if checks[0].status == preflight.FAIL:
            print("Skipping --ping: there is no key to ask with.")
        else:
            checks += preflight.model_that_answers(ask_model)
    for check in checks:
        print(f"{check.status:<5} {check.name}: {check.detail}")
    return 1 if preflight.worst(checks) == preflight.FAIL else 0


if __name__ == "__main__":
    raise SystemExit(main())
