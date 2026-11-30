"""Tests for the pattern-based secret scan (real git, throwaway repo)."""

import subprocess

import pytest

from factory_app import review_runner

# The fixtures below are built from pieces on purpose: if this file contained them as plain
# literals, the secret scan would (correctly) flag the test file itself.
FAKE_GOOGLE_KEY = "AIza" + "A" * 35  # shaped like a Google API key, obviously not a real one
PRIVATE_KEY_HEADER = "-----BEGIN RSA " + "PRIVATE KEY-----"


def quoted(value, quote='"'):
    return f"{quote}{value}{quote}"


PASSWORD_LINE = "DB_PASSWORD = " + quoted("hunter2" * 2) + "\n"
TOKEN_LINE = "api_token: " + quoted("abcdefgh" + "ijkl1234", "'") + "\n"


def _git(root, *args):
    return subprocess.run(["git", *args], cwd=root, text=True, capture_output=True, check=False)


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (root / ".gitignore").write_text(".env\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "factory@example.com")
    _git(root, "config", "user.name", "Factory")
    return root


def write(repo, relative, text):
    path = repo / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# --- things that merely mention a key must not fail the scan ----------------------------


def test_documentation_that_names_the_variable_is_not_a_secret(repo):
    write(repo, "README.md", 'Set the key in `.env`:\n\nGOOGLE_API_KEY="..."\n')
    write(repo, "scripts/run.py", 'load_dotenv(".env")  # GOOGLE_API_KEY lives there\n')
    write(repo, "tests/test_env.py", 'assert "GOOGLE_API_KEY" not in diff\n')
    write(repo, ".env.example", 'GOOGLE_API_KEY=""\n')
    _git(repo, "add", ".")

    assert review_runner.secret_scan(repo).startswith("SECRET SCAN: PASS")


def test_the_scanner_own_patterns_do_not_trip_it(repo):
    write(repo, "factory_app/scan.py", "KEY_PATTERN = 'AIza[0-9A-Za-z_-]{35}'\n")
    _git(repo, "add", ".")

    assert review_runner.secret_scan(repo).startswith("SECRET SCAN: PASS")


def test_an_ignored_env_file_is_not_scanned(repo):
    write(repo, ".env", f"GOOGLE_API_KEY={FAKE_GOOGLE_KEY}\n")

    assert review_runner.secret_scan(repo).startswith("SECRET SCAN: PASS")


# --- things that look like real secrets must fail it -------------------------------------


@pytest.mark.parametrize(
    ("relative", "text", "rule"),
    [
        ("campusflow/config.py", f'KEY = "{FAKE_GOOGLE_KEY}"\n', "Google API key"),
        ("docs/notes.md", PRIVATE_KEY_HEADER + "\nabc\n", "private key"),
        ("campusflow/db.py", PASSWORD_LINE, "hard-coded credential"),
        ("campusflow/api.py", TOKEN_LINE, "hard-coded credential"),
    ],
)
def test_real_looking_secrets_fail_the_scan(repo, relative, text, rule):
    write(repo, relative, text)
    _git(repo, "add", ".")

    report = review_runner.secret_scan(repo)

    assert report.startswith("SECRET SCAN: FAIL")
    assert f"{relative}:1" in report and rule in report


def test_the_report_never_prints_the_secret_itself(repo):
    write(repo, "campusflow/config.py", f'KEY = "{FAKE_GOOGLE_KEY}"\n')
    _git(repo, "add", ".")

    report = review_runner.secret_scan(repo)

    assert FAKE_GOOGLE_KEY not in report  # evidence files and prompts must stay clean


def test_a_secret_in_a_file_the_coder_just_created_is_found(repo):
    # The Coder's work is untracked: the scan must not only look at committed files.
    write(repo, "campusflow/new_module.py", f'KEY = "{FAKE_GOOGLE_KEY}"\n')

    assert review_runner.secret_scan(repo).startswith("SECRET SCAN: FAIL")


def test_a_tracked_env_file_is_a_finding(repo):
    write(repo, ".env", "NOTHING_SECRET=1\n")
    _git(repo, "add", "-f", ".env")

    report = review_runner.secret_scan(repo)

    assert report.startswith("SECRET SCAN: FAIL")
    assert ".env" in report and "tracked" in report


def test_outside_a_git_repository_the_scan_says_it_was_skipped(tmp_path):
    assert review_runner.secret_scan(tmp_path).startswith("SECRET SCAN: SKIPPED")
