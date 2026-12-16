"""Regression checks for legacy databases and CSV import integrity."""

import sqlite3
from decimal import Decimal
from pathlib import Path

import pytest

from expense_tracker.domain.exceptions import ExpenseTrackerError
from tests.test_categories import make_service
from tests.test_cli_e2e import run_cli
from tests.test_csv_workflows import CSV


def test_legacy_database_migration(tmp_path: Path) -> None:
    path = tmp_path / "legacy.db"
    with sqlite3.connect(path) as conn:
        conn.executescript("""
            CREATE TABLE transactions (id TEXT PRIMARY KEY, amount TEXT NOT NULL,
                category TEXT NOT NULL, date TEXT NOT NULL, is_income INTEGER NOT NULL);
            CREATE TABLE budgets (id TEXT PRIMARY KEY, category TEXT NOT NULL,
                month TEXT NOT NULL, budget_limit TEXT NOT NULL,
                UNIQUE(category, month));
            INSERT INTO transactions VALUES ('legacy', '12.34', 'Food',
                '2024-01-01', 0);
            INSERT INTO budgets VALUES ('budget', 'Rent', '2024-01', '100');
        """)
    service = make_service(path)
    assert {c.name for c in service.list_categories()} == {"Food", "Rent"}
    assert service.get_all_transactions()[0].amount == Decimal("12.34")
    budget = service.get_budget("Rent", "2024-01")
    assert budget is not None and budget.limit == Decimal("100")
    for name in ("Food", "Rent"):
        with pytest.raises(ExpenseTrackerError):
            service.delete_category(name)
    assert len(make_service(path).list_categories()) == 2


def test_cli_category_lifecycle(tmp_path: Path) -> None:
    db = str(tmp_path / "cli.db")
    assert run_cli(["category", "add", "Food"], db).returncode == 0
    assert run_cli(["category", "add", "Food"], db).returncode != 0
    assert "Food" in run_cli(["category", "list"], db).stdout
    assert run_cli(["category", "delete", "Food"], db).returncode == 0
    assert "Food" not in run_cli(["category", "list"], db).stdout
    assert run_cli(["category", "delete", "Food"], db).returncode != 0


def test_cli_category_in_use(tmp_path: Path) -> None:
    db = str(tmp_path / "cli.db")
    result = run_cli(["add", "--amount", "10", "--category", "Food"], db)
    assert result.returncode == 0, result.stderr
    assert run_cli(["category", "delete", "Food"], db).returncode != 0
    assert "Food" in run_cli(["list"], db).stdout


def test_failed_csv_does_not_register_digest(tmp_path: Path) -> None:
    path = tmp_path / "csv.db"
    service = make_service(path)
    for _ in range(2):
        with pytest.raises(ValueError):
            service.import_csv(b"invalid\n")
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM csv_imports").fetchone()[0] == 0
    assert service.import_csv(CSV) == 1
    assert make_service(path).import_csv(CSV) == 0


def test_csv_identical_rows_are_legitimate(tmp_path: Path) -> None:
    service = make_service(tmp_path / "csv.db")
    content = CSV + CSV.splitlines(keepends=True)[1]
    assert service.import_csv(content) == 2
    assert service.import_csv(content) == 0
    assert len(service.get_all_transactions()) == 2
