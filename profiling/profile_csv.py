"""Profiling script to measure CSV import performance.

This satisfies the course requirement:
"One reproducible measurement of an important workflow:
data size, command, time or memory, and a conclusion."
"""

import cProfile
import io
import os
import pstats
import tempfile
from pathlib import Path
from time import perf_counter

from expense_tracker.application.service import ExpenseService
from expense_tracker.storage.sqlite_repo import (
    SQLiteBudgetRepository,
    SQLiteTransactionRepository,
)
from expense_tracker.utils.csv_importer import parse_csv_transactions


def generate_large_csv(path: str, num_rows: int = 50000) -> None:
    """Generate a CSV file with many rows for profiling."""
    with open(path, "w", encoding="utf-8") as f:
        f.write("id,amount,category,date,is_income\n")
        for i in range(num_rows):
            f.write(f",{100.50},Category{i % 10},2024-01-15,false\n")


def profile_import() -> None:
    """Run the profiler on CSV import."""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".csv", delete=False, encoding="utf-8"
    ) as tmp:
        tmp_path = tmp.name

    try:
        num_rows = 50000
        generate_large_csv(tmp_path, num_rows)
        file_size_mb = os.path.getsize(tmp_path) / (1024 * 1024)

        with tempfile.TemporaryDirectory() as directory:
            db_path = str(Path(directory) / "profile.db")
            service = ExpenseService(
                SQLiteTransactionRepository(db_path),
                SQLiteBudgetRepository(db_path),
            )
            pr = cProfile.Profile()
            start = perf_counter()
            with open(tmp_path, encoding="utf-8") as f:
                pr.enable()
                count = service.import_transactions(parse_csv_transactions(f))
                pr.disable()
            elapsed = perf_counter() - start
            assert count == num_rows
            assert len(service.get_all_transactions()) == num_rows

        print("=== PROFILING RESULTS ===")
        print(f"Data size: {num_rows} rows, {file_size_mb:.2f} MB")
        print(f"Imported transactions: {count}")
        print(f"Elapsed time: {elapsed:.3f} seconds (with profiler)")
        print()

        stats_stream = io.StringIO()
        stats = pstats.Stats(pr, stream=stats_stream)
        stats.sort_stats("cumulative")
        stats.print_stats(10)
        print(stats_stream.getvalue())

        print("=== CONCLUSION ===")
        print(
            "The measured workflow parses CSV and commits rows to SQLite "
            "in one transaction. Memory usage was not measured."
        )
    finally:
        os.unlink(tmp_path)


if __name__ == "__main__":
    profile_import()