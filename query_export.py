"""
Run analytics query joining all core tables and export `transaction_summary.csv`.

Usage:
    python query_export.py
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd


DB_PATH = Path("ecommerce.db")
OUT_PATH = Path("transaction_summary.csv")


QUERY = """
WITH txn_metrics AS (
    SELECT
        t.transaction_id,
        t.transaction_date,
        t.status,
        t.payment_method,
        t.user_id,
        u.full_name AS user_name,
        u.email AS user_email,
        u.country AS user_country,
        COUNT(ti.txn_item_id) AS line_items,
        SUM(ti.quantity) AS total_quantity,
        ROUND(SUM(ti.line_total), 2) AS line_total_amount,
        ROUND(SUM(ti.quantity * ti.unit_price), 2) AS qty_price_amount,
        COUNT(DISTINCT i.category_id) AS distinct_categories,
        GROUP_CONCAT(DISTINCT c.dept) AS departments_involved
    FROM transactions t
    JOIN users u ON t.user_id = u.user_id
    JOIN txn_items ti ON t.transaction_id = ti.transaction_id
    JOIN items i ON ti.item_id = i.item_id
    LEFT JOIN categories c ON i.category_id = c.category_id
    GROUP BY
        t.transaction_id,
        t.transaction_date,
        t.status,
        t.payment_method,
        t.user_id,
        u.full_name,
        u.email,
        u.country
)
SELECT
    tm.transaction_id,
    tm.transaction_date,
    tm.status,
    tm.payment_method,
    tm.user_id,
    tm.user_name,
    tm.user_email,
    tm.user_country,
    tm.line_items,
    tm.total_quantity,
    tm.line_total_amount,
    tm.qty_price_amount,
    t.subtotal,
    t.shipping_fee,
    t.tax,
    t.total_amount,
    t.currency,
    tm.distinct_categories,
    tm.departments_involved
FROM txn_metrics tm
JOIN transactions t ON tm.transaction_id = t.transaction_id
ORDER BY tm.transaction_date DESC
LIMIT 200;
"""


def run_query() -> pd.DataFrame:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"SQLite database not found at {DB_PATH}")

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        return pd.read_sql_query(QUERY, conn)


def export(df: pd.DataFrame) -> None:
    df.to_csv(OUT_PATH, index=False)
    print(f"Exported {OUT_PATH} ({len(df)} rows)")


def main() -> None:
    df = run_query()
    export(df)


if __name__ == "__main__":
    main()


