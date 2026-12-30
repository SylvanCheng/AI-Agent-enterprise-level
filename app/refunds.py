"""Refund rules in normal code. The model can ask for a refund; it can never decide about one."""
import sqlite3
from contextlib import closing
from datetime import date

from app.config import TODAY, settings
from app.users import User

AUTO_LIMIT = 100.0
WINDOW_DAYS = 30


class RefundError(Exception):
    """Message is safe to show to the user and to the model."""


def _connect() -> sqlite3.Connection:
    con = sqlite3.connect(settings.shop_db, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def request_refund(order_id: int, reason: str, user: User) -> dict:
    with closing(_connect()) as con, con:
        # Idempotency: one key per order. A retry finds the first refund and does not pay twice.
        key = f"refund-{order_id}"
        if old := con.execute("SELECT id, amount, status FROM refunds WHERE idempotency_key = ?", (key,)).fetchone():
            return {"refund_id": old["id"], "amount": old["amount"], "status": old["status"],
                    "note": "a refund for this order already exists, nothing new was done"}
        order = con.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        if order is None:
            raise RefundError(f"order {order_id} does not exist")
        if order["status"] != "delivered":
            raise RefundError(f"order {order_id} is '{order['status']}', only delivered orders can be refunded")
        days = (TODAY - date.fromisoformat(order["delivered_at"])).days
        if days > WINDOW_DAYS:
            raise RefundError(f"delivered {days} days ago, outside the {WINDOW_DAYS} day window; offer warranty repair")
        status = "paid" if order["amount"] <= AUTO_LIMIT else "pending"
        cursor = con.execute(
            "INSERT INTO refunds (order_id, amount, reason, status, idempotency_key, requested_by) "
            "VALUES (?,?,?,?,?,?)", (order_id, order["amount"], reason, status, key, user.name))
        if status == "paid":
            con.execute("UPDATE orders SET status = 'returned' WHERE id = ?", (order_id,))
        note = "paid automatically" if status == "paid" else "above 100 euros, waiting for a manager"
        return {"refund_id": cursor.lastrowid, "amount": order["amount"], "status": status, "note": note}


def pending() -> list[dict]:
    """What an approver needs to decide: what, how much, why, who asked."""
    with closing(_connect()) as con:
        return [dict(r) for r in con.execute(
            "SELECT r.id, r.order_id, r.amount, r.reason, r.requested_by, p.name AS product, o.delivered_at "
            "FROM refunds r JOIN orders o ON o.id = r.order_id JOIN products p ON p.id = o.product_id "
            "WHERE r.status = 'pending'")]


def decide(refund_id: int, approve: bool, user: User) -> dict:
    if user.role != "manager":
        raise RefundError("only a manager can decide about refunds")
    with closing(_connect()) as con, con:
        row = con.execute("SELECT * FROM refunds WHERE id = ? AND status = 'pending'", (refund_id,)).fetchone()
        if row is None:
            raise RefundError("no pending refund with this id")
        if row["requested_by"] == user.name:
            raise RefundError("you cannot approve your own request")
        status = "paid" if approve else "rejected"
        con.execute("UPDATE refunds SET status = ?, decided_by = ? WHERE id = ?", (status, user.name, refund_id))
        if approve:
            con.execute("UPDATE orders SET status = 'returned' WHERE id = ?", (row["order_id"],))
        return {"refund_id": refund_id, "status": status}
