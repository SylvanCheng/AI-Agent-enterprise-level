"""Common SQL reports on the shop data. No LLM. Run: uv run -m examples.sql_reports"""
import sqlite3

from app.config import settings

con = sqlite3.connect(settings.shop_db)

QUERIES = {
    "Latest order per customer (window function)": """
        WITH ranked AS (
            SELECT customer_id, id, amount, created_at,
                   ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY created_at DESC, id DESC) AS rn
            FROM orders)
        SELECT customer_id, id, amount, created_at FROM ranked WHERE rn = 1 LIMIT 5""",
    "Customers without orders (LEFT JOIN + IS NULL)": """
        SELECT c.id, c.name FROM customers c LEFT JOIN orders o ON o.customer_id = c.id
        WHERE o.id IS NULL""",
    "Revenue change month over month (LAG)": """
        WITH m AS (SELECT substr(created_at, 1, 7) AS month, SUM(amount) AS revenue
                   FROM orders WHERE status <> 'returned' GROUP BY month)
        SELECT month, revenue, revenue - LAG(revenue) OVER (ORDER BY month) AS diff FROM m LIMIT 5""",
}
for title, sql in QUERIES.items():
    print(f"\n{title}")
    for row in con.execute(sql):
        print("  ", row)

print("\nSlow query: read the plan first, then add an index")
question = "SELECT id, amount FROM orders WHERE customer_id = 7 ORDER BY created_at DESC"
print("   before:", [row[3] for row in con.execute("EXPLAIN QUERY PLAN " + question)])
con.execute("CREATE INDEX IF NOT EXISTS idx_orders_customer_date ON orders (customer_id, created_at)")
print("   after :", [row[3] for row in con.execute("EXPLAIN QUERY PLAN " + question)])
other = "SELECT id, amount FROM orders WHERE created_at = '2026-05-01'"
print("   index not used, first column is missing:", [r[3] for r in con.execute("EXPLAIN QUERY PLAN " + other)])
con.execute("DROP INDEX idx_orders_customer_date")
