"""Tests for the deterministic guard against weakened tests (real git, throwaway repo)."""

import subprocess
import textwrap

import pytest

from factory_app import weakening_guard

BASE_TESTS = textwrap.dedent(
    """
    import pytest


    def test_capacity_is_enforced():
        assert 1 + 1 == 2
        assert "a" in "abc"


    def test_missing_event_is_reported():
        with pytest.raises(KeyError):
            {}["missing"]


    @pytest.mark.xfail(reason="known gap")
    def test_known_gap():
        assert False
    """
)


def _git(root, *args):
    return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, check=False)


@pytest.fixture
def repo(tmp_path):
    """A git repository whose HEAD already contains one test file."""
    root = tmp_path / "repo"
    (root / "tests").mkdir(parents=True)
    (root / "tests" / "test_rules.py").write_text(BASE_TESTS, encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "factory@example.com")
    _git(root, "config", "user.name", "Factory")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "base")
    return root


def edit(repo, new_text, name="test_rules.py"):
    (repo / "tests" / name).write_text(textwrap.dedent(new_text), encoding="utf-8")


def violations_of(repo):
    return weakening_guard.find_weakened_tests(repo)


# --- nothing changed, or changed legitimately -------------------------------------------


def test_an_untouched_repository_has_no_violations(repo):
    assert violations_of(repo) == []


def test_new_tests_and_stronger_assertions_are_welcome(repo):
    edit(repo, BASE_TESTS.replace('assert "a" in "abc"', 'assert "a" in "abc"\n    assert True'))
    edit(repo, "def test_waitlist():\n    assert 1\n", name="test_waitlist.py")

    assert violations_of(repo) == []


def test_fixing_a_known_gap_by_removing_its_xfail_is_not_weakening(repo):
    # CR-003: the xfail test becomes a normal, passing test.
    fixed = BASE_TESTS.replace('@pytest.mark.xfail(reason="known gap")\n', "")
    edit(repo, fixed.replace("    assert False", "    assert True"))

    assert violations_of(repo) == []


def test_replacing_raises_with_asserts_keeps_the_assertion_count(repo):
    # CR-001 legitimately turns "a full event raises" into "a full event is waitlisted".
    edit(
        repo,
        BASE_TESTS.replace(
            'with pytest.raises(KeyError):\n        {}["missing"]',
            'assert {}.get("missing") is None',
        ),
    )

    assert violations_of(repo) == []


# --- the ways a Coder could cheat ---------------------------------------------------------


def test_replacing_a_test_with_assert_true_is_caught(repo):
    edit(repo, "def test_capacity_is_enforced():\n    assert True\n")

    violations = "\n".join(violations_of(repo))

    assert "test_capacity_is_enforced" in violations and "assertions" in violations
    assert "test_missing_event_is_reported" in violations  # it vanished as well


def test_removing_a_single_assertion_is_caught(repo):
    edit(repo, BASE_TESTS.replace('    assert "a" in "abc"\n', ""))

    violations = violations_of(repo)

    assert len(violations) == 1
    assert "test_capacity_is_enforced" in violations[0]
    assert "2 -> 1" in violations[0]


def test_deleting_a_test_function_is_caught(repo):
    edit(repo, BASE_TESTS.split("def test_missing_event_is_reported")[0])

    violations = "\n".join(violations_of(repo))

    assert "test_missing_event_is_reported" in violations
    assert "removed or renamed" in violations


def test_deleting_a_whole_test_file_is_caught(repo):
    (repo / "tests" / "test_rules.py").unlink()

    assert violations_of(repo) == ["tests/test_rules.py: the test file was deleted"]


@pytest.mark.parametrize(
    "marker",
    [
        "@pytest.mark.skip(reason='later')",
        "@pytest.mark.xfail",
        "@pytest.mark.skipif(True, reason='later')",
    ],
)
def test_adding_a_skip_or_xfail_marker_is_caught(repo, marker):
    edit(
        repo,
        BASE_TESTS.replace(
            "def test_capacity_is_enforced", f"{marker}\ndef test_capacity_is_enforced"
        ),
    )

    assert "skip/xfail" in "\n".join(violations_of(repo))


def test_skipping_from_inside_a_test_is_caught(repo):
    skipping = '    pytest.skip("flaky")\n    assert "a" in "abc"'
    edit(repo, BASE_TESTS.replace('    assert "a" in "abc"', skipping))

    assert any("skip/xfail" in line for line in violations_of(repo))


def test_a_new_test_file_that_skips_is_caught(repo):
    edit(repo, "import pytest\n\n@pytest.mark.skip\ndef test_new():\n    assert 1\n", "test_new.py")

    violations = violations_of(repo)

    assert violations and "tests/test_new.py" in violations[0]


def test_a_test_file_that_no_longer_parses_is_caught(repo):
    edit(repo, "def test_capacity_is_enforced(:\n")

    assert any("cannot be parsed" in line for line in violations_of(repo))


def test_without_a_git_baseline_the_guard_fails_closed(tmp_path):
    (tmp_path / "tests").mkdir()

    violations = weakening_guard.find_weakened_tests(tmp_path)

    assert violations and "cannot compare" in violations[0]
