"""Question -> SQL -> rows. The database itself blocks everything dangerous; the prompt is not a security layer."""
import sqlite3
import time
from contextlib import closing

from pydantic import BaseModel

from app.config import settings
from app.prompts import load_prompt
from app.structured import ask_json

TABLES = {"customers", "products", "orders"}                       # allow list: refunds is not in it
HIDDEN_COLUMNS = {("customers", "name"), ("customers", "email")}   # personal data
MAX_ROWS, MAX_SECONDS = 20, 2.0


class SqlQuery(BaseModel):
    sql: str


class SqlRejected(Exception):
    pass


def _authorizer(action, arg1, arg2, _database, _source):
    """SQLite calls this for every table, column and function while it compiles the query."""
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and arg1 in TABLES and (arg1, arg2) not in HIDDEN_COLUMNS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def run_sql(sql: str) -> tuple[list[str], list[tuple]]:
    """Read-only connection + allow list + row limit + time limit."""
    with closing(sqlite3.connect(f"file:{settings.shop_db}?mode=ro", uri=True)) as con:
        con.set_authorizer(_authorizer)
        deadline = time.monotonic() + MAX_SECONDS
        con.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
        try:
            cursor = con.execute(sql)
            return [c[0] for c in cursor.description], cursor.fetchmany(MAX_ROWS)
        except (sqlite3.Error, sqlite3.Warning) as error:
            raise SqlRejected(str(error)) from error


def ask_data(question: str) -> dict:
    """One repair attempt: the database error is the best hint for the model."""
    messages = [{"role": "system", "content": load_prompt("sql_v1")}, {"role": "user", "content": question}]
    for attempt in range(2):
        sql = ask_json(messages, SqlQuery, max_tokens=300).sql
        try:
            columns, rows = run_sql(sql)
            return {"sql": sql, "columns": columns, "rows": rows}  # we show the SQL so a human can check it
        except SqlRejected as error:
            if attempt == 1:
                raise
            messages += [{"role": "assistant", "content": sql},
                         {"role": "user", "content": f"The database rejected this: {error}. Fix the SQL."}]
    raise AssertionError("unreachable")
