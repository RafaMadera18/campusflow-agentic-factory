# Defense runbook

The defense is a live execution of the factory on a Change Request nobody prepared (spec §24).
This file is what to do before, during and when something fails. Roles rotate as in
[`ROLES.md`](ROLES.md): each person types their own name in `--by`.

## The day before

```powershell
uv run python scripts/preflight.py --ping    # key, git, Docker image, cassettes; asks the models for one word
docker pull semgrep/semgrep                   # the first pull is large, never do it in front of the professor
uv run python scripts/verify_repo.py          # pytest + ruff + repository checks
```

- `preflight --ping` tells you which model answers today. Put it in `.env` as
  `FACTORY_MODEL=<model>` (the reference `gemini-3.8-flash` returned 503 on the free key during
  the real runs, and the free tier has a daily request limit **per model**).
- Start from `main`, tracked files clean. The key lives only in `.env`.
- Count the requests: a full run with a stuck Verification Gate used about 30 sessions. Do not
  spend the day's quota rehearsing; rehearse with a different model or with the cassettes.

## The live script (spec §24, steps 1-10)

Set `FACTORY_ALLOW_LIVE=1` in the terminal. `<CR>` is the id of the surprise Change Request
(`preflight --cr <CR>` first).

| # | Step | Command | Who | What to show or say |
|---|---|---|---|---|
| 1 | Receive the Change Request | save it as `change_requests/CR-xxx-name.md`, then `uv run python scripts/start_run.py <CR>` | Product Owner | the run folder and `00-change-request.md` |
| 2 | Intake and Planner, and the context they chose | `uv run python scripts/run_planning.py <CR>` then `uv run python scripts/show_context.py <CR>` | - | which files each agent read and how many characters; not the whole repo |
| 3 | A real human gate | ambiguous: `approve_gate.py <CR> requirements APPROVED "<policy>" --role product_owner`; clear: read `03-implementation-plan.md` | Product Owner | the decision is a file with a name, a role and a reason |
| 4 | Authorize the plan, run Coder and Test Analyst | `approve_gate.py <CR> plan APPROVED "<conditions>" --role tech_lead [--scope-files ...]` then `uv run python scripts/run_coding.py <CR>` | Tech Lead | the conditions are written for the agents; the Coder was blocked until now |
| 5 | Verification; if it fails, back to the Coder | `07-verification.txt`; stuck: `amend_plan.py <CR> "<what to do differently>" --role tech_lead` and run coding again | Tech Lead | a red change never reaches a reviewer |
| 6 | Reviewer and Security, independent | `uv run python scripts/run_review.py <CR>` | - | they cannot read `runs/`; scanners ran first (`07a`, `07b`, `07c`) |
| 7 | A human decision on the findings | `decide_finding.py <CR> RF-01 ACCEPTED "<why>" --role reviewer`; if the agents found nothing but you see a defect: `raise_finding.py` | Reviewer | agents do not decide what changes the code |
| 8 | Fix, re-verification, re-review, human review | `uv run python scripts/run_fix.py <CR>`, `run_review.py <CR>` again, then `approve_gate.py <CR> review APPROVED "<why>" --role reviewer` | Reviewer | each round ends with a person |
| 9 | Consolidate the evidence | `uv run python scripts/consolidate_evidence.py <CR>` | - | `14-evidence-summary.md`, `traceability.md`, `factory-run.json` built from real files |
| 10 | Release decision | `approve_gate.py <CR> release APPROVED\|REJECTED "<why>" --role release_manager` | Release Manager | state which evidence supports it; the factory stops at `READY_FOR_HUMAN_MERGE` and never merges |

`uv run python scripts/show_run.py <CR>` shows the state and history at any moment.

## If something fails

| What happens | What to do |
|---|---|
| `503 UNAVAILABLE` from the model | the factory retries with backoff by itself; if it keeps failing, `preflight --ping` and set another `FACTORY_MODEL` |
| `429` with "per day" in the message | that model's daily quota is spent: another model has its own quota. Do not use a second key to get around it (the spec forbids it) |
| The Coder breaks something or cannot fix a red gate | that is the demo of the gate: show `07-verification.txt`, then either `amend_plan.py` with guidance for the agents, or fix it yourself and record it with `record_fix.py` (same gate, recorded with your name) |
| Reviewers answer `FINDINGS: NONE` but the code breaks a condition | `raise_finding.py`, decide it, fix, re-review (this happened in CR-001) |
| The Change Request is ambiguous | stop at `AWAITING_CLARIFICATION`; the Product Owner writes the policy. That is a correct result, not a failure |
| The Change Request asks for something that contradicts the requirements | the Intake should escalate it; if the plan is approved anyway, say so and reject it at the gate |
| The model is down for the whole defense | show the planning replay below and the recorded evidence in `runs/CR-001`, `CR-002`, `CR-003`, `CR-005`; say plainly that the live run is not possible |
| A process hangs | the state is in `factory-state.json`: stop it and run the same script again, it resumes |

## Replay (free) and what it can and cannot do

`FACTORY_AGENT_MODE=replay FACTORY_CASSETTE=cr-005` answers from `cassettes/cr-005.json`, with
no key and no cost (`cassettes/README.md`). Verified from a clean clone at the commit before the
run (`159c2cf`): `start_run`, `run_planning` (stops at `AWAITING_CLARIFICATION`), the Product
Owner decision, `run_planning` again (Intake and Planner, `AWAITING_PLAN_APPROVAL`) and the plan
gate. All with zero Gemini calls.

The Coder and Test Analyst stages did **not** replay in the clean clone: their prompts differ from
the recorded ones and the cassette refuses to answer (`CassetteMismatch`), by design. Treat
replay as a rehearsal of the planning half and of the gates; the implementation half is shown
from the recorded evidence in `runs/`, not re-executed. A replay with someone else's name at a
gate also differs, because the approver's name is part of the Coder's prompt.

## What to say about the design

1. The factory is the product; CampusFlow is the scenario. Four Change Requests ran end to end
   with real Gemini; the evidence is in `runs/`.
2. Humans decide at the gates; agents never approve, and the tools refuse writes outside each
   agent's roots (`AGENTS.md`).
3. A weak model is expected: the deterministic gates (pytest, ruff, the weakened-tests guard)
   caught the Coder breaking the repository twice in CR-002.
4. When the process had no move for a human, we added one (`amend_plan.py`, `raise_finding.py`),
   each with a person, a role and a reason in the evidence.
5. Honest limits: `gemini-3.5-flash-lite` instead of the reference model, the first four runs were
   decided by one person, the quality evaluation is judged by the same small model.
