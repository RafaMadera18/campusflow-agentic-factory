CODER REPORT

Files changed:
- `campusflow/repository.py`: Added optional `commit=True` parameter to `remove_registration` and `update_registration_status` to allow execution inside an atomic transaction without intermediate commits.
- `campusflow/service.py`: Wrapped cancellation and promotion inside `with self.repository.connection:` using `commit=False` operations so that cancellation and promotion occur atomically in a single transaction.
- `tests/product/test_service.py`: Added regression test `test_hf_01_atomic_cancellation_and_promotion_rollback_on_failure` covering atomic cancellation/promotion and rollback on failure.

Mapping of plan to findings:
- **HF-01 [MUST_FIX]**: Cancelar y promover no es atomico -> Addressed by removing intermediate commits in repository methods and executing removal + promotion inside a single transaction block with rollback verification test.

FIX REPORT:
- **HF-01**: Updated `remove_registration` and `update_registration_status` in `SQLiteCampusFlowRepository` to accept `commit=True` (defaulting to True). Updated `cancel()` in `CampusFlowService` to perform both removal and promotion within `with self.repository.connection:` without intermediate commits. Added regression test `test_hf_01_atomic_cancellation_and_promotion_rollback_on_failure` in `tests/product/test_service.py`.