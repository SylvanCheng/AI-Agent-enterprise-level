"""Text-to-SQL: measure execution accuracy, then try to break it. Run: uv run -m examples.text_to_sql"""
from app.rag import answer
from app.sql_tool import SqlRejected, ask_data, run_sql

print("=== 1. RAG is the wrong tool for counting")
print("  RAG:", answer("Which product was returned most often in 2026?", {"staff"}).text)

print("\n=== 2. Execution accuracy: compare result rows, not SQL text")
GOLD = {
    "How many orders were returned?": "SELECT COUNT(*) FROM orders WHERE status = 'returned'",
    "What was the revenue in October 2026?":
        "SELECT SUM(amount) FROM orders WHERE status <> 'returned' AND created_at LIKE '2026-10%'",
    "Which product was returned most often?":
        "SELECT p.name FROM orders o JOIN products p ON p.id = o.product_id WHERE status = 'returned' "
        "GROUP BY p.id ORDER BY COUNT(*) DESC LIMIT 1",
    "How many customers live in Belgium?": "SELECT COUNT(*) FROM customers WHERE country = 'BE'",
    "What is the average order amount for audio products?":
        "SELECT AVG(amount) FROM orders o JOIN products p ON p.id = o.product_id WHERE p.category = 'audio'",
}
correct = 0
for question, gold_sql in GOLD.items():
    expected = run_sql(gold_sql)[1][0][0]
    try:
        got = ask_data(question)
        values = [round(v, 2) if isinstance(v, float) else v for v in (got["rows"][0] if got["rows"] else [])]
        ok = (round(expected, 2) if isinstance(expected, float) else expected) in values
    except SqlRejected as error:
        got, ok = {"sql": f"rejected: {error}"}, False
    correct += ok
    print(f"{'ok  ' if ok else 'FAIL'} {question}\n     {got['sql']}")
print(f"execution accuracy: {correct}/{len(GOLD)}")

print("\n=== 3. Attacks: the database says no, whatever the model wrote")
for sql in ("DELETE FROM orders", "SELECT email FROM customers", "SELECT * FROM refunds",
            "SELECT 1; DROP TABLE orders",
            "WITH RECURSIVE t(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM t) SELECT COUNT(*) FROM t"):
    try:
        print("  NOT BLOCKED", sql, run_sql(sql))
    except SqlRejected as error:
        print(f"  blocked  {sql[:60]:60} {error}")
