# Factory design

How the Human + AI Software Factory works: the run state machine, the human gates, the agent
contracts and what is still open. The architecture of the product it changes (CampusFlow) is
in `docs/ARCHITECTURE.md`.

## Run state machine

Every run lives in `runs/<CR-ID>/`. `factory-state.json` is the single source of truth. The
only value that moves a run forward is `status`, and the only way to cross a human gate is a
recorded decision (see `factory_app/run_state.py`).

```text
INITIALIZED  (documental: el instante en que se crea runs/<CR-ID>/; el JSON siempre nace
              en INTAKE_PENDING con la nota "run created" en history)
    |
    v
INTAKE_PENDING ----intake PROCEED----> INTAKE_COMPLETE ----plan escrito----> AWAITING_PLAN_APPROVAL
    |                                         |
    +----intake AMBIGUO----> AWAITING_CLARIFICATION
    |                              |
    |                              +--gate requirements APPROVED/MODIFIED--> INTAKE_PENDING (re-entra con la respuesta)
    |                              +--gate requirements REJECTED-----------> CR_REJECTED
    |
AWAITING_PLAN_APPROVAL --gate plan--> PLAN_APPROVED | PLAN_CHANGES_REQUESTED | PLAN_REJECTED
    |
PLAN_APPROVED ----Coder + Test Analyst----> CODING_COMPLETE
CODING_COMPLETE --Verification Gate OK----> VERIFICATION_PASSED
CODING_COMPLETE --Verification Gate FAIL--> VERIFICATION_FAILED
VERIFICATION_FAILED --(<= MAX_FIX_ATTEMPTS=2)--> CODING_COMPLETE   (fix acotado del Coder)
VERIFICATION_FAILED --(intentos agotados)----> se detiene; intervencion humana requerida

VERIFICATION_PASSED --Reviewer + Security (round 1)--> AWAITING_REVIEW_DECISIONS
AWAITING_REVIEW_DECISIONS --human decides EVERY finding, some ACCEPTED/MODIFIED--> FIX_REQUIRED
AWAITING_REVIEW_DECISIONS --nothing to fix, gate review APPROVED---------------> READY_TO_CONSOLIDATE
AWAITING_REVIEW_DECISIONS --gate review REJECTED------------------------------> NOT_READY
FIX_REQUIRED --Coder fixes only the authorized findings + re-verification--> FIX_VERIFICATION_PASSED
FIX_REQUIRED --(<= MAX_FIX_ATTEMPTS=2 retries, then stops)---------------> FIX_VERIFICATION_FAILED
FIX_VERIFICATION_PASSED --re-review (Reviewer + Security, round 2..n)--> AWAITING_REVIEW_DECISIONS

READY_TO_CONSOLIDATE --evidence consolidation--> AWAITING_RELEASE_DECISION
AWAITING_RELEASE_DECISION --gate release APPROVED--> READY_FOR_HUMAN_MERGE
AWAITING_RELEASE_DECISION --gate release REJECTED--> NOT_READY
```

Rules:

- `INITIALIZED` is documentary: `factory-state.json` never stores it; `create_run` starts the
  run at `INTAKE_PENDING`.
- The maximum automated status is `READY_FOR_HUMAN_MERGE`. No agent ever runs `git merge`.
- A stage that needs a human first calls `run_state.require_gate_approved(change_id, gate)`
  and is refused while the gate is not `APPROVED`.
- Re-invoking the coding runner from `VERIFICATION_FAILED` (or the fix runner from
  `FIX_VERIFICATION_FAILED`) is a human action: the fix batch resets (`iterations = 0`) so the
  intervention actually buys a new bounded cycle.
- The review loop is: review -> human decision per finding -> fix -> re-verification ->
  re-review -> human decision again. Every round ends at `AWAITING_REVIEW_DECISIONS`: the
  factory never closes a review, only a human does. A finding a re-review finds
  `NOT_RESOLVED` is reopened for a new decision (its earlier decision stays in its history).

### `factory-state.json` schema

| Field | Values |
|---|---|
| `change_id` | `CR-001` |
| `created_at` | ISO-8601 UTC |
| `status` | any status above |
| `human_gates` | `requirements`, `plan`, `review`, `release` → `PENDING`, a decision, or `FIXES_AUTHORIZED` (review gate while a fix is under way) |
| `verification` | `NOT_RUN` \| `PASS` \| `FAIL` |
| `review_round` | how many independent reviews ran (1 = first review, 2+ = re-reviews) |
| `iterations` | verification failures in the current fix batch |
| `history` | every transition: `{at, to, note}` |

## Human roles and gates

| Role | Gate | Status that opens it | Decisions | Evidence file |
|---|---|---|---|---|
| `product_owner` | `requirements` | `AWAITING_CLARIFICATION` | `APPROVED`, `MODIFIED`, `REJECTED` | `02-human-requirement-decision.json` |
| `tech_lead` (también `product_owner`) | `plan` | `AWAITING_PLAN_APPROVAL` | `APPROVED`, `MODIFIED`, `REJECTED` | `04-human-plan-approval.json` |
| `reviewer` | `review` | `AWAITING_REVIEW_DECISIONS` | one decision **per finding**: `ACCEPTED`, `REJECTED`, `MODIFIED`, `DEFERRED` (`scripts/decide_finding.py`); then the gate itself: `APPROVED` or `REJECTED` | `10-human-review-decisions.json` (a log of every decision) |
| `release_manager` | `release` | `AWAITING_RELEASE_DECISION` | `APPROVED` → `READY_FOR_HUMAN_MERGE`, `REJECTED` → `NOT_READY`, or `MODIFIED` / `DEFERRED` (keeps waiting) | `15-release-decision.json` |

Only a person can record a decision (`scripts/approve_gate.py`, `scripts/decide_finding.py`,
`scripts/amend_plan.py`),
and every decision needs `--by` and `--role`. A wrong role, a wrong status or an empty reason
is refused. On the review gate:

- `ACCEPTED` and `MODIFIED` authorize the Coder to fix that finding (a `MODIFIED` reason
  narrows or redirects the fix); `REJECTED` and `DEFERRED` close it without a fix.
- When every finding has a decision and at least one authorizes a fix, the run moves to
  `FIX_REQUIRED` by itself. If none does, the reviewer closes the review with
  `approve_gate.py ... review APPROVED`, which is refused while any finding is undecided.

## Agent contracts

| Agent | Input context (allow) | Write tools (allow) | Deny | Output in `runs/<CR-ID>/` | Stop conditions |
|---|---|---|---|---|---|
| `intake` | `00-change-request.md`, human clarifications, `list_repo_files`, `read_scoped_file` | none | any write | `01-intake-report.md` | missing/ambiguous business rule → `RECOMMENDATION: HUMAN_CLARIFICATION_REQUIRED` (fail-closed) |
| `planner` | CR + intake report + selective reads | none | any write | `03-implementation-plan.md` | unresolved ambiguity → stop and ask a human |
| `coder` | CR + approved plan + `git diff` + selective reads | `edit_coder_file` (replaces one exact fragment of an existing file) and `write_coder_file` (new files); both only `campusflow/` and `tests/` | `docs/`, `runs/`, `factory_app/`, `scripts/`, `.env`, weak tests | `05-coder-report.md` | plan gate not `APPROVED` → `GateNotApprovedError`; verification failure is a runner concern, never self-approved |
| `tester` | CR + plan + coder report + `run_baseline_verification` | `write_test_file` (solo `tests/`) | any write under `campusflow/` | `06-test-analysis.md` | never claims PASS without deterministic output |
| `reviewer` | `REQUIREMENTS.md`, `SPEC.md`, `ARCHITECTURE.md`, `00-change-request.md`, `03-implementation-plan.md`, `git diff`, `07-verification.txt`; reads through `list_review_files` / `read_review_file`, which refuse `runs/` | none (read-only 100%) | any write, any code change, anything under `runs/` (the Coder's report) | `08-review-report.md` | insufficient evidence → report, do not conclude |
| `security` | same inputs as reviewer + deterministic scanner output | none (read-only 100%) | any write, any code change, anything under `runs/` | `09-security-report.md` | insufficient evidence → report, do not conclude |

Additional contract rules enforced in code:

- Context engineering: prompts carry the CR, the plan and a bounded `git diff`; never the
  whole repository. `docs/REPO_MAP.md` guides selective reads, and every agent that reads can
  also search (`search_repo`; the reviewers get `search_review_files`, which refuses `runs/`):
  literal, case-insensitive, at most 40 short matches, no hidden or binary files. The files that
  matched appear in the context manifest like any other read.
- Reviewer and Security run in clean, independent sessions: they never receive the Coder's
  history or reasoning, only the files listed above. Their read tools refuse `runs/`, so
  they cannot fetch `05-coder-report.md` either (`tests/factory/test_tools.py`).
- Deterministic verification (`pytest`, `ruff` and the weakened-tests guard, then scanners)
  runs before any generative review; its raw output is `07-verification.txt`.
- "Never weaken tests" is enforced by `factory_app/weakening_guard.py` inside the
  verification gate: a deleted test, fewer assertions or a new `skip`/`xfail` fails the gate
  even when `pytest` is green. Removing an `xfail` (fixing a known gap) is allowed.
- Evidence writes (`write_run_evidence`) accept only a `CR-NNN` id and a plain file name, and
  archive an existing file instead of overwriting it.
- Findings are machine-readable: the Reviewer and Security end their report with
  `FINDING | RF-01 | MUST_FIX | title | evidence` lines (or `FINDINGS: NONE`, plus `RECHECK`
  lines in a re-review). A report without them is refused (fail closed), never read as
  "clean". The index lives in `runs/<CR-ID>/findings.json` (`factory_app/findings.py`).
- The diff the reviewers receive covers only `campusflow/` and `tests/`, new untracked files
  included. `runs/` (the Coder's report) and `docs/` never reach them through it.
- The Coder is asked to name each new test after the acceptance criterion it covers
  (`test_ac_cr001_2_...`). `factory_app/traceability.py` builds `traceability.md` from those
  ids, the Change Request, `findings.json` and the scanner files, and lists a criterion no
  test cites as `NO TEST FOUND` instead of hiding it.
- The evidence summary ends with a READY / NOT READY *recommendation* derived from facts
  (verification, uncovered criteria, failing scanners). It is advice: the Release Manager
  decides.
- Real model calls are opt-in. Every agent call goes through `factory_app/cassette.py`: by
  default it is refused unless `FACTORY_ALLOW_LIVE=1`, because the Gemini key costs money. A
  run can be recorded once (`FACTORY_AGENT_MODE=record`) and replayed for free
  (`FACTORY_AGENT_MODE=replay`); the scripts print how many Gemini sessions a run used. See
  `cassettes/README.md`.
- Context engineering has evidence: for every agent call the runner records the sections of
  the prompt, the session state and the files the agent read or wrote, by name and size, in
  `runs/<CR-ID>/context-manifest.json` (`scripts/show_context.py`).
- The Planner ends its plan with `TASK | TASK-01 | AC-... | files | summary` lines, saved as
  `tasks.json`. They give the traceability its Task -> Code link and define the scope of the
  change. A plan without them is still valid; the gap is reported as a caveat.
- Some findings are not opinions. Scanner failures (secrets, Semgrep, pip-audit) and product
  files changed that no task declares become findings by themselves (`SCAN-nn`, `SCOPE-nn`,
  `factory_app/deterministic_findings.py`). They go through the same human decision, block
  closing the review, and are closed automatically when a re-run of the check no longer
  reports them.
- The reason a human writes when approving the plan is a set of conditions, and it reaches the
  agents that act on it: the Coder, the Test Analyst and the fix Coder get it as authoritative
  instructions in their own `<tech_lead_conditions>` section (visible in the context
  manifest), ahead of the repository change. Only an APPROVED decision counts, and it stays
  in every retry. Without this, approving "with conditions" would change nothing.
- Conditions can require files the plan never listed (a 409 in the API, a constraint in the
  schema). The Tech Lead names them when approving, with
  `approve_gate.py ... plan APPROVED "<why>" --scope-files campusflow/api.py campusflow/repository.py`.
  They are recorded in `04-human-plan-approval.json`, the Coder is told it may change them, the
  scope check does not flag them and the traceability lists them as added by the Tech Lead.
  Files nobody named are still flagged. Explicit and auditable, instead of reading free text.
- When the Verification Gate stays red after the Coder spent its retries, re-running the stage
  alone gives the agent nothing new. The Tech Lead can add guidance with
  `scripts/amend_plan.py CR-002 "<what to do differently>" --by <name> --role tech_lead`
  (`--scope-files` is accepted too). It is only allowed while the run is `VERIFICATION_FAILED` or
  `FIX_VERIFICATION_FAILED`, needs an APPROVED plan, and never edits the approval: each amendment
  is a new signed entry in `04b-plan-amendments.json` and the status does not change. The Coder,
  the Test Analyst and the fix Coder receive them in a `<tech_lead_amendments>` section after the
  conditions, and the scope check honors the files they add.
- The independent reviewers can answer `FINDINGS: NONE` on code that still breaks a condition
  the Tech Lead set. While the review is open the person doing it can raise a finding with
  `scripts/raise_finding.py CR-001 MUST_FIX "<title>" "<evidence>" --by <name> --role reviewer`.
  It gets an id `HF-nn`, is logged in `10-human-review-decisions.json` with who raised it, and
  waits for a decision like any other: accepted, the Coder fixes it, the fix is re-verified and
  the Reviewer agent rechecks it (so the author of the request does not close it). The review
  cannot be approved while it is undecided or its fix is not rechecked.
- A person can also correct the code of a stuck run by hand. They edit `campusflow/` or `tests/`
  on the run's branch and record it with
  `scripts/record_fix.py CR-006 "<what and why>" --by <name> --role tech_lead` (or `reviewer`).
  Only while the run is `VERIFICATION_FAILED`, `FIX_VERIFICATION_FAILED` or `CODING_COMPLETE` (a run
  cut short before its verification). The factory writes
  who, role, why, the files and a digest of the change in `05b-human-fixes.json` (and `.md`),
  runs the same Verification Gate as for the Coder (pytest, ruff, the weakened-tests guard) and
  moves the run to `VERIFICATION_PASSED` (or `FIX_VERIFICATION_PASSED`) only if it is green, so a
  person cannot skip the gate either. A red result leaves the run stuck and every attempt in the
  log. No model is called, and the reviewers still judge the diff and never read this evidence.
- Every decision file has a readable `.md` next to its `.json` (`04-human-plan-approval.md`,
  `10-human-review-decisions.md`...). The JSON is the record the factory reads; the Markdown is
  derived from it each time, because the project lists these artifacts as Markdown.
- `factory-run.json` has the shape the project shows: `requirements`, `plan`, `implementation`,
  `test_analysis`, `verification` (tests, lint), `review`, `security` (`high` and `medium` are
  its MUST_FIX and SHOULD_FIX), `evidence`, `human_gates` by role (`NOT_REQUIRED` when the
  Intake found nothing to clarify) and an approximate `timing` split between what the factory
  did and what waited for people. `factory-state.json` keeps its gates by name.
- The independent reviewers read `docs/ARCHITECTURE.md`, which holds only the product
  architecture (about 1,200 characters); the factory design is in this file. Keeping them apart
  cut what each reviewer reads by roughly half, and a test (`test_review_context.py`) fails if
  the architecture file grows past a small budget again.
- Model requests are paced and retried with the server's own advice. The free tier allows
  about 15 requests per minute per model and an agent makes one request per tool call, so every
  agent has `ratelimit.pace_model_requests` as its `before_model_callback`: a sliding one-minute
  window, `FACTORY_MAX_RPM` (default 12, `0` turns it off for a paid key). When a 429 happens
  anyway, `retry.py` waits at least the `retryDelay` the response asks for (capped at two
  minutes) instead of backing off for two seconds and failing again.
- A run cut short can be resumed. If the Coder finished and something stopped the run before
  the verification (a rate limit on the Test Analyst), the status stays `CODING_COMPLETE` and
  `run_coding` continues from the Test Analyst, reusing the Coder's saved report instead of
  paying for it again. The fix budget is not reset by resuming.
- The Coder edits, it does not retype. `edit_coder_file` replaces one exact fragment and refuses
  a fragment that is missing or ambiguous; `write_coder_file` is for new files, and the prompt
  forbids rewriting an existing file, removing code the plan did not touch and importing a
  module nobody has seen. A first real run with a small model rewrote `service.py` whole, lost
  a method and imported a module that does not exist; edits cannot do that.
- The factory is evaluated too (`evals/`, `scripts/run_evals.py`): eight scenarios with
  scripted agents and the real runners and gates, plus a comparison between two results. Each
  scenario is tested to be able to fail.

## Semgrep on Windows

Semgrep does not run on native Windows, so the first four runs reported `SCANNER: SKIPPED` in
`07a-semgrep.txt`. `review_runner.run_semgrep` uses the installed tool, or the official image
`semgrep/semgrep` through Docker with the repository mounted read-only, scanning `campusflow/`,
`factory_app/` and `scripts/`. Without either, the evidence says SKIPPED and the consolidation
keeps listing it as a caveat. `scripts/backfill_semgrep.py CR-001 ...` adds
`07a-semgrep-backfill.txt` to finished runs, labelled as made after the run and on which commit.

## Known gaps

Open work, so nobody mistakes these pieces for finished:

- Four Change Requests have run end to end with `gemini-3.5-flash-lite` (the reference model
  returned 503 on the free key). A malformed report stops the run with a message and keeps the
  raw text; a plan without `TASK` lines only produces a caveat. Agent quality is not measured
  by the evals (`agents-cli eval run` is a paid evaluation, not run yet).
- Semgrep runs in Docker when it is not installed (see above). Without Docker it is `SKIPPED`
  and the evidence summary shows it as a caveat. In CI, Semgrep and pip-audit run on Linux
  without blocking; the secret scan does block.
- A test can cite a criterion without really covering it. The weakened-tests guard is a static
  check as well. Independent review and the human gates remain the judgement layer.
- The fix runner uses the Coder only (the Test Analyst does not run again after a fix).
- There is no cap on the number of review rounds: each round needs a human decision, and the
  human is the bound.
- The evaluation of what Gemini writes (`agents-cli eval run`, with the cases in `tests/eval/`)
  has not been run; the deterministic suite evaluates the machinery around the model.
- The context manifest of a run is cumulative: if a stage is restarted, the rows of the earlier
  attempt stay in it (the history of the run records the restart).
- The request pacer is per process: two terminals running agents at once share nothing and can
  still exceed the free-tier limit. The Test Analyst writes whole test files; it has no edit tool.
- Replay matches identical prompts only, and recreates the files written by the Coder and the
  Test Analyst, not other side effects.
