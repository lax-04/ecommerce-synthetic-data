"""
Create `ecommerce.db` and ingest generated CSVs into normalized SQLite tables.

Usage:
    python ingest_sqlite.py
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd


DB_PATH = Path("ecommerce.db")
CSV_FILES = {
    "users": Path("users.csv"),
    "categories": Path("categories.csv"),
    "items": Path("items.csv"),
    "transactions": Path("transactions.csv"),
    "txn_items": Path("txn_items.csv"),
}


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS txn_items;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS items;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    user_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    signup_date TEXT,
    country TEXT
);

CREATE TABLE categories (
    category_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    dept TEXT
);

CREATE TABLE items (
    item_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category_id INTEGER,
    price REAL NOT NULL,
    inventory INTEGER,
    FOREIGN KEY (category_id) REFERENCES categories(category_id) ON DELETE SET NULL
);

CREATE TABLE transactions (
    transaction_id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    transaction_date TEXT,
    payment_method TEXT,
    status TEXT,
    num_items INTEGER NOT NULL,
    subtotal REAL NOT NULL,
    shipping_fee REAL NOT NULL,
    tax REAL NOT NULL,
    total_amount REAL NOT NULL,
    currency TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE txn_items (
    txn_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_id INTEGER NOT NULL,
    item_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL,
    line_total REAL NOT NULL,
    FOREIGN KEY (transaction_id) REFERENCES transactions(transaction_id) ON DELETE CASCADE,
    FOREIGN KEY (item_id) REFERENCES items(item_id) ON DELETE RESTRICT
);

CREATE INDEX idx_transactions_user ON transactions(user_id);
CREATE INDEX idx_txnitems_txn ON txn_items(transaction_id);
CREATE INDEX idx_items_category ON items(category_id);
"""


def load_data() -> dict[str, pd.DataFrame]:
    dataframes: dict[str, pd.DataFrame] = {}
    for name, path in CSV_FILES.items():
        if not path.exists():
            raise FileNotFoundError(f"Missing required CSV: {path}")
        dataframes[name] = pd.read_csv(path)
    return dataframes


def ingest(dataframes: dict[str, pd.DataFrame]) -> None:
    # Use isolation_level=None to manage transactions manually.
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(SCHEMA_SQL)

        dataframes["users"].to_sql("users", conn, if_exists="append", index=False)
        dataframes["categories"].to_sql("categories", conn, if_exists="append", index=False)
        dataframes["items"].to_sql("items", conn, if_exists="append", index=False)
        dataframes["transactions"].to_sql("transactions", conn, if_exists="append", index=False)
        dataframes["txn_items"].to_sql("txn_items", conn, if_exists="append", index=False)


def main() -> None:
    dataframes = load_data()
    ingest(dataframes)
    print(f"Ingested CSVs into {DB_PATH}")


if __name__ == "__main__":
    main()


