"""Create shop.db and fill it with sample data. Safe to re-run."""

import random
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).with_name("shop.db")
PRODUCTS = 1_000
ORDERS = 500_000
CATEGORIES = ["books", "electronics", "games", "grocery", "toys"]


def main() -> None:
    random.seed(42)  # same data on every run
    db = sqlite3.connect(DB_PATH)

    db.executescript(
        """
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS products;

        CREATE TABLE products (
            id       INTEGER PRIMARY KEY,
            name     TEXT NOT NULL,
            category TEXT NOT NULL,
            price    REAL NOT NULL
        );

        CREATE TABLE orders (
            id         INTEGER PRIMARY KEY,
            product_id INTEGER NOT NULL REFERENCES products(id),
            quantity   INTEGER NOT NULL
        );
        """
    )

    with db:  # one transaction, so the inserts are fast
        db.executemany(
            "INSERT INTO products VALUES (?, ?, ?, ?)",
            (
                (i, f"product-{i}", random.choice(CATEGORIES), round(random.uniform(1, 500), 2))
                for i in range(1, PRODUCTS + 1)
            ),
        )
        db.executemany(
            "INSERT INTO orders (product_id, quantity) VALUES (?, ?)",
            ((random.randint(1, PRODUCTS), random.randint(1, 5)) for _ in range(ORDERS)),
        )

    for table in ("products", "orders"):
        count = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {count:,} rows")
    db.close()


if __name__ == "__main__":
    main()
