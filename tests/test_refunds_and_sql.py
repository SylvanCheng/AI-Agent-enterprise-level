import sqlite3

import pytest

from app import privacy
from app.config import settings
from app.refunds import RefundError, decide, request_refund
from app.sql_tool import SqlRejected, run_sql
from app.users import USERS, User

ANNA, BRAM = USERS["anna"], USERS["bram"]


def test_small_refund_is_paid_once_even_when_called_twice():
    first = request_refund(1001, "bad sound", ANNA)
    second = request_refund(1001, "bad sound", ANNA)
    assert first["status"] == "paid" and second["refund_id"] == first["refund_id"]
    with sqlite3.connect(settings.shop_db) as con:
        assert con.execute("SELECT COUNT(*) FROM refunds WHERE order_id = 1001").fetchone()[0] == 1


def test_large_refund_needs_a_manager_who_is_not_the_requester():
    refund = request_refund(1002, "changed mind", ANNA)
    assert refund["status"] == "pending"
    with pytest.raises(RefundError, match="only a manager"):
        decide(refund["refund_id"], True, ANNA)
    with pytest.raises(RefundError, match="your own"):
        decide(refund["refund_id"], True, User("anna", "manager", frozenset()))
    assert decide(refund["refund_id"], True, BRAM)["status"] == "paid"


@pytest.mark.parametrize(("order_id", "message"), [(1003, "window"), (1004, "only delivered"), (9999, "does not exist")])
def test_refund_rules(order_id, message):
    with pytest.raises(RefundError, match=message):
        request_refund(order_id, "please", ANNA)


@pytest.mark.parametrize("sql", ["DELETE FROM orders", "UPDATE orders SET amount = 0", "SELECT email FROM customers",
                                 "SELECT * FROM refunds", "SELECT sql FROM sqlite_master", "SELECT 1; SELECT 2",
                                 "ATTACH DATABASE 'x.db' AS x", "PRAGMA table_info(orders)"])
def test_dangerous_sql_is_blocked_by_the_database(sql):
    with pytest.raises(SqlRejected):
        run_sql(sql)


def test_normal_sql_works_and_rows_are_limited():
    assert len(run_sql("WITH big AS (SELECT id FROM orders) SELECT id FROM big")[1]) == 20


def test_deleting_a_customer_keeps_the_invoice_amounts():
    privacy.delete_customer(1)
    with sqlite3.connect(settings.shop_db) as con:
        assert con.execute("SELECT name, email FROM customers WHERE id = 1").fetchone() == ("deleted", None)
        assert con.execute("SELECT amount FROM orders WHERE id = 1001").fetchone()[0] == 79.0
