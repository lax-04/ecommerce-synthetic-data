"""
Synthetic e-commerce dataset generator.

Outputs:
    users.csv
    categories.csv
    items.csv
    transactions.csv
    txn_items.csv

Usage:
    python gen_ecommerce.py

Dependencies: faker, numpy, pandas
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Sequence, Tuple

import numpy as np
import pandas as pd
from faker import Faker


fake = Faker()


@dataclass(frozen=True)
class Config:
    num_users: int = 400
    num_categories: int = 10
    num_items: int = 300
    num_transactions: int = 1_800
    avg_items_per_txn: float = 2.0
    random_seed: int = 1
    start_days: int = 365 * 3
    currency: str = "USD"


CONFIG = Config()
OUTPUT_DIR = Path(".")


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    Faker.seed(seed)
    fake.unique.clear()


def generate_users(num_users: int) -> pd.DataFrame:
    users: List[dict] = []
    for uid in range(1, num_users + 1):
        users.append(
            {
                "user_id": uid,
                "full_name": fake.name(),
                "email": fake.unique.email(),
                "signup_date": fake.date_between(start_date="-4y", end_date="today").isoformat(),
                "country": fake.country(),
            }
        )
    return pd.DataFrame(users)


def generate_categories(num_categories: int) -> pd.DataFrame:
    dept_choices = [
        "Electronics",
        "Home",
        "Books",
        "Clothing",
        "Toys",
        "Sports",
        "Beauty",
        "Garden",
        "Automotive",
        "Grocery",
    ]

    categories: List[dict] = []
    for cid in range(1, num_categories + 1):
        categories.append(
            {
                "category_id": cid,
                "name": f"{fake.word().capitalize()} {cid}",
                "dept": random.choice(dept_choices),
            }
        )
    return pd.DataFrame(categories)


def generate_items(num_items: int, num_categories: int) -> pd.DataFrame:
    items: List[dict] = []
    for iid in range(1, num_items + 1):
        category_id = random.randint(1, num_categories)
        price = round(random.uniform(3, 999), 2)
        items.append(
            {
                "item_id": iid,
                "name": f"{fake.word().capitalize()} {fake.word().capitalize()}",
                "category_id": category_id,
                "price": price,
                "inventory": random.randint(0, 500),
            }
        )
    return pd.DataFrame(items)


def _random_transaction_date(start_date: datetime, span_days: int) -> datetime:
    return start_date + timedelta(days=random.randint(0, span_days), seconds=random.randint(0, 86_399))


def _sample_line_items(
    transaction_id: int,
    avg_items_per_txn: float,
    item_ids: Sequence[int],
    price_lookup: pd.Series,
) -> Tuple[List[dict], float, int]:
    # Poisson can return zero, so clamp to 1
    num_items = max(1, np.random.poisson(avg_items_per_txn))
    txn_items: List[dict] = []
    subtotal = 0.0

    for _ in range(num_items):
        item_id = random.choice(item_ids)
        quantity = random.randint(1, 3)
        unit_price = float(price_lookup[item_id])
        line_total = round(unit_price * quantity, 2)
        subtotal = round(subtotal + line_total, 2)

        txn_items.append(
            {
                "transaction_id": transaction_id,
                "item_id": item_id,
                "quantity": quantity,
                "unit_price": unit_price,
                "line_total": line_total,
            }
        )

    return txn_items, subtotal, num_items


def generate_transactions(
    num_transactions: int,
    num_users: int,
    items_df: pd.DataFrame,
    avg_items_per_txn: float,
    start_days: int,
    currency: str,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    payment_methods = ["card", "paypal", "wallet", "bank_transfer"]
    payment_weights = [0.6, 0.2, 0.15, 0.05]
    status_choices = ["initiated", "paid", "shipped", "delivered", "refunded", "cancelled"]
    status_weights = [0.05, 0.1, 0.25, 0.45, 0.05, 0.1]

    start_date = datetime.now() - timedelta(days=start_days)
    price_lookup = items_df.set_index("item_id")["price"]
    item_ids = items_df["item_id"].tolist()

    transactions: List[dict] = []
    txn_items: List[dict] = []

    for tid in range(1, num_transactions + 1):
        user_id = random.randint(1, num_users)
        txn_date = _random_transaction_date(start_date, start_days)

        line_items, subtotal, num_items = _sample_line_items(
            tid, avg_items_per_txn, item_ids, price_lookup
        )
        txn_items.extend(line_items)

        shipping_fee = 0 if subtotal >= 75 else round(random.uniform(3, 15), 2)
        tax = round(subtotal * random.uniform(0.05, 0.09), 2)
        total_amount = round(subtotal + shipping_fee + tax, 2)

        transactions.append(
            {
                "transaction_id": tid,
                "user_id": user_id,
                "transaction_date": txn_date.isoformat(),
                "payment_method": random.choices(payment_methods, payment_weights)[0],
                "status": random.choices(status_choices, status_weights)[0],
                "num_items": num_items,
                "subtotal": subtotal,
                "shipping_fee": shipping_fee,
                "tax": tax,
                "total_amount": total_amount,
                "currency": currency,
            }
        )

    return pd.DataFrame(transactions), pd.DataFrame(txn_items)


def write_csv(df: pd.DataFrame, filename: str) -> None:
    path = OUTPUT_DIR / filename
    df.to_csv(path, index=False)
    print(f"Wrote {len(df):>5} rows -> {path}")


def main() -> None:
    seed_everything(CONFIG.random_seed)

    users_df = generate_users(CONFIG.num_users)
    categories_df = generate_categories(CONFIG.num_categories)
    items_df = generate_items(CONFIG.num_items, CONFIG.num_categories)
    transactions_df, txn_items_df = generate_transactions(
        CONFIG.num_transactions,
        CONFIG.num_users,
        items_df,
        CONFIG.avg_items_per_txn,
        CONFIG.start_days,
        CONFIG.currency,
    )

    write_csv(users_df, "users.csv")
    write_csv(categories_df, "categories.csv")
    write_csv(items_df, "items.csv")
    write_csv(transactions_df, "transactions.csv")
    write_csv(txn_items_df, "txn_items.csv")


if __name__ == "__main__":
    main()


