"""Tests for the checks before a live demonstration. Nothing is called or changed."""

from pathlib import Path

from factory_app import preflight
from factory_app.preflight import FAIL, OK, WARN


def test_the_key_is_found_by_either_name_and_its_value_is_never_shown():
    check = preflight.key_is_set({"GEMINI_API_KEY": "AIzaSECRETVALUE"})

    assert check.status == OK and "GEMINI_API_KEY" in check.detail
    assert "SECRET" not in check.detail


def test_a_missing_or_blank_key_fails_with_what_to_do():
    for environ in ({}, {"GOOGLE_API_KEY": "  "}):
        check = preflight.key_is_set(environ)
        assert check.status == FAIL and ".env" in check.detail


def test_a_tracked_env_file_fails():
    assert preflight.key_is_not_tracked(["README.md", ".env"]).status == FAIL
    assert preflight.key_is_not_tracked(["README.md", ".env.example"]).status == OK


def test_the_demo_starts_from_main_without_modified_files():
    assert preflight.working_tree_is_clean([], "main").status == OK
    assert preflight.working_tree_is_clean(["?? runs/CR-006/"], "main").status == OK
    assert preflight.working_tree_is_clean([" M campusflow/service.py"], "main").status == WARN
    assert preflight.working_tree_is_clean([], "cr/CR-002").status == WARN


def test_docker_is_checked_in_the_order_it_fails():
    assert "SKIPPED" in preflight.docker_is_ready(False, False, []).detail
    assert "start Docker" in preflight.docker_is_ready(True, False, []).detail
    assert "docker pull" in preflight.docker_is_ready(True, True, ["python:3.13"]).detail
    ready = preflight.docker_is_ready(True, True, ["semgrep/semgrep:latest"])
    assert ready.status == OK


def test_missing_cassettes_are_a_warning_naming_them(tmp_path):
    (tmp_path / "cr-001.json").write_text("{}", encoding="utf-8")

    check = preflight.cassettes_are_present(tmp_path, ("cr-001", "cr-002"))

    assert check.status == WARN and "cr-002" in check.detail and "cr-001" not in check.detail


def test_a_taken_run_folder_fails_and_no_id_is_fine(tmp_path):
    (tmp_path / "CR-006").mkdir()

    assert preflight.runs_are_not_in_the_way(tmp_path, "cr-006").status == FAIL
    assert preflight.runs_are_not_in_the_way(tmp_path, "CR-007").status == OK
    assert preflight.runs_are_not_in_the_way(tmp_path, None).status == OK


def test_the_first_model_that_answers_is_the_one_to_use_and_the_rest_are_not_asked():
    asked = []

    def ask(model):
        asked.append(model)
        return "503 UNAVAILABLE" if model == "a" else None

    checks = preflight.model_that_answers(ask, ("a", "b", "c"))

    assert asked == ["a", "b"]
    assert [c.status for c in checks] == [WARN, OK] and "FACTORY_MODEL=b" in checks[1].detail
    assert "saturated" in checks[0].detail


def test_a_spent_daily_quota_is_explained():
    checks = preflight.model_that_answers(lambda model: "429 RESOURCE_EXHAUSTED ...", ("a",))

    assert "quota spent" in checks[0].detail


def test_when_no_model_answers_it_fails_and_points_to_the_cassettes():
    checks = preflight.model_that_answers(lambda model: "503", ("a", "b"))

    assert checks[-1].status == FAIL and "cassettes" in checks[-1].detail


def test_the_worst_status_wins():
    checks = [preflight.Check("a", OK, ""), preflight.Check("b", WARN, "")]

    assert preflight.worst(checks) == WARN
    assert preflight.worst([*checks, preflight.Check("c", FAIL, "")]) == FAIL
    assert preflight.worst([]) == OK


def test_the_script_runs_without_a_model_call():
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[2]
    done = subprocess.run(
        [sys.executable, str(root / "scripts" / "preflight.py")],
        cwd=root, capture_output=True, text=True, check=False, timeout=120,
    )

    assert "API key" in done.stdout and "Cassettes" in done.stdout
