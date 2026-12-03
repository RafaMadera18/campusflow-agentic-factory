# CampusFlow Agentic Software Factory

Final project of **Ingeniería de Software asistida por IA** (UADY). Team: Rafael Leonardo Madera
López and Carlos Israel Ruz Ruz.

A software factory that turns a Change Request into a verifiable increment with specialised
agents (Google ADK + Gemini), deterministic quality gates and explicit human decisions. The
product it works on, **CampusFlow** (`campusflow/`: FastAPI + SQLite), is only the material; the
factory (`factory_app/`) is what is evaluated.

> The goal is not to remove humans from software engineering. It is to engineer where humans
> and agents should act, verify, decide and stop.

## How a Change Request flows

```text
Change Request -> Intake -> (ambiguous? STOP: Product Owner decides)
  -> Planner -> HUMAN GATE 1: Tech Lead approves the plan (conditions reach the agents)
  -> Coder -> Test Analyst -> Verification Gate (pytest, ruff, weakened-tests guard)
       red? back to the Coder; a red change never reaches the reviewers
  -> Reviewer + Security (independent, read-only, no access to runs/) + scanners
  -> HUMAN GATE 2: the reviewer decides every finding (ACCEPTED / REJECTED / MODIFIED / DEFERRED)
       accepted -> Coder fix -> re-verification -> re-review -> decide again
  -> evidence consolidation (summary, traceability, factory-run.json)
  -> HUMAN GATE 3: the Release Manager decides READY FOR HUMAN MERGE or NOT READY
```

The highest automated status is `READY_FOR_HUMAN_MERGE`. No agent merges. The state of every run
is `runs/<CR-ID>/factory-state.json`; the design is in [`docs/FACTORY.md`](docs/FACTORY.md), the
product architecture in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and the human roles in
[`docs/ROLES.md`](docs/ROLES.md).

## Setup

```bash
uv sync
cp .env.example .env        # then set GOOGLE_API_KEY (Google AI Studio). Never commit it.
uv run pytest -q
uv run ruff check campusflow tests factory_app scripts
uv run python scripts/verify_repo.py     # the standard validation
```

No Google Cloud billing is needed. Semgrep runs installed or, on Windows, through Docker.

## Running a Change Request

```bash
uv run python scripts/start_run.py CR-002
uv run python scripts/run_planning.py CR-002          # Intake + Planner (Gemini)
uv run python scripts/approve_gate.py CR-002 plan APPROVED "<conditions>" --by <name> --role tech_lead
uv run python scripts/run_coding.py CR-002            # Coder + Test Analyst + Verification
uv run python scripts/run_review.py CR-002            # Reviewer + Security + scanners
uv run python scripts/decide_finding.py CR-002 RF-01 ACCEPTED "<why>" --by <name> --role reviewer
uv run python scripts/run_fix.py CR-002               # fix, re-verification (then run_review again)
uv run python scripts/approve_gate.py CR-002 review APPROVED "<why>" --by <name> --role reviewer
uv run python scripts/consolidate_evidence.py CR-002
uv run python scripts/approve_gate.py CR-002 release APPROVED "<why>" --by <name> --role release_manager
uv run python scripts/show_run.py CR-002              # state and history at any moment
```

Also available when a run needs them:

- `approve_gate.py CR-005 requirements APPROVED "<policy>" --role product_owner`: the answer to an
  ambiguous Change Request.
- `amend_plan.py`: the Tech Lead adds guidance when the Verification Gate stays red.
- `raise_finding.py`: the reviewer raises a finding the agents missed (`HF-nn`).
- `record_fix.py`: a person corrected the code of a stuck run by hand; the factory records it and
  runs the same Verification Gate.
- `show_context.py`: which files and sections each agent received.

Only these scripts record a human decision, and each one demands who, role and reason.

## What each agent can do (least privilege in code)

| Agent | Writes | Never |
|---|---|---|
| Intake, Planner | nothing | any write |
| Coder | `campusflow/`, `tests/` (one exact fragment edit, or a new file) | `docs/`, `runs/`, `factory_app/`, `scripts/`, `.env` |
| Test Analyst | `tests/` | `campusflow/` |
| Reviewer, Security | nothing | any write; `runs/` is unreadable to them |

No agent edits `docs/REQUIREMENTS.md` or `docs/SPEC.md`, and the weakened-tests guard fails any
change that deletes a test, removes assertions or adds `skip`/`xfail`. Contracts are in
[`AGENTS.md`](AGENTS.md).

## Evidence of real runs (Gemini)

Four Change Requests ran end to end with `gemini-3.5-flash-lite`; their evidence is in `runs/`
and their metrics in `evals/results/real-run-*.json`.

| CR | What it tested | Human interventions | Notable |
|---|---|---|---|
| CR-003 duplicate registration | bug fix | 5 | the Tech Lead conditions (unique key, 409) reached the Coder |
| CR-002 authorization | security | 3 | Coder broke the repository twice; the gate caught it; a Tech Lead amendment fixed the stall |
| CR-001 waitlist | feature | 4 | agents answered `FINDINGS: NONE`; the human raised `HF-01` (atomicity), fixed and rechecked |
| CR-005 priority | ambiguity | 4 | the factory stopped for the Product Owner, then resumed with the policy |

`evals/README.md` explains the evaluation of the factory itself: eight scenarios (normal
feature, ambiguity, broken regression, hallucinated API, security defect, tool abuse, weakened
tests, rate limits and resume), each proven able to fail, with before/after comparison:

```bash
uv run python scripts/run_evals.py                      # no Gemini, no cost
uv run python scripts/compare_evals.py evals/results/baseline.json evals/results/current.json
```

## Gemini free tier

Calls are opt-in (`FACTORY_ALLOW_LIVE=1`) and 429/503 are retried with backoff; a stopped run
resumes from its last stage. The reference model is `gemini-3.8-flash`; when it answers 503 set
`FACTORY_MODEL` (the real runs used `gemini-3.5-flash-lite`; the cassette and the cost line say
which model was used). To rehearse for free, record a run (`FACTORY_AGENT_MODE=record`) and replay
it (`replay`): see `cassettes/README.md`. The free tier also has a daily request limit per model.

## Known limits

- The model-quality evaluation (`agents-cli eval run`, paid) has not been run; the dataset in
  `tests/eval/` is the starter one.
- The first four runs were decided by one person; the rotation of roles is in `docs/ROLES.md`.
- Semgrep evidence of the first four runs was added afterwards (`07a-semgrep-backfill.txt`).
- Details and the rest of the known gaps: `docs/FACTORY.md`.
