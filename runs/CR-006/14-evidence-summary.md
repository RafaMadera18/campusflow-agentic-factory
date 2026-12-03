# Evidence summary: CR-006

- Verification: `PASS`
- Review rounds: `1`
- Findings: 0 total, 0 resolved by a fix, 0 closed by a human without a fix
- Acceptance criteria without a test: none

## Recommendation for the Release Manager

**READY** (derived from the facts below; the human decides).

- caveat: scanner semgrep was SKIPPED: that check gave no evidence

## Context given to the agents

| Stage | Prompt chars | Instructions | Sections | Files read | Files written |
|---|---|---|---|---|---|
| intake | 1818 | 257 | change_request (1561) | change_requests/CR-006-capacity-and-administrators.md (1562), campusflow/service.py (223), change_requests/CR-006-capacity-and-administrators.md (93), runs/CR-002/03-implementation-plan.md (160), runs/CR-002/04-human-plan-approval.json (160), runs/CR-002/04-human-plan-approval.md (160), runs/CR-002/05-coder-report.attempt-1.md (248), runs/CR-002/05-coder-report.attempt-10.md (160), runs/CR-002/05-coder-report.attempt-11.md (160), runs/CR-002/05-coder-report.attempt-2.md (160), runs/CR-002/05-coder-report.attempt-3.md (160), runs/CR-002/05-coder-report.attempt-4.md (320), runs/CR-002/05-coder-report.attempt-5.md (160), runs/CR-002/05-coder-report.attempt-6.md (160), runs/CR-002/05-coder-report.attempt-7.md (369), runs/CR-002/05-coder-report.attempt-8.md (78), runs/CR-002/05-coder-report.attempt-9.md (320), runs/CR-002/05-coder-report.md (387), runs/CR-002/06-test-analysis.attempt-1.md (249), runs/CR-002/06-test-analysis.attempt-10.md (160), runs/CR-002/06-test-analysis.attempt-11.md (480), runs/CR-002/06-test-analysis.attempt-3.md (160), runs/CR-002/06-test-analysis.attempt-4.md (454), runs/CR-002/06-test-analysis.attempt-5.md (160), runs/CR-002/06-test-analysis.attempt-6.md (160), runs/CR-002/06-test-analysis.attempt-7.md (160) | - |
| planner | 1713 | 152 | change_request (1561) | campusflow/service.py (223), change_requests/CR-002-authorization.md (110), change_requests/CR-006-capacity-and-administrators.md (436), docs/ROLES.md (124), runs/CR-002/00-change-request.md (110), runs/CR-002/01-intake-report.md (408), runs/CR-002/03-implementation-plan.md (577), runs/CR-002/04-human-plan-approval.json (160), runs/CR-002/04-human-plan-approval.md (160), runs/CR-002/05-coder-report.attempt-1.md (408), runs/CR-002/05-coder-report.attempt-10.md (320), runs/CR-002/05-coder-report.attempt-11.md (320), runs/CR-002/05-coder-report.attempt-2.md (320), runs/CR-002/05-coder-report.attempt-3.md (320), runs/CR-002/05-coder-report.attempt-4.md (475), runs/CR-002/05-coder-report.attempt-5.md (160), campusflow/api.py (45), campusflow/service.py (17), runs/CR-002/03-implementation-plan.md (160), runs/CR-002/04-human-plan-approval.json (160), runs/CR-002/04-human-plan-approval.md (160), runs/CR-002/05-coder-report.attempt-1.md (253), runs/CR-002/05-coder-report.attempt-10.md (160), runs/CR-002/05-coder-report.attempt-11.md (320), runs/CR-002/05-coder-report.attempt-2.md (160), runs/CR-002/05-coder-report.attempt-3.md (160), runs/CR-002/05-coder-report.attempt-4.md (160), runs/CR-002/05-coder-report.attempt-5.md (320), runs/CR-002/05-coder-report.attempt-6.md (160), runs/CR-002/05-coder-report.attempt-7.md (248), runs/CR-002/05-coder-report.attempt-8.md (238), runs/CR-002/05-coder-report.attempt-9.md (160), runs/CR-002/05-coder-report.md (160), runs/CR-002/06-test-analysis.attempt-1.md (91), runs/CR-002/06-test-analysis.attempt-4.md (160), runs/CR-002/06-test-analysis.attempt-6.md (160), runs/CR-002/06-test-analysis.attempt-8.md (283), runs/CR-002/07-verification.attempt-1.txt (271), runs/CR-002/07-verification.attempt-10.txt (163), runs/CR-002/07-verification.attempt-11.txt (221), campusflow/service.py (5197), campusflow/api.py (3262), campusflow/service.py (236), change_requests/CR-005-ambiguous-priority.md (251), change_requests/CR-006-capacity-and-administrators.md (377), runs/CR-005/00-change-request.md (251), runs/CR-005/01-intake-report.attempt-1.md (355), runs/CR-005/01-intake-report.md (668), runs/CR-005/03-implementation-plan.md (2062), campusflow/repository.py (63), campusflow/service.py (134), runs/CR-005/04-human-plan-approval.json (160), runs/CR-005/04-human-plan-approval.md (160), runs/CR-005/04b-plan-amendments.json (160), runs/CR-005/04b-plan-amendments.md (160), runs/CR-005/05-coder-report.attempt-1.md (313), runs/CR-005/05-coder-report.attempt-2.md (149), runs/CR-005/05-coder-report.attempt-3.md (313), runs/CR-005/05-coder-report.attempt-4.md (261), runs/CR-005/05-coder-report.attempt-5.md (145), runs/CR-005/05-coder-report.attempt-6.md (115), runs/CR-005/05-coder-report.attempt-7.md (160), runs/CR-005/05-coder-report.attempt-8.md (298), runs/CR-005/05-coder-report.md (318), runs/CR-005/06-test-analysis.attempt-5.md (214), runs/CR-005/07-verification.attempt-1.txt (132), runs/CR-005/07-verification.attempt-2.txt (67), runs/CR-005/07-verification.attempt-3.txt (76), runs/CR-005/07-verification.attempt-4.txt (57), runs/CR-005/07-verification.attempt-5.txt (57), runs/CR-005/07-verification.attempt-6.txt (57), runs/CR-005/07-verification.attempt-7.txt (57), runs/CR-005/07-verification.attempt-8.txt (57), runs/CR-005/08-review-report.md (160), tests/product/test_cr005.py (114), change_requests/CR-001-waitlist.md (86), change_requests/CR-004-csv-export.md (36), change_requests/CR-006-capacity-and-administrators.md (90), docs/ARCHITECTURE.md (160), docs/DEFENSE.md (93), docs/FACTORY.md (943), docs/REPO_MAP.md (312), docs/REQUIREMENTS.md (46), docs/TASKS.md (29), runs/CR-001/00-change-request.md (86), runs/CR-001/01-intake-report.md (159), runs/CR-001/03-implementation-plan.md (464), runs/CR-001/04-human-plan-approval.json (160), runs/CR-001/04-human-plan-approval.md (160), runs/CR-001/04b-plan-amendments.json (160), runs/CR-001/04b-plan-amendments.md (160), runs/CR-001/05-coder-report.attempt-1.md (280), runs/CR-001/05-coder-report.attempt-2.md (587), runs/CR-001/05-coder-report.attempt-3.md (160), tests/product/test_service.py (5504) | - |
| coder | 3156 | 693 | data: the Change Request (1561), tech_lead_conditions (902) | campusflow/service.py (5197), campusflow/repository.py (6097), campusflow/api.py (3262), campusflow/repository.py (74), campusflow/service.py (36), runs/CR-002/04-human-plan-approval.json (160), runs/CR-002/04-human-plan-approval.md (160), runs/CR-002/05-coder-report.attempt-1.md (163), runs/CR-002/05-coder-report.attempt-10.md (135), runs/CR-002/05-coder-report.attempt-11.md (160), runs/CR-002/05-coder-report.attempt-2.md (103), runs/CR-002/05-coder-report.attempt-3.md (160), runs/CR-002/05-coder-report.attempt-4.md (249), runs/CR-002/05-coder-report.attempt-5.md (144), runs/CR-002/05-coder-report.attempt-6.md (135), runs/CR-002/05-coder-report.attempt-7.md (187), runs/CR-002/05-coder-report.attempt-8.md (185), runs/CR-002/05-coder-report.attempt-9.md (320), runs/CR-002/05-coder-report.md (135), runs/CR-002/06-test-analysis.attempt-1.md (51), runs/CR-002/06-test-analysis.attempt-11.md (160), runs/CR-002/06-test-analysis.attempt-4.md (160), runs/CR-002/06-test-analysis.attempt-6.md (160), runs/CR-002/06-test-analysis.attempt-7.md (160), runs/CR-002/06-test-analysis.attempt-8.md (83), runs/CR-002/06-test-analysis.attempt-9.md (160), runs/CR-002/08-review-report.md (160), runs/CR-006/04-human-plan-approval.json (160), runs/CR-006/04-human-plan-approval.md (160), tests/product/test_service.py (5504), change_requests/CR-006-capacity-and-administrators.md (93), runs/CR-006/00-change-request.md (93), runs/CR-006/01-intake-report.md (478), runs/CR-006/03-implementation-plan.md (746), runs/CR-006/04-human-plan-approval.json (160), runs/CR-006/04-human-plan-approval.md (160), runs/CR-006/tasks.json (119), campusflow/service.py (5197), campusflow/api.py (3262) | campusflow/repository.py, campusflow/service.py, campusflow/api.py, tests/product/test_cr006.py |
| test_analyst | 3149 | 686 | data: the Change Request (1561), tech_lead_conditions (902) | tests/product/test_cr006.py (5444), docs/DEFENSE.md (174), docs/FACTORY.md (172), docs/REPO_MAP.md (104), runs/CR-001/03-implementation-plan.md (6), runs/CR-001/04b-plan-amendments.json (160), runs/CR-001/04b-plan-amendments.md (160), runs/CR-001/06-test-analysis.attempt-1.md (129), runs/CR-001/06-test-analysis.attempt-3.md (160), runs/CR-001/07-verification.attempt-1.txt (891), runs/CR-001/07-verification.attempt-2.txt (310), runs/CR-001/07-verification.attempt-3.txt (188), docs/DEFENSE.md (81), runs/CR-001/07a-semgrep-backfill.txt (160), runs/CR-002/07a-semgrep-backfill.txt (160), runs/CR-003/07a-semgrep-backfill.txt (160), runs/CR-004/07a-semgrep.txt (160), runs/CR-005/07a-semgrep-backfill.txt (160), runs/CR-006/03-implementation-plan.md (204), runs/CR-006/04-human-plan-approval.json (160), runs/CR-006/04-human-plan-approval.md (160), runs/CR-006/05-coder-report.md (111), runs/CR-006/context-manifest.json (29), runs/CR-006/tasks.json (29), runs/CR-006/05-coder-report.md (1964) | - |
| coder | 24774 | 10289 | data: the Change Request (1561), tech_lead_conditions (902), verification_failure (12022) | runs/CR-001/07-verification.attempt-1.txt (255), runs/CR-001/07-verification.attempt-2.txt (136), runs/CR-002/07-verification.attempt-1.txt (52), runs/CR-002/07-verification.attempt-10.txt (227), runs/CR-002/07-verification.attempt-11.txt (138), runs/CR-002/07-verification.attempt-3.txt (365), runs/CR-002/07-verification.attempt-4.txt (365), runs/CR-002/07-verification.attempt-5.txt (151), runs/CR-002/07-verification.attempt-8.txt (139), runs/CR-003/07-verification.attempt-1.txt (166), runs/CR-003/07-verification.attempt-2.txt (61), runs/CR-005/07-verification.attempt-1.txt (338), runs/CR-005/07-verification.attempt-2.txt (152), tests/product/test_cr005.py (5803), tests/product/test_cr006.py (5444) | tests/product/test_cr006.py |
| test_analyst | 12434 | 9971 | data: the Change Request (1561), tech_lead_conditions (902) | docs/DEFENSE.md (174), docs/FACTORY.md (172), docs/REPO_MAP.md (104), runs/CR-001/03-implementation-plan.md (6), runs/CR-001/04b-plan-amendments.json (160), runs/CR-001/04b-plan-amendments.md (160), runs/CR-001/06-test-analysis.attempt-1.md (129), runs/CR-001/06-test-analysis.attempt-3.md (160), runs/CR-001/07-verification.attempt-1.txt (891), runs/CR-001/07-verification.attempt-2.txt (310), runs/CR-001/07-verification.attempt-3.txt (188), tests/product/test_cr006.py (5526) | tests/product/test_cr006.py |
| coder | 17237 | 10202 | data: the Change Request (1561), tech_lead_conditions (902), verification_failure (4572) | - | campusflow/service.py, tests/product/test_cr006.py |
| test_analyst | 12347 | 9884 | data: the Change Request (1561), tech_lead_conditions (902) | tests/product/test_cr006.py (5347) | tests/product/test_cr006.py |
| coder | 13277 | 10331 | data: the Change Request (1561), tech_lead_conditions (902), tech_lead_amendments (483) | campusflow/api.py (3585), tests/product/test_cr006.py (5459) | campusflow/api.py, tests/product/test_cr006.py, tests/product/test_cr006.py |
| test_analyst | 13270 | 10324 | data: the Change Request (1561), tech_lead_conditions (902), tech_lead_amendments (483) | - | tests/product/test_cr006.py |
| coder | 17299 | 10668 | data: the Change Request (1561), tech_lead_conditions (902), tech_lead_amendments (483), verification_failure (3685) | campusflow/api.py (3586), tests/product/test_cr006.py (5483) | tests/product/test_cr006.py, tests/product/test_cr006.py |
| test_analyst | 13296 | 10350 | data: the Change Request (1561), tech_lead_conditions (902), tech_lead_amendments (483) | tests/product/test_cr006.py (5498) | tests/product/test_cr006.py |
| coder | 16520 | 10697 | data: the Change Request (1561), tech_lead_conditions (902), tech_lead_amendments (483), verification_failure (2877) | - | tests/product/test_cr006.py |
| test_analyst | 13325 | 10379 | data: the Change Request (1561), tech_lead_conditions (902), tech_lead_amendments (483) | - | tests/product/test_cr006.py |
| test_analyst | 13347 | 10401 | data: the Change Request (1561), tech_lead_conditions (902), tech_lead_amendments (483) | docs/DEFENSE.md (174), docs/FACTORY.md (172), docs/REPO_MAP.md (104), runs/CR-001/03-implementation-plan.md (6), runs/CR-001/04b-plan-amendments.json (160), runs/CR-001/04b-plan-amendments.md (160), runs/CR-001/06-test-analysis.attempt-1.md (129), runs/CR-001/06-test-analysis.attempt-3.md (160), runs/CR-001/07-verification.attempt-1.txt (891), runs/CR-001/07-verification.attempt-2.txt (310), runs/CR-001/07-verification.attempt-3.txt (188), tests/product/test_cr006.py (5534), campusflow/api.py (53), change_requests/CR-006-capacity-and-administrators.md (93), runs/CR-006/00-change-request.md (93), runs/CR-006/01-intake-report.md (478), runs/CR-006/03-implementation-plan.md (746), runs/CR-006/04-human-plan-approval.json (160), runs/CR-006/04-human-plan-approval.md (160), runs/CR-006/05-coder-report.attempt-1.md (270), runs/CR-006/05-coder-report.attempt-2.md (160), runs/CR-006/05-coder-report.attempt-3.md (256), runs/CR-006/05-coder-report.attempt-4.md (160), runs/CR-006/05-coder-report.attempt-5.md (160), runs/CR-006/05-coder-report.md (160), runs/CR-006/06-test-analysis.attempt-1.md (160), runs/CR-006/06-test-analysis.attempt-2.md (160), runs/CR-006/06-test-analysis.attempt-3.md (160), runs/CR-006/06-test-analysis.attempt-4.md (160), runs/CR-006/06-test-analysis.attempt-5.md (160), runs/CR-006/06-test-analysis.md (320), runs/CR-006/07-verification.attempt-1.txt (154), runs/CR-006/tasks.json (119), tests/product/test_cr006.py (208) | tests/product/test_cr006.py |
| coder | 13346 | 10400 | data: the Change Request (1561), tech_lead_conditions (902), tech_lead_amendments (483) | campusflow/api.py (3586), tests/product/test_cr006.py (5526), campusflow/api.py (3586), tests/product/test_cr006.py (5526) | campusflow/api.py, tests/product/test_cr006.py |
| test_analyst | 13339 | 10393 | data: the Change Request (1561), tech_lead_conditions (902), tech_lead_amendments (483) | docs/DEFENSE.md (174), docs/FACTORY.md (265), docs/REPO_MAP.md (104), runs/CR-001/03-implementation-plan.md (6), runs/CR-001/04b-plan-amendments.json (160), runs/CR-001/04b-plan-amendments.md (160), runs/CR-001/06-test-analysis.attempt-1.md (129), runs/CR-001/06-test-analysis.attempt-3.md (160), runs/CR-001/07-verification.attempt-1.txt (891), runs/CR-001/07-verification.attempt-2.txt (310), runs/CR-001/07-verification.attempt-3.txt (169), tests/product/test_cr006.py (5526) | tests/product/test_cr006.py |
| reviewer (review round 1) | 22376 | 710 | docs/REQUIREMENTS.md (1158), docs/SPEC.md (549), docs/ARCHITECTURE.md (1241), change_request (1561), implementation_plan (5057), git_diff (9434), verification (2666) | - | - |
| security (review round 1) | 26995 | 754 | docs/REQUIREMENTS.md (1158), docs/SPEC.md (549), docs/ARCHITECTURE.md (1241), change_request (1561), implementation_plan (5057), git_diff (9434), verification (2666), scanner_evidence (4575) | - | - |

## Evidence files

- `00-change-request.md`
- `01-intake-report.md`
- `03-implementation-plan.md`
- `04-human-plan-approval.json`
- `04-human-plan-approval.md`
- `04b-plan-amendments.json`
- `04b-plan-amendments.md`
- `05-coder-report.attempt-1.md`
- `05-coder-report.attempt-2.md`
- `05-coder-report.attempt-3.md`
- `05-coder-report.attempt-4.md`
- `05-coder-report.attempt-5.md`
- `05-coder-report.attempt-6.md`
- `05-coder-report.md`
- `06-test-analysis.attempt-1.md`
- `06-test-analysis.attempt-2.md`
- `06-test-analysis.attempt-3.md`
- `06-test-analysis.attempt-4.md`
- `06-test-analysis.attempt-5.md`
- `06-test-analysis.attempt-6.md`
- `06-test-analysis.attempt-7.md`
- `06-test-analysis.md`
- `07-verification.attempt-1.txt`
- `07-verification.attempt-2.txt`
- `07-verification.attempt-3.txt`
- `07-verification.attempt-4.txt`
- `07-verification.attempt-5.txt`
- `07-verification.attempt-6.txt`
- `07-verification.txt`
- `07a-semgrep-backfill.txt`
- `07a-semgrep.txt`
- `07b-pip-audit.txt`
- `07c-secret-scan.txt`
- `08-review-report.md`
- `09-security-report.md`
- `10-human-review-decisions.json`
- `10-human-review-decisions.md`
- `15-release-decision.json`
- `15-release-decision.md`
- `context-manifest.json`
- `factory-run.json`
- `factory-state.json`
- `findings.json`
- `tasks.json`
- `traceability.attempt-1.md`
- `traceability.md`
