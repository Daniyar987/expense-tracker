from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from expense_tracker.application.service import ExpenseService
from expense_tracker.interfaces import api
from expense_tracker.storage.sqlite_repo import (
    SQLiteBudgetRepository,
    SQLiteTransactionRepository,
)
from tests.test_cli_e2e import run_cli

CSV = b"amount,category,date,is_income\n10,Food,2024-01-01,false\n"


def test_repeat_csv_after_restart(db_path: str) -> None:
    def make_service() -> ExpenseService:
        return ExpenseService(
            SQLiteTransactionRepository(db_path), SQLiteBudgetRepository(db_path)
        )

    assert make_service().import_csv(CSV) == 1
    service = make_service()
    assert service.import_csv(CSV) == 0
    assert len(service.get_all_transactions()) == 1


def test_csv_api_and_cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = str(tmp_path / "shared.db")
    source = tmp_path / "input.csv"
    source.write_bytes(CSV)
    result = run_cli(["import", str(source)], path)
    assert result.returncode == 0, result.stderr
    monkeypatch.setenv("EXPENSE_DB_PATH", path)
    monkeypatch.setattr(api, "_service", None)
    with TestClient(api.app) as client:
        response = client.post(
            "/csv/import", content=CSV, headers={"Content-Type": "text/csv"}
        )
        assert response.status_code == 200
        assert response.json() == {"imported": 0}
        response = client.get("/csv/export?from_date=2024-01-01")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/csv")
        assert "10,Food,2024-01-01,False" in response.text
        assert len(client.get("/transactions").json()) == 1
        response = client.post(
            "/csv/import",
            content=CSV + b"0,Food,2024-01-02,false\n20,Bus,2024-01-02,false\n",
            headers={"Content-Type": "text/csv"},
        )
        assert response.json() == {"imported": 2}
        response = client.post(
            "/csv/import", content=b"bad\n", headers={"Content-Type": "text/csv"}
        )
        assert response.status_code == 400
        assert len(client.get("/transactions").json()) == 3


def test_api_budget_report_route(
    service: ExpenseService, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(api, "_service", service)
    with TestClient(api.app) as client:
        response = client.post(
            "/budgets",
            json={"category": "Food", "month": "2024-01", "limit": "100"},
        )
        assert response.status_code == 200
        response = client.get("/budgets/report/2024-01")
        assert response.status_code == 200
        assert response.json()[0]["category"] == "Food"
