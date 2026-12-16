# Expense Tracker

A personal expense tracker application with CLI and Web API interfaces. Built with Python, FastAPI, and SQLite, following Clean Architecture principles.

## Features

- **Transaction Management**: Add, list, edit, and delete transactions.
- **Budgets**: Set monthly budgets per category with soft control (allows overspending with warnings).
- **Reporting**: Expense reports by category, budget reports with remaining/overspent status.
- **Date Filtering**: Filter transactions and reports by date range.
- **CSV Import/Export**: Import transactions from CSV (with safe skipping of invalid rows) and export to CSV.
- **Dual Interfaces**:
  - Command-Line Interface (CLI) via `expense-cli`.
  - RESTful Web API via FastAPI (with interactive Swagger UI).

## Architecture

The project follows a layered architecture (Clean Architecture):

- `domain/`: Core business models (`Transaction`, `Budget`) and exceptions.
- `storage/`: Data persistence layer (SQLite repositories).
- `application/`: Service layer containing business logic.
- `interfaces/`: Entry points (CLI and FastAPI).
- `utils/`: Helper utilities (CSV import/export, logging).
- `tests/`: Comprehensive test suite (unit, integration, E2E).

## Setup

```bash
# Clone the repository
git clone https://github.com/Daniyar987/expense-tracker.git
cd expense-tracker

# Install dependencies
uv sync

# Run tests
uv run pytest -v

# Run type checking
uv run mypy src tests

# Run linter
uv run ruff check src tests
```

## Usage

### CLI Interface

```bash
# Add a transaction
uv run expense-cli add --amount 500 --category Food

# List transactions (with optional date filters)
uv run expense-cli list --from 2024-01-01 --to 2024-01-31

# Edit a transaction (supports partial ID matching)
uv run expense-cli edit <transaction_id> --amount 600

# Set a monthly budget
uv run expense-cli budget set --category Food --month 2024-01 --limit 1000

# Check budget status
uv run expense-cli budget get --category Food --month 2024-01

# Export to CSV
uv run expense-cli export output.csv --from 2024-01-01 --to 2024-01-31
```

### API Interface

Start the API server:

```bash
uv run uvicorn expense_tracker.interfaces.api:app --reload
```

Open Swagger UI at http://localhost:8000/docs to explore and test all endpoints interactively.

Create transaction:

```bash
curl -X POST http://localhost:8000/transactions \
  -H "Content-Type: application/json" \
  -d '{"amount": "500", "category": "Food", "date": "2024-01-15", "is_income": false}'
```

Set budget:

```bash
curl -X POST http://localhost:8000/budgets \
  -H "Content-Type: application/json" \
  -d '{"category": "Food", "month": "2024-01", "limit": "1000"}'
```

## Environment Variables

- `EXPENSE_DB_PATH` (default: `expenses.db`) — Path to SQLite database file.
- `EXPENSE_LOG_DIR` (default: home directory) — Directory for log files.

## Profiling

Command: `uv run python profiling/profile_csv.py`

- **Data size**: 50,000 rows, 1.62 MiB.
- **Measured result**: 50,000 rows committed in 0.939 seconds with cProfile (local Python 3.13 run; timing varies by machine).
- **Conclusion**: CSV parsing and SQLite insertion are measured together. The file is buffered for hashing; valid rows are streamed into a single transaction; invalid rows are skipped and database failures roll back the batch. Memory was not measured.

## Limitations

- **Soft budget control**: Transactions are allowed even if they exceed the budget. The report shows `[OVER]` flag for categories where spending exceeds the limit.
- **Single currency**: The application uses one currency (no exchange rates).
- **No authentication**: API has no user authentication (suitable for personal use).
- **SQLite only**: No support for PostgreSQL or other databases (but architecture allows adding them).

## Course Topics Map

- **Object model and OOP** — `domain/models.py`: frozen dataclass, invariants in `__post_init__`, `__eq__`, `__hash__`.
- **Composition and polymorphism** — `storage/protocols.py`: `Protocol` for repositories, dependency injection in service.
- **Collections and protocols** — `utils/csv_importer.py`: generator for row-by-row parsing (the file bytes are buffered for hashing), context managers for DB connections.
- **Modules and packages** — `interfaces/cli.py` and `interfaces/api.py`: entry points, clear imports.
- **Environments and dependencies** — `pyproject.toml`, `uv.lock`, `.env.example`.
- **Typing and analysis** — All public functions annotated, `mypy` strict mode, `ruff` linter and formatter.
- **Errors and resources** — `domain/exceptions.py`, validation in models, context managers for DB.
- **Testing and debugging** — `tests/`: unit, integration, E2E, regression test for CSV import.
- **Logging** — `utils/logging_config.py`, logging in CLI and API, separate from stdout.
- **Profiling** — `profiling/profile_csv.py`: `cProfile` measurement with conclusion.
- **Git** — Release history (`v2.1.0` and the `v2.2.0` release candidate), feature branches, reviewed pull requests, self-review in `SELF_REVIEW.md`.

## Bug Investigation

**Bug**: FastAPI route `/budgets/report/{month}` returned 404 instead of the budget report.

**Root cause**: The general route `/budgets/{category}/{month}` was registered before the specific route `/budgets/report/{month}`. FastAPI matched `"report"` as a category name and looked for a budget with `category="report"`, which didn't exist.

**Fix**: Reordered route declarations so that specific routes (like `/budgets/report/{month}`) are registered before general routes (like `/budgets/{category}/{month}`).

**Regression test**: `test_api_budget_report_route` verifies the specific HTTP route. `test_batch_rolls_back` separately verifies atomic database writes.

## Object Lifecycles

- **Transaction**: Created in `ExpenseService.add_transaction()` → passed to `repository.add()` → saved to SQLite. Object is immutable (frozen), passed by reference.
- **Budget**: Created in `ExpenseService.set_budget()` → passed to `budget_repository.add()`. On repeated call with same category + month, replaces the old one (`INSERT OR REPLACE`).

## Example: References

```python
tx = service.add_transaction(amount=100, category="Food")
# tx.id = "abc123..."
# tx.amount = Decimal("100")

# Pass to repository — object is not copied
repository.add(tx)

# tx remains the same object (immutable, safe)
assert tx.amount == Decimal("100")  # Cannot be accidentally modified
```
### Category management

Categories are registered automatically when transactions or budgets are saved.
Existing database names are backfilled on startup. Explicit category creation,
listing and deletion are available through both interfaces:

```bash
uv run expense-cli category add Food
uv run expense-cli category list
uv run expense-cli category delete Food
```

REST: `POST /categories` with `{"name":"Food"}`, `GET /categories`, and
`DELETE /categories/Food`. Duplicate names and deletion of categories referenced
by transactions or budgets are rejected. Existing financial records are retained.

## CSV through both interfaces (v2.2.0)

```bash
curl -X POST http://localhost:8000/csv/import -H "Content-Type: text/csv" --data-binary @demo_data.csv
curl http://localhost:8000/csv/export -o output.csv
```

The API accepts a raw UTF-8 CSV body (not multipart); the CLI accepts a file.
Both use the same import service. Required columns: amount, category, date,
is_income; id is optional and ignored. Invalid rows are skipped and logged
without logging their contents. Missing required headers reject the file.
A SHA-256 digest of the exact file bytes is stored in SQLite in the same
transaction as the valid rows. Importing the same bytes again returns zero
new rows, including after restart or through the other interface. Database
failures roll back both rows and digest. Different bytes are treated as a
new batch; overlapping or edited files can still create duplicates. Files
imported before this upgrade have no digest history. Deleting transactions
does not reset import history. This is file-level, not transaction-level
deduplication. The full file is buffered in memory; use trusted local files.

## Final release candidate verification

GitHub Actions verified **60 passing tests in 3.12 seconds** on Python 3.13.18 (pytest 9.2.0). The final audit covers legacy database migration, CLI category lifecycle and protected deletion, failed CSV import retry, and legitimate identical CSV rows. One Starlette TestClient deprecation warning remains; it does not fail the tests. Final verification on `main` is required before tagging v2.2.0.
