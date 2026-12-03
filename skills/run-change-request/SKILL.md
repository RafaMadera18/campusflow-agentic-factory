---
name: run-change-request
description: Run a Change Request through the CampusFlow Agentic Software Factory with its human gates and evidence. Use when asked to process, plan, implement, review or release a Change Request in this repository, or to resume or unblock a factory run.
---

# Run a Change Request through the factory

The factory turns a Change Request into a verified increment. Agents plan, code and review;
**people decide at every gate**. Never approve a gate yourself and never merge.

## Before you start

1. Read `AGENTS.md` (the contract) and `docs/FACTORY.md` (states and gates).
2. `uv run python scripts/preflight.py --cr <CR>` checks the key, Docker, cassettes and the run id.
3. Calls to Gemini cost quota: set `FACTORY_ALLOW_LIVE=1` only when a person asked for a real run,
   and tell them how many sessions were used (the scripts print it).

## The flow

| Status of the run | Do this | Then |
|---|---|---|
| none | `scripts/start_run.py <CR>` | `scripts/run_planning.py <CR>` |
| `AWAITING_CLARIFICATION` | stop: the Product Owner answers with `approve_gate.py <CR> requirements APPROVED "<policy>" --role product_owner` | run planning again |
| `AWAITING_PLAN_APPROVAL` | summarize `03-implementation-plan.md` for the Tech Lead; they run `approve_gate.py <CR> plan APPROVED "<conditions>" --role tech_lead` | `scripts/run_coding.py <CR>` |
| `VERIFICATION_FAILED` | read `07-verification.txt`; the Tech Lead may add `scripts/amend_plan.py <CR> "<guidance>"`, or a person corrects the code and records it with `scripts/record_fix.py <CR> "<what and why>"` | run coding again, or (after `record_fix.py`) `run_review.py` |
| `VERIFICATION_PASSED` | `scripts/run_review.py <CR>` | |
| `AWAITING_REVIEW_DECISIONS` | show the findings; a person runs `decide_finding.py` for each; a defect the agents missed is `raise_finding.py` | `run_fix.py`, then `run_review.py` again |
| `READY_TO_CONSOLIDATE` | `scripts/consolidate_evidence.py <CR>` | the Release Manager decides |
| `READY_FOR_HUMAN_MERGE` | stop; a person merges | |

## Rules

- Record a human decision only when that person said it in this conversation, with their own name
  and role in `--by` and `--role`. A reason is mandatory.
- Do not edit `docs/REQUIREMENTS.md` or `docs/SPEC.md` to make code pass, and never weaken a test:
  the weakened-tests guard fails the run.
- `runs/` is evidence: do not edit it by hand. Derived files are rebuilt with
  `scripts/refresh_run_summary.py`.
- When a process hangs, the state is in `runs/<CR>/factory-state.json`; run the same script again
  to resume.
- `uv run python scripts/show_run.py <CR>` and `scripts/build_dashboard.py` show where things are.
