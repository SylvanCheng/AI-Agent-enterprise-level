"""Create data/shop.db, the business database. Run: uv run data/seed.py  (safe to run again, it resets)."""
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB = Path(__file__).parent / "shop.db"
TODAY = date(2027, 1, 4)  # the demo always "lives" on this day, so results are the same every time

SCHEMA = """
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, email TEXT, country TEXT);
CREATE TABLE products  (id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id),
    product_id INTEGER REFERENCES products(id), quantity INTEGER, amount REAL,
    status TEXT CHECK (status IN ('shipped', 'delivered', 'returned')),
    created_at TEXT, delivered_at TEXT);
CREATE TABLE refunds (
    id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, amount REAL, reason TEXT,
    status TEXT CHECK (status IN ('paid', 'pending', 'rejected')),
    idempotency_key TEXT UNIQUE, requested_by TEXT, decided_by TEXT);
"""
PRODUCTS = [
    (1, "SoundBuds Mini", "audio", 79.0), (2, "RoboVac X2", "home", 349.0),
    (3, "Laptop Air 14", "computers", 1099.0), (4, "USB-C Charger", "accessories", 29.0),
    (5, "Studio Headphones", "audio", 199.0), (6, "Smart Lamp", "home", 45.0),
    (7, "Monitor 27", "computers", 289.0), (8, "Phone Case", "accessories", 19.0),
]
FIRST = ["Emma", "Lucas", "Sophie", "Daan", "Julia", "Finn", "Mila", "Sem", "Tess", "Noah"]
LAST = ["de Vries", "Jansen", "Bakker", "Visser", "Peeters", "Schmidt"]


def main() -> None:
    random.seed(7)
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO products VALUES (?,?,?,?)", PRODUCTS)
    for i in range(1, 61):
        name = f"{FIRST[(i - 1) % 10]} {LAST[(i - 1) // 10]}"
        email = name.lower().replace(" ", ".") + "@example.com"
        country = random.choices(["NL", "BE", "DE"], [70, 20, 10])[0]
        con.execute("INSERT INTO customers VALUES (?,?,?,?)", (i, name, email, country))
    # Five fixed orders. The evals and the tests use them.
    fixed = [
        (1001, 1, 1, 1, 79.0, "delivered", "2026-12-18", "2026-12-20"),    # small and recent: auto refund
        (1002, 2, 2, 1, 349.0, "delivered", "2026-12-14", "2026-12-15"),   # large: needs approval
        (1003, 3, 5, 1, 199.0, "delivered", "2026-09-30", "2026-10-01"),   # outside the 30 day window
        (1004, 4, 7, 1, 289.0, "shipped", "2027-01-03", None),             # not delivered yet
        (1005, 5, 6, 2, 90.0, "returned", "2026-12-01", "2026-12-02"),     # already refunded
    ]
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?)", fixed)
    con.execute("INSERT INTO refunds (order_id, amount, reason, status, idempotency_key, requested_by) "
                "VALUES (1005, 90.0, 'returned', 'paid', 'refund-1005', 'system')")
    for oid in range(2001, 2601):
        product = random.choices(PRODUCTS, [20, 9, 5, 25, 8, 14, 6, 20])[0]
        qty = random.choices([1, 2, 3], [80, 15, 5])[0]
        day = date(2026, 1, 1) + timedelta(days=random.randint(0, 355))
        status = "returned" if random.random() < 0.12 else "delivered"
        # customers 56 to 60 never order: useful for the "customers without orders" query
        con.execute("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?)",
                    (oid, random.randint(1, 55), product[0], qty, product[3] * qty, status,
                     day.isoformat(), (day + timedelta(days=1)).isoformat()))
    con.commit()
    count = con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    print(f"created {DB.name}: {count} orders, 60 customers, 8 products")


if __name__ == "__main__":
    main()
