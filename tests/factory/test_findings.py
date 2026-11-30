"""Tests for structured review findings: parsing agent reports and tracking human decisions."""

import pytest

from factory_app import findings
from factory_app.findings import FindingsError, FindingsFormatError

REVIEWER_REPORT = """
## Review
The change keeps the architecture.

FINDING | RF-01 | MUST_FIX | Cancel and promote are not atomic | service.py:60 commits twice
- FINDING | RF-02 | should fix | Missing boundary test | no test for capacity 1 (AC-CR001.2)
`FINDING | RF-03 | OPTIONAL | Naming | helper is called do_it`
"""

SECURITY_REPORT = "No injectable queries.\nFINDINGS: NONE\n"


def parse(text, source="reviewer", **options):
    return findings.parse_report(text, source, **options)


# --- reading what the agents wrote --------------------------------------------------------


def test_finding_lines_are_read_even_with_bullets_backticks_and_spaced_severity():
    parsed = parse(REVIEWER_REPORT)

    assert [f["id"] for f in parsed.findings] == ["RF-01", "RF-02", "RF-03"]
    assert parsed.findings[0] == {
        "id": "RF-01",
        "source": "reviewer",
        "severity": "MUST_FIX",
        "title": "Cancel and promote are not atomic",
        "evidence": "service.py:60 commits twice",
    }
    assert parsed.findings[1]["severity"] == "SHOULD_FIX"  # "should fix" is normalized


def test_an_explicit_none_marker_means_no_findings():
    assert parse(SECURITY_REPORT, "security").findings == []


@pytest.mark.parametrize(
    ("report", "reason"),
    [
        ("Looks good to me!", "neither"),  # silence is not an answer
        ("", "neither"),
        ("FINDINGS: NONE\nFINDING | RF-01 | MUST_FIX | t | e", "contradict"),
        ("FINDING | SEC-01 | MUST_FIX | t | e", "RF-"),  # wrong prefix for the reviewer
        ("FINDING | RF-1 | MUST_FIX | t | e", "RF-"),  # id must have two digits
        ("FINDING | RF-01 | CRITICAL | t | e", "severity"),
        ("FINDING | RF-01 | MUST_FIX | only a title", "FINDING line"),
        ("FINDING | RF-01 | MUST_FIX |  | evidence", "FINDING line"),
        ("FINDING | RF-01 | MUST_FIX | a | b\nFINDING | RF-01 | OPTIONAL | c | d", "duplicate"),
    ],
)
def test_a_report_that_cannot_be_read_fails_closed(report, reason):
    with pytest.raises(FindingsFormatError, match=reason):
        parse(report)


def test_security_ids_use_their_own_prefix():
    parsed = parse("FINDING | SEC-01 | MUST_FIX | IDOR | uses client owner_id", "security")

    assert parsed.findings[0]["id"] == "SEC-01"
    with pytest.raises(FindingsFormatError):
        parse("FINDING | RF-01 | MUST_FIX | t | e", "security")


# --- re-review: rechecks of earlier findings -------------------------------------------------


def test_rechecks_are_read_and_every_expected_one_is_required():
    report = "RECHECK | RF-01 | RESOLVED | now one transaction\nFINDINGS: NONE"

    parsed = parse(report, expected_rechecks=["RF-01"])

    assert parsed.rechecks == {"RF-01": ("RESOLVED", "now one transaction")}
    with pytest.raises(FindingsFormatError, match="RF-02"):
        parse(report, expected_rechecks=["RF-01", "RF-02"])


def test_a_recheck_for_an_unknown_finding_is_refused():
    with pytest.raises(FindingsFormatError, match="RF-09"):
        parse("RECHECK | RF-09 | RESOLVED | x\nFINDINGS: NONE", expected_rechecks=["RF-01"])


def test_a_recheck_needs_a_valid_verdict():
    with pytest.raises(FindingsFormatError, match="verdict"):
        parse("RECHECK | RF-01 | MAYBE | x\nFINDINGS: NONE", expected_rechecks=["RF-01"])


# --- the findings index and the human decisions ----------------------------------------------


def make_index(*ids):
    records = []
    for finding_id in ids:
        parsed = {
            "id": finding_id,
            "source": "reviewer",
            "severity": "MUST_FIX",
            "title": f"title {finding_id}",
            "evidence": "evidence",
        }
        records.append(findings.new_record(parsed, review_round=1))
    return records


def decide(index, finding_id, decision, reason="because"):
    return findings.set_decision(
        index, finding_id, decision, reason, decided_by="Ana", role="reviewer"
    )


def test_new_findings_start_undecided():
    index = make_index("RF-01", "RF-02")

    assert [f["id"] for f in findings.undecided(index)] == ["RF-01", "RF-02"]
    assert findings.authorized(index) == []


def test_only_accepted_and_modified_findings_authorize_a_fix():
    index = make_index("RF-01", "RF-02", "RF-03", "RF-04")
    decide(index, "RF-01", "ACCEPTED")
    decide(index, "RF-02", "MODIFIED", "fix only the commit, not the schema")
    decide(index, "RF-03", "REJECTED", "false positive")
    decide(index, "RF-04", "DEFERRED", "next sprint")

    assert [f["id"] for f in findings.authorized(index)] == ["RF-01", "RF-02"]
    assert findings.undecided(index) == []
    assert index[0]["decision"]["decided_by"] == "Ana"
    assert index[1]["decision"]["reason"] == "fix only the commit, not the schema"


def test_a_finding_is_decided_once_and_must_exist():
    index = make_index("RF-01")
    decide(index, "RF-01", "ACCEPTED")

    with pytest.raises(FindingsError, match="already"):
        decide(index, "RF-01", "REJECTED")
    with pytest.raises(FindingsError, match="RF-99"):
        decide(index, "RF-99", "ACCEPTED")


def test_a_decision_needs_a_valid_value_reason_and_name():
    index = make_index("RF-01")

    with pytest.raises(FindingsError, match="decision"):
        decide(index, "RF-01", "MAYBE")
    with pytest.raises(FindingsError, match="reason"):
        decide(index, "RF-01", "ACCEPTED", reason=" ")
    with pytest.raises(FindingsError, match="decided_by"):
        findings.set_decision(index, "RF-01", "ACCEPTED", "ok", decided_by="", role="reviewer")


def test_a_resolved_recheck_closes_the_finding():
    index = make_index("RF-01")
    decide(index, "RF-01", "ACCEPTED")

    findings.apply_rechecks(index, {"RF-01": ("RESOLVED", "fixed")}, review_round=2)

    assert findings.authorized(index) == []
    assert index[0]["resolution"] == "RESOLVED"


def test_an_unresolved_recheck_reopens_the_finding_for_a_new_human_decision():
    index = make_index("RF-01")
    decide(index, "RF-01", "ACCEPTED", "please fix")

    findings.apply_rechecks(index, {"RF-01": ("NOT_RESOLVED", "still two commits")}, review_round=2)

    assert [f["id"] for f in findings.undecided(index)] == ["RF-01"]
    assert index[0]["decision"] is None
    previous = index[0]["history"][0]  # the first decision is kept, not lost
    assert previous["event"] == "NOT_RESOLVED" and previous["round"] == 2
    assert previous["previous_decision"]["reason"] == "please fix"


def test_new_findings_cannot_reuse_an_existing_id():
    index = make_index("RF-01")

    with pytest.raises(FindingsError, match="RF-01"):
        findings.add_findings(index, [index[0] | {"title": "again"}], review_round=2)


def test_the_index_survives_a_save_and_load(tmp_path):
    index = make_index("RF-01")
    decide(index, "RF-01", "ACCEPTED")

    findings.save_findings(tmp_path, index)

    assert findings.load_findings(tmp_path) == index
    assert findings.load_findings(tmp_path / "missing") == []
