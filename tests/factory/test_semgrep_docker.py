"""Tests for running Semgrep in Docker when it is not installed (native Windows).

Semgrep cannot run on native Windows, so every run there reported SCANNER: SKIPPED and the
Security evidence had no SAST. The scanner now falls back to the official container, mounted
read-only. subprocess and the PATH are replaced: no container is started."""

import subprocess
from pathlib import Path

import pytest

from factory_app import review_runner


class Calls:
    """Records every command and answers like a machine with the given tools."""

    def __init__(self, tools, docker_up=True, semgrep_exit=0, semgrep_out='{"results": []}'):
        self.tools = tools
        self.docker_up = docker_up
        self.semgrep_exit = semgrep_exit
        self.semgrep_out = semgrep_out
        self.commands = []

    def which(self, name):
        return f"/usr/bin/{name}" if name in self.tools else None

    def run(self, command, **kwargs):
        self.commands.append(command)
        if command[:2] == ["docker", "info"]:
            code = 0 if self.docker_up else 1
            return subprocess.CompletedProcess(command, code, "", "")
        return subprocess.CompletedProcess(command, self.semgrep_exit, self.semgrep_out, "")


@pytest.fixture
def machine(monkeypatch):
    def install(*tools, **options):
        calls = Calls(tools, **options)
        monkeypatch.setattr(review_runner.shutil, "which", calls.which)
        monkeypatch.setattr(review_runner.subprocess, "run", calls.run)
        return calls

    return install


REPO = Path("/work/campusflow")


def test_an_installed_semgrep_is_used_as_before(machine):
    calls = machine("semgrep")

    report = review_runner.run_semgrep(REPO)

    assert calls.commands[0][0] == "semgrep"
    assert report.startswith("SCANNER: PASS")
    assert not any(command[0] == "docker" for command in calls.commands)


def test_without_semgrep_the_official_container_runs_with_a_read_only_mount(machine):
    calls = machine("docker")

    report = review_runner.run_semgrep(REPO)

    command = calls.commands[-1]
    assert command[:3] == ["docker", "run", "--rm"]
    assert f"{REPO}:/src:ro" in command and "semgrep/semgrep" in command
    assert "--metrics" in command and "off" in command and "--json" in command
    assert report.startswith("SCANNER: PASS") and "Tool: semgrep" in report
    assert "docker" in report.lower()  # the evidence says it ran in a container


def test_the_container_scans_the_code_not_the_environment_or_the_evidence(machine):
    calls = machine("docker")

    review_runner.run_semgrep(REPO)

    command = calls.commands[-1]
    for path in ("campusflow", "factory_app", "scripts"):
        assert path in command
    for ignored in (".venv", "runs", "tests"):
        assert ignored not in command


def test_findings_make_the_scan_fail_like_the_local_tool(machine):
    machine("docker", semgrep_exit=1, semgrep_out='{"results": [{"check_id": "x"}]}')

    report = review_runner.run_semgrep(REPO)

    assert report.startswith("SCANNER: FAIL") and '"check_id": "x"' in report


def test_docker_that_is_installed_but_not_running_is_explicit_skipped_evidence(machine):
    calls = machine("docker", docker_up=False)

    report = review_runner.run_semgrep(REPO)

    assert report.startswith("SCANNER: SKIPPED") and "not running" in report
    assert not any(command[:2] == ["docker", "run"] for command in calls.commands)


def test_neither_semgrep_nor_docker_is_explicit_skipped_evidence(machine):
    machine()

    report = review_runner.run_semgrep(REPO)

    assert report.startswith("SCANNER: SKIPPED")
    assert "semgrep" in report and "docker" in report.lower()


def test_a_container_that_cannot_start_is_skipped_not_a_crash(monkeypatch, machine):
    machine("docker")

    def broken(command, **kwargs):
        if command[:2] == ["docker", "info"]:
            return subprocess.CompletedProcess(command, 0, "", "")
        raise subprocess.TimeoutExpired(command, 1)

    monkeypatch.setattr(review_runner.subprocess, "run", broken)

    report = review_runner.run_semgrep(REPO)

    assert report.startswith("SCANNER: SKIPPED")


def test_run_scanners_uses_the_semgrep_runner_for_its_evidence_file(monkeypatch):
    passing = "SCANNER: PASS\nTool: x\n"
    monkeypatch.setattr(review_runner, "run_semgrep", lambda repo_root: passing)
    monkeypatch.setattr(review_runner, "_run_scanner", lambda *args: passing)
    monkeypatch.setattr(review_runner, "secret_scan", lambda repo_root: "SECRET SCAN: PASS\n")

    results = review_runner.run_scanners(REPO)

    assert results["07a-semgrep.txt"].startswith("SCANNER: PASS")
    assert set(results) == {"07a-semgrep.txt", "07b-pip-audit.txt", "07c-secret-scan.txt"}


def test_scanner_output_is_read_as_utf8_and_never_crashes_on_missing_output(monkeypatch, machine):
    """The first real run on Windows died decoding a UTF-8 byte with cp1252."""
    seen = {}

    def run(command, **kwargs):
        seen.update(kwargs)
        return subprocess.CompletedProcess(command, 0, None, None)  # output that failed to decode

    machine("semgrep")
    monkeypatch.setattr(review_runner.subprocess, "run", run)

    report = review_runner.run_semgrep(REPO)

    assert seen["encoding"] == "utf-8" and seen["errors"] == "replace"
    assert report.startswith("SCANNER: PASS")


# --- scans added after the fact ------------------------------------------------------------------


def load_backfill_script():
    import importlib.util

    path = Path(__file__).resolve().parents[2] / "scripts" / "backfill_semgrep.py"
    spec = importlib.util.spec_from_file_location("backfill_semgrep_script", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_backfill_is_labelled_and_leaves_the_original_scan_alone(tmp_path):
    script = load_backfill_script()
    folder = tmp_path / "runs" / "CR-001"
    folder.mkdir(parents=True)
    (folder / "factory-state.json").write_text("{}", encoding="utf-8")
    (folder / "07a-semgrep.txt").write_text("SCANNER: SKIPPED\n", encoding="utf-8")

    report = "SCANNER: PASS\nTool: semgrep\n"
    written = script.backfill(["CR-001"], report, "abc123", tmp_path / "runs")

    text = written[0].read_text(encoding="utf-8")
    assert written[0].name == "07a-semgrep-backfill.txt"
    assert text.startswith("BACKFILL: this scan was made after the run")
    assert "Commit: abc123" in text and "later runs" in text and "SCANNER: PASS" in text
    assert (folder / "07a-semgrep.txt").read_text(encoding="utf-8") == "SCANNER: SKIPPED\n"


def test_a_backfill_for_a_run_that_does_not_exist_is_refused(tmp_path):
    script = load_backfill_script()

    with pytest.raises(SystemExit, match="run not found"):
        script.backfill(["CR-404"], "SCANNER: PASS\n", "abc", tmp_path / "runs")
