# Factory Run Evidence

Every Change Request leaves its evidence in `runs/<CR-ID>/`. This folder is versioned on
purpose: another engineer must be able to rebuild why a change was considered ready without
trusting anyone's memory. Evidence is never overwritten; repeating a stage archives the
previous file as `name.attempt-1.ext`.

```text
runs/CR-001/
  00-change-request.md             copy of the Change Request that was analyzed
  01-intake-report.md              Intake agent
  02-human-requirement-decision.json   Product Owner answer (only if the CR was ambiguous)
  03-implementation-plan.md        Planner agent
  04-human-plan-approval.json      Gate 1: Tech Lead / Product Owner
  05-coder-report.md               Coder agent
  06-test-analysis.md              Test Analyst agent
  07-verification.txt              pytest + ruff + weakened-tests guard (deterministic)
  07a-semgrep.txt                  scanner evidence: SAST (SKIPPED where it cannot run)
  07b-pip-audit.txt                scanner evidence: dependencies
  07c-secret-scan.txt              scanner evidence: secrets
  08-review-report.md              Reviewer agent (first review)
  09-security-report.md            Security agent (first review)
  findings.json                    every finding, its human decision and its resolution
  tasks.json                       structured tasks of the plan (TASK-nn -> criteria -> files)
  context-manifest.json            what every agent was given and read (names and sizes)
  10-human-review-decisions.json   Gate 2: the log of every human decision on the findings
  11-fix-report.md                 Coder agent, only if a human authorized fixes
  12-re-verification.txt           verification after the fix
  13-re-review.md                  Reviewer + Security re-review of the fixes
  14-evidence-summary.md           consolidated facts and the recommendation
  traceability.md                  acceptance criteria -> tests -> code -> findings -> decisions
  factory-run.json                 the whole run as structured data
  15-release-decision.json         Gate 3: the Release Manager
  factory-state.json               status, gates and history (the run's source of truth)
```

`findings.json`, `10-human-review-decisions.json` and `factory-state.json` are living files
that grow as the run advances; the rest is written once per stage.

The recommendation in `14-evidence-summary.md` (READY / NOT READY) is derived from facts and
decides nothing: the Release Manager does, and the most the factory ever reaches is
`READY_FOR_HUMAN_MERGE`.
