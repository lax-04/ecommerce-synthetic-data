"""
Simple smoke tests for the synthetic ecommerce pipeline.

Run:
    python tests_pipeline.py
"""

from __future__ import annotations

import csv
import os
import sqlite3
import sys
from pathlib import Path


DB_PATH = Path("ecommerce.db")
CSV_FILES = [
    Path("users.csv"),
    Path("categories.csv"),
    Path("items.csv"),
    Path("transactions.csv"),
    Path("txn_items.csv"),
    Path("transaction_summary.csv"),
]

EXPECTED = {
    "users": 400,
    "categories": 10,
    "items": 300,
    "transactions": 1_800,
}

EXPECTED_TXNITEMS_MEAN = EXPECTED["transactions"] * 2  # avg items per txn ≈ 2
TXNITEMS_TOLERANCE = 0.35
EXPECTED_SUMMARY_ROWS = 200


def fail(message: str, failures: list[str]) -> None:
    failures.append(message)


def verify_csv_files(failures: list[str]) -> None:
    for csv_path in CSV_FILES:
        if not csv_path.exists():
            fail(f"Missing file: {csv_path}", failures)


def count_csv_rows(csv_path: Path) -> int:
    with csv_path.open(newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        next(reader, None)  # skip header
        return sum(1 for _ in reader)


def verify_summary_rows(failures: list[str]) -> None:
    summary_path = Path("transaction_summary.csv")
    if summary_path.exists():
        rows = count_csv_rows(summary_path)
        if rows != min(EXPECTED_SUMMARY_ROWS, EXPECTED["transactions"]):
            fail(
                f"transaction_summary.csv rows {rows} != expected {EXPECTED_SUMMARY_ROWS}",
                failures,
            )
    else:
        fail("Missing file: transaction_summary.csv", failures)


def verify_database(failures: list[str]) -> None:
    if not DB_PATH.exists():
        fail(f"Missing DB file: {DB_PATH}", failures)
        return

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys = ON;")

    cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = {row[0] for row in cur.fetchall()}
    expected_tables = {"users", "categories", "items", "transactions", "txn_items"}
    missing = expected_tables - tables
    if missing:
        fail(f"Missing tables: {missing}", failures)

    def get_count(table: str) -> int:
        cur.execute(f"SELECT COUNT(*) FROM {table};")
        return cur.fetchone()[0]

    try:
        counts = {tbl: get_count(tbl) for tbl in expected_tables}
    except sqlite3.DatabaseError as exc:
        conn.close()
        fail(f"Count read error: {exc}", failures)
        return

    for tbl, expected in EXPECTED.items():
        actual = counts.get(tbl, -1)
        if actual != expected:
            fail(f"{tbl} count {actual} != expected {expected}", failures)

    cti = counts.get("txn_items", 0)
    low = int(EXPECTED_TXNITEMS_MEAN * (1 - TXNITEMS_TOLERANCE))
    high = int(EXPECTED_TXNITEMS_MEAN * (1 + TXNITEMS_TOLERANCE))
    if not (low <= cti <= high):
        fail(f"txn_items count {cti} outside expected range [{low},{high}]", failures)

    cur.execute(
        """
        SELECT COUNT(*) FROM txn_items ti
        LEFT JOIN transactions t ON ti.transaction_id = t.transaction_id
        WHERE t.transaction_id IS NULL;
        """
    )
    orphan_tx = cur.fetchone()[0]
    if orphan_tx != 0:
        fail(f"{orphan_tx} txn_items reference missing transactions", failures)

    cur.execute(
        """
        SELECT COUNT(*) FROM txn_items ti
        LEFT JOIN items i ON ti.item_id = i.item_id
        WHERE i.item_id IS NULL;
        """
    )
    orphan_items = cur.fetchone()[0]
    if orphan_items != 0:
        fail(f"{orphan_items} txn_items reference missing items", failures)

    cur.execute(
        """
        SELECT COUNT(*) FROM transactions t
        LEFT JOIN users u ON t.user_id = u.user_id
        WHERE u.user_id IS NULL;
        """
    )
    orphan_users = cur.fetchone()[0]
    if orphan_users != 0:
        fail(f"{orphan_users} transactions reference missing users", failures)

    conn.close()


def main() -> None:
    failures: list[str] = []
    verify_csv_files(failures)
    verify_summary_rows(failures)
    verify_database(failures)

    if failures:
        print("TESTS FAILED — issues found:")
        for msg in failures:
            print(" -", msg)
        sys.exit(2)

    print("ALL TESTS PASSED")
    sys.exit(0)


if __name__ == "__main__":
    main()


