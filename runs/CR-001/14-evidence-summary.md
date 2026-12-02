# Evidence summary: CR-001

- Verification: `PASS`
- Review rounds: `2`
- Findings: 1 total, 1 resolved by a fix, 0 closed by a human without a fix
- Acceptance criteria without a test: none

## Recommendation for the Release Manager

**READY** (derived from the facts below; the human decides).

- caveat: scanner semgrep was SKIPPED: that check gave no evidence

## Context given to the agents

| Stage | Prompt chars | Instructions | Sections | Files read | Files written |
|---|---|---|---|---|---|
| intake | 824 | 257 | change_request (567) | change_requests/CR-001-waitlist.md (568), docs/REQUIREMENTS.md (1158), docs/SPEC.md (549), campusflow/service.py (3007) | - |
| planner | 719 | 152 | change_request (567) | change_requests/CR-001-waitlist.md (568), campusflow/domain.py (217), campusflow/repository.py (3908), campusflow/service.py (3007), campusflow/api.py (2608), tests/product/test_service.py (4078), docs/REQUIREMENTS.md (1158), docs/SPEC.md (549), docs/ARCHITECTURE.md (1241) | - |
| coder | 1933 | 700 | data: the Change Request (567), tech_lead_conditions (666) | campusflow/domain.py (217), campusflow/repository.py (3908), campusflow/service.py (3007), campusflow/api.py (2608), tests/product/test_service.py (4078) | campusflow/domain.py, campusflow/repository.py, campusflow/repository.py, campusflow/service.py, campusflow/api.py, tests/product/test_service.py, tests/product/test_cr001.py |
| test_analyst | 1926 | 693 | data: the Change Request (567), tech_lead_conditions (666) | tests/product/test_cr001.py (2642) | tests/product/test_cr001_strengthened.py |
| coder | 25895 | 14942 | data: the Change Request (567), tech_lead_conditions (666), verification_failure (9720) | campusflow/api.py (2584), campusflow/repository.py (5523), campusflow/service.py (3490), tests/product/test_service.py (4116), tests/product/test_cr001.py (2642), tests/product/test_cr001_strengthened.py (3252) | campusflow/api.py, campusflow/repository.py, campusflow/service.py, tests/product/test_service.py, tests/product/test_cr001.py, tests/product/test_cr001_strengthened.py |
| test_analyst | 15857 | 14624 | data: the Change Request (567), tech_lead_conditions (666) | tests/product/test_cr001.py (2683), tests/product/test_service.py (4090) | tests/product/test_cr001.py |
| coder | 21631 | 16187 | data: the Change Request (567), tech_lead_conditions (666), verification_failure (4211) | - | tests/product/test_cr001.py, tests/product/test_cr001_strengthened.py |
| test_analyst | 17102 | 15869 | data: the Change Request (567), tech_lead_conditions (666) | tests/product/test_cr001.py (3245), tests/product/test_cr001_strengthened.py (3240) | tests/product/test_cr001_analyst_strengthening.py |
| coder | 22066 | 20453 | data: the Change Request (567), tech_lead_conditions (666), tech_lead_amendments (380) | - | tests/product/test_cr001_analyst_strengthening.py |
| test_analyst | 22059 | 20446 | data: the Change Request (567), tech_lead_conditions (666), tech_lead_amendments (380) | - | tests/product/test_cr001_analyst_strengthening.py |
| reviewer (review round 1) | 29822 | 710 | docs/REQUIREMENTS.md (1158), docs/SPEC.md (549), docs/ARCHITECTURE.md (1241), change_request (567), implementation_plan (3958), git_diff (19490), verification (2149) | - | - |
| security (review round 1) | 34430 | 754 | docs/REQUIREMENTS.md (1158), docs/SPEC.md (549), docs/ARCHITECTURE.md (1241), change_request (567), implementation_plan (3958), git_diff (19490), verification (2149), scanner_evidence (4564) | - | - |
| fix_coder | 23200 | 20906 | data: the Change Request (567), tech_lead_conditions (666), tech_lead_amendments (380), data: the findings to fix and the human decision on each (681) | tests/product/test_cr001_analyst_strengthening.py (4059), campusflow/repository.py (5596), campusflow/service.py (3464), tests/product/test_service.py (4090) | campusflow/repository.py, campusflow/service.py, tests/product/test_service.py |
| fix_coder | 27473 | 22043 | data: the Change Request (567), tech_lead_conditions (666), tech_lead_amendments (380), data: the findings to fix and the human decision on each (681), verification_failure (3136) | campusflow/repository.py (5684), tests/product/test_service.py (5498) | campusflow/repository.py, tests/product/test_service.py |
| reviewer (review round 2) | 31617 | 998 | docs/REQUIREMENTS.md (1158), docs/SPEC.md (549), docs/ARCHITECTURE.md (1241), change_request (567), implementation_plan (3958), git_diff (20316), verification (2149), findings_to_recheck (681) | - | - |
| security (review round 2) | 35290 | 788 | docs/REQUIREMENTS.md (1158), docs/SPEC.md (549), docs/ARCHITECTURE.md (1241), change_request (567), implementation_plan (3958), git_diff (20316), verification (2149), scanner_evidence (4564) | - | - |

## Evidence files

- `00-change-request.md`
- `01-intake-report.md`
- `03-implementation-plan.md`
- `04-human-plan-approval.json`
- `04b-plan-amendments.json`
- `05-coder-report.attempt-1.md`
- `05-coder-report.attempt-2.md`
- `05-coder-report.attempt-3.md`
- `05-coder-report.md`
- `06-test-analysis.attempt-1.md`
- `06-test-analysis.attempt-2.md`
- `06-test-analysis.attempt-3.md`
- `06-test-analysis.md`
- `07-verification.attempt-1.txt`
- `07-verification.attempt-2.txt`
- `07-verification.attempt-3.txt`
- `07-verification.txt`
- `07a-semgrep-backfill.txt`
- `07a-semgrep.attempt-1.txt`
- `07a-semgrep.txt`
- `07b-pip-audit.attempt-1.txt`
- `07b-pip-audit.txt`
- `07c-secret-scan.attempt-1.txt`
- `07c-secret-scan.txt`
- `08-review-report.md`
- `09-security-report.md`
- `10-human-review-decisions.json`
- `11-fix-report.attempt-1.md`
- `11-fix-report.md`
- `12-re-verification.attempt-1.txt`
- `12-re-verification.txt`
- `13-re-review.md`
- `14-evidence-summary.attempt-1.md`
- `15-release-decision.json`
- `context-manifest.json`
- `factory-run.attempt-1.json`
- `factory-run.json`
- `factory-state.json`
- `findings.json`
- `tasks.json`
- `traceability.attempt-1.md`
- `traceability.attempt-2.md`
- `traceability.md`
