"""Regression tests for the audit fixes."""

import io
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from expense_tracker.application.service import ExpenseService
from expense_tracker.domain.models import Budget, Transaction
from expense_tracker.interfaces import api
from expense_tracker.storage.sqlite_repo import (
    SQLiteBudgetRepository,
    SQLiteTransactionRepository,
)
from expense_tracker.utils.csv_importer import parse_csv_transactions


def test_budget_repository_across_threads(db_path: str) -> None:
    repo = SQLiteBudgetRepository(db_path)
    budget = Budget("Food", "2024-01", Decimal("100"))
    with ThreadPoolExecutor(max_workers=2) as pool:
        pool.submit(repo.add, budget).result()
        result = pool.submit(repo.get_by_category_and_month, "Food", "2024-01")
        assert result.result() == budget


def test_batch_rolls_back(db_path: str) -> None:
    repo = SQLiteTransactionRepository(db_path)
    tx = Transaction(Decimal("10"), "Food", date(2024, 1, 1))
    with pytest.raises(sqlite3.IntegrityError):
        repo.add_many(iter([tx, tx]))
    assert repo.get_all() == []
    assert repo.add_many(iter([tx])) == 1
    assert repo.get_all() == [tx]


def test_invalid_csv_flags_and_missing_fields() -> None:
    data = io.StringIO(
        "amount,category,date,is_income\n"
        "10,Food,2024-01-01,truue\n"
        "10,Food,2024-01-01\n"
        "NaN,Food,2024-01-01,false\n"
        "10,Food,2024-01-01,no\n"
    )
    rows = list(parse_csv_transactions(data))
    assert len(rows) == 1
    assert not rows[0].is_income


def test_api_validation(
    service: ExpenseService, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(api, "_service", service)
    client = TestClient(api.app)
    for invalid in (
        {"date": "2024-99-99"},
        {"category": " "},
        {"amount": "NaN"},
        {"amount": "Infinity"},
    ):
        response = client.post(
            "/transactions", json={"amount": "10", "category": "Food", **invalid}
        )
        assert response.status_code == 400
    tx = client.post("/transactions", json={"amount": "10", "category": "Food"}).json()
    response = client.put("/transactions/" + tx["id"], json={"category": ""})
    assert response.status_code == 400
    assert client.get("/transactions?from_date=invalid").status_code == 400
    response = client.post(
        "/budgets", json={"category": "Food", "month": "2024-99", "limit": "10"}
    )
    assert response.status_code == 400
