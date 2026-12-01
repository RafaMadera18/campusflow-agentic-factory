"""Tests for how much the independent reviewers have to read.

Reviewers get the requirements, the specification and the architecture in their prompt. The
architecture file had grown to 15,000 characters of factory design that a reviewer of a product
change does not need: more than half of the prompt, paid for twice (Reviewer and Security),
and noise around the diff. The product architecture and the factory design are now separate."""

from pathlib import Path

from factory_app import review_runner

ROOT = Path(__file__).resolve().parents[2]
ARCHITECTURE_BUDGET = 6_000  # characters; the product architecture is about 1,500


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def test_the_architecture_file_is_small_enough_for_a_reviewer_to_read_every_time():
    assert len(read("docs/ARCHITECTURE.md")) < ARCHITECTURE_BUDGET


def test_the_architecture_file_keeps_what_a_product_reviewer_needs():
    architecture = read("docs/ARCHITECTURE.md")

    assert "FastAPI adapter" in architecture and "CampusFlowService" in architecture
    assert "API does not implement business policy" in architecture


def test_the_factory_internals_moved_out_of_the_architecture_file():
    architecture = read("docs/ARCHITECTURE.md")

    for internal in ("AWAITING_REVIEW_DECISIONS", "factory-state.json", "## Known gaps"):
        assert internal not in architecture


def test_the_factory_design_lives_in_its_own_file_intact():
    factory = read("docs/FACTORY.md")

    for section in (
        "## Run state machine",
        "## Human roles and gates",
        "## Agent contracts",
        "## Known gaps",
        "AWAITING_REVIEW_DECISIONS",
        "tech_lead_conditions",
        "`edit_coder_file`",
    ):
        assert section in factory, section


def test_the_architecture_file_points_to_the_factory_design():
    assert "docs/FACTORY.md" in read("docs/ARCHITECTURE.md")


def test_the_other_docs_point_to_the_right_place():
    assert "docs/FACTORY.md" in read("AGENTS.md")
    assert "docs/FACTORY.md" in read("docs/REPO_MAP.md")


def test_the_documents_given_to_the_reviewers_stay_within_a_budget():
    total = sum(len(read(name)) for name in review_runner.CONTRACT_DOCS)

    assert total < 12_000  # it was about 17,000 before the split
