# Repository Map

| Path | Purpose |
|---|---|
| `campusflow/domain.py` | Product entities |
| `campusflow/repository.py` | SQLite persistence |
| `campusflow/service.py` | Business rules |
| `campusflow/api.py` | HTTP adapter |
| `factory_app/agent.py` | ADK root agent |
| `docs/FACTORY.md` | Factory design: state machine, gates, agent contracts, known gaps |
| `scripts/build_dashboard.py` | Build a static HTML dashboard of the runs (`runs/dashboard.html`, not versioned) |
| `skills/run-change-request/` | Reusable agent skill: how to run a Change Request through the factory without crossing a gate |
| `docs/DEFENSE.md` | Runbook for the live defense: script, contingencies, what replay covers |
| `scripts/preflight.py` | Check the machine (key, Docker, cassettes, which model answers) before a demo |
| `docs/ROLES.md` | The four human roles, who held them and how they rotate |
| `scripts/refresh_run_summary.py` | Rebuild the traceability and run summary of a finished run |
| `factory_app/agents.py` | Specialized agents |
| `factory_app/tools.py` | Bounded tools |
| `factory_app/prompts.py` | Agent contracts |
| `factory_app/run_state.py` | Run state machine and human gates |
| `factory_app/planning_runner.py` | Intake -> Planner orchestration |
| `factory_app/coding_runner.py` | Coder -> Test Analyst -> Verification Gate |
| `factory_app/verification.py` | Deterministic verification gate (pytest, ruff, weakened-tests guard) |
| `factory_app/weakening_guard.py` | Fails the gate when a test was deleted, weakened or skipped |
| `factory_app/review_runner.py` | Independent Reviewer + Security (first review and re-review) + scanners |
| `factory_app/findings.py` | Structured findings: parsing agent reports and tracking human decisions |
| `factory_app/fix_runner.py` | Fix only the authorized findings, then re-verify |
| `factory_app/traceability.py` | Acceptance criteria -> tests -> code -> findings -> decisions |
| `factory_app/runner_common.py` | Helpers shared by the runners |
| `factory_app/cassette.py` | Opt-in Gemini calls; record and replay agent answers |
| `factory_app/context_manifest.py` | What every agent was given and read |
| `factory_app/tasks.py` | Structured tasks of a plan (TASK-nn -> criteria -> files) |
| `factory_app/deterministic_findings.py` | Scanner and scope findings, no model involved |
| `factory_app/evals.py` | Evaluation scenarios E01-E08, metrics and comparison |
| `factory_app/evidence_runner.py` | Evidence consolidation and release-gate handoff |
| `change_requests/` | Work input |
| `scripts/` | Deterministic run/gate helpers |
| `scripts/run_coding.py` | CLI for the implementation slice |
| `scripts/run_review.py` | CLI for the review and security slice (also the re-review) |
| `scripts/decide_finding.py` | Record the human decision on one finding |
| `scripts/raise_finding.py` | Raise a review finding the agents missed (`HF-nn`) |
| `scripts/record_fix.py` | Record a correction a person made by hand to a stuck run and verify it |
| `scripts/amend_plan.py` | Record the Tech Lead's guidance on an approved plan of a stuck run |
| `scripts/run_fix.py` | CLI for the fix slice |
| `scripts/show_context.py` | Show the context manifest of a run |
| `scripts/scan_secrets.py` | Secret scan (also runs in CI) |
| `scripts/run_evals.py` | Run the evaluation suite or read the metrics of a real run |
| `scripts/compare_evals.py` | Compare two evaluation results |
| `scripts/consolidate_evidence.py` | CLI for evidence and release-gate handoff |
| `tests/factory/` | Factory tests with fake agents ($0 Gemini) |
| `tests/` | Product, factory and eval tests |
| `runs/` | Generated evidence |
| `evals/` | Evaluation results and how to read them |
| `cassettes/` | Recorded agent answers, replayed for free |
