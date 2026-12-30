"""GDPR deletion request: find every copy of the personal data. Run: uv run -m app.privacy 60"""
import sqlite3
import sys
from contextlib import closing

from app import cache, chats, trace
from app.config import settings


def delete_customer(customer_id: int) -> dict[str, int]:
    """Orders and refunds stay (the law says 7 years) but no longer point to a readable name or email."""
    with closing(sqlite3.connect(settings.shop_db)) as con, con:
        row = con.execute("SELECT name, email FROM customers WHERE id = ?", (customer_id,)).fetchone()
        if row is None:
            raise ValueError("customer not found")
        name, email = row
        report = {"customers": con.execute("UPDATE customers SET name = 'deleted', email = NULL WHERE id = ?",
                                           (customer_id,)).rowcount}
    for module in (chats, trace, cache):       # make sure that all our tables exist
        module.connect().close()
    with closing(sqlite3.connect(settings.copilot_db)) as con, con:
        for table, columns in {"messages": ["content"], "traces": ["question", "answer", "spans"],
                               "cache": ["text"]}.items():
            where = " OR ".join(f"{c} LIKE ? OR {c} LIKE ?" for c in columns)
            values = [f"%{name}%", f"%{email}%"] * len(columns)
            report[table] = con.execute(f"DELETE FROM {table} WHERE {where}", values).rowcount
    return report


if __name__ == "__main__":
    print("changed rows per place:", delete_customer(int(sys.argv[1])))
