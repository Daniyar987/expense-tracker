"""Regression coverage for the final project requirements."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from expense_tracker.application.service import ExpenseService
from expense_tracker.interfaces import api
from expense_tracker.storage.sqlite_repo import (
    SQLiteBudgetRepository,
    SQLiteTransactionRepository,
)
from tests.test_cli_e2e import run_cli


def test_exact_amounts(service: ExpenseService) -> None:
    for amount in ("0.1", "0.2"):
        service.add_transaction(Decimal(amount), "Food", date(2024, 1, 1), False)
    assert service.get_report_by_category()["Food"] == Decimal("0.3")


def test_edit_recalculates_budget(service: ExpenseService) -> None:
    service.set_budget("Food", "2024-01", Decimal("5000"))
    tx = service.add_transaction(Decimal("2000"), "Food", date(2024, 1, 1), False)
    assert service.get_remaining_budget("Food", "2024-01") == Decimal("3000")
    service.update_transaction(replace(tx, amount=Decimal("1800")))
    assert service.get_remaining_budget("Food", "2024-01") == Decimal("3200")


def test_reopen_database(tmp_path: Path) -> None:
    path = str(tmp_path / "restart.db")
    tx_repo = SQLiteTransactionRepository(path)
    budget_repo = SQLiteBudgetRepository(path)
    service = ExpenseService(tx_repo, budget_repo)
    tx = service.add_transaction(Decimal("12.34"), "Food", date(2024, 1, 1), False)
    service.set_budget("Food", "2024-01", Decimal("100"))
    tx_repo.close()
    budget_repo.close()
    reopened = ExpenseService(
        SQLiteTransactionRepository(path), SQLiteBudgetRepository(path)
    )
    saved = reopened.get_transaction_by_id(tx.id)
    assert saved is not None
    assert saved.amount == Decimal("12.34")
    assert reopened.get_remaining_budget("Food", "2024-01") == Decimal("87.66")


def test_cli_and_api_share_database(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    path = str(tmp_path / "shared.db")
    result = run_cli(["add", "--amount", "12.34", "--category", "Food"], path)
    assert result.returncode == 0, result.stderr
    monkeypatch.setenv("EXPENSE_DB_PATH", path)
    monkeypatch.setattr(api, "_service", None)
    with TestClient(api.app) as client:
        response = client.get("/transactions")
        assert response.status_code == 200
        assert len(response.json()) == 1
        assert Decimal(str(response.json()[0]["amount"])) == Decimal("12.34")
        response = client.post(
            "/transactions", json={"amount": "5", "category": "Bus"}
        )
        assert response.status_code == 200
    result = run_cli(["list"], path)
    assert result.returncode == 0, result.stderr
    assert "Bus" in result.stdout
