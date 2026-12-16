from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from expense_tracker.application.service import ExpenseService
from expense_tracker.domain.exceptions import ExpenseTrackerError
from expense_tracker.interfaces import api
from expense_tracker.storage.sqlite_repo import (
    SQLiteBudgetRepository,
    SQLiteCategoryRepository,
    SQLiteTransactionRepository,
)


def make_service(path: Path) -> ExpenseService:
    db = str(path)
    return ExpenseService(
        SQLiteTransactionRepository(db),
        SQLiteBudgetRepository(db),
        SQLiteCategoryRepository(db),
    )


def test_category_lifecycle(tmp_path: Path) -> None:
    path = tmp_path / "test.db"
    service = make_service(path)
    service.add_category("Food")
    with pytest.raises(ExpenseTrackerError):
        service.add_category("Food")
    assert make_service(path).list_categories()[0].name == "Food"
    service.delete_category("Food")
    assert service.list_categories() == []


def test_category_with_transaction(tmp_path: Path) -> None:
    service = make_service(tmp_path / "test.db")
    tx = service.add_transaction(Decimal("1"), "Food", date.today(), False)
    with pytest.raises(ExpenseTrackerError):
        service.delete_category("Food")
    assert service.get_transaction_by_id(tx.id) is not None
    service.delete_transaction(tx.id)
    service.delete_category("Food")


def test_category_with_budget(tmp_path: Path) -> None:
    service = make_service(tmp_path / "test.db")
    service.set_budget("Food", "2026-01", Decimal("10"))
    with pytest.raises(ExpenseTrackerError):
        service.delete_category("Food")
    assert service.get_budget("Food", "2026-01") is not None


def test_category_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path / "test.db")
    monkeypatch.setattr(api, "_service", service)
    with TestClient(api.app) as client:
        assert client.post("/categories", json={"name": "Food"}).status_code == 201
        assert client.get("/categories").json() == [{"name": "Food"}]
        assert client.delete("/categories/Food").status_code == 200
        assert client.get("/categories").json() == []
