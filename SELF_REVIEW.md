# Self-Review: Phase 2

## Changes
- Added Budget model and repository
- Added budget CLI commands (set, get, report, delete)
- Added budget API endpoints (CRUD + report)
- Added CSV export functionality
- Added E2E tests for CLI
- Added tests for budget domain and service
- Fixed CSV import to skip invalid rows
- Fixed route ordering in FastAPI (specific before general)
- Fixed SRP violation (budgets table creation moved to BudgetRepository)

## Design Decisions
1. **Soft budget control**: Transactions allowed even if they exceed budget. Report shows [OVER] flag.
2. **Safe CSV import**: Invalid rows are skipped and logged, not crashing the entire import.
3. **Prefix ID matching**: CLI commands support partial ID for convenience.

## Bug Fixed
- FastAPI route `/budgets/report/{month}` returned 404 because general route `/budgets/{category}/{month}` was registered first. Fixed by reordering route declarations.

## Tests Added
- 14 budget tests (domain + service)
- 3 CLI E2E tests
- 7 CSV import tests
- 3 regression tests updated

## Checklist
- [x] All tests pass (60 passed on GitHub for v2.2.0 candidate)
- [x] mypy strict mode passes
- [x] ruff check passes
- [x] ruff format passes
- [x] README updated

## Audit fixes
- File-backed budget connections are opened per operation.
- CSV import writes valid rows in a single database transaction; the current shared import reads file bytes for SHA-256 deduplication.
- Invalid flags, missing fields and non-finite amounts are rejected.
- API validation errors return HTTP 400.
- Verification: 44 tests passed on GitHub CI #9. The four additional tests for exact amounts, budget editing, database reopening and shared CLI/API storage bring the local total to 48. CI #12 succeeded for v2.1.0; v2.2.0 candidate CI verified 60 tests.

### Final category update

Added a persistent category registry, legacy-name backfill, shared service,
CLI and API operations, and tests for duplicate names and protected deletion.

## v2.2.0 update

- Shared CSV import service with persistent exact-file SHA-256 deduplication.
- Raw CSV import and downloadable CSV export in REST API.
- Invalid headers rejected; invalid rows skipped without logging row contents.
- File digest and valid rows committed atomically; legacy imports are not tracked.
- Version metadata aligned with the proposed release.

## Final release audit

- GitHub pytest: 60 passed, 1 warning in 3.12s (Python 3.13.18).
- Added tests for legacy database migration, CLI category lifecycle and protected deletion, failed import retry, and legitimate identical rows.
- Remaining warning: Starlette TestClient HTTP client deprecation. No warning suppression or unverified dependency replacement was applied.
- Final main-branch CI and release tag remain to be verified.
