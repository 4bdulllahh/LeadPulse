"""Saved checks: each spreadsheet run, its rows, and what was found for each row.

Every row is stored when the check starts, so a check that is stopped or closed
keeps its unchecked rows and can be resumed.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.core import db

STATUS = {"done": "Finished", "stopped": "Stopped, can resume", "running": "Running now",
          "failed": "Stopped by an error"}


def create(path: str, columns: list[str], rows: list[dict], email_col: str | None,
           website_col: str | None) -> int:
    stamp = db.now()
    check_id = db.execute(
        "INSERT INTO checks(created, updated, title, path, columns, email_col, website_col, "
        "total, status) VALUES(?, ?, ?, ?, ?, ?, ?, ?, 'running')",
        (stamp, stamp, Path(path).name, str(path), json.dumps(columns), email_col, website_col,
         len(rows)))
    db.execute_many("INSERT INTO results(check_id, row_index, data) VALUES(?, ?, ?)",
                    ((check_id, i, json.dumps({"row": r})) for i, r in enumerate(rows)))
    return check_id


def _check(row) -> dict:
    item = dict(row)
    item["columns"] = json.loads(item["columns"])
    return item


def get(check_id: int) -> dict | None:
    row = db.query_one("SELECT * FROM checks WHERE id = ?", (check_id,))
    return _check(row) if row else None


def all_checks() -> list[dict]:
    """Newest first, with how many rows are checked and likely active."""
    return [_check(row) for row in db.query(
        "SELECT c.*, COUNT(json_extract(r.data, '$.website_status')) AS checked, "
        "COALESCE(SUM(json_extract(r.data, '$.likely_alive')), 0) AS alive "
        "FROM checks c LEFT JOIN results r ON r.check_id = c.id GROUP BY c.id ORDER BY c.id DESC")]


def leads(check_id: int) -> list[dict]:
    """Every row in spreadsheet order: {"row": {...the file's columns}, ...what was found}."""
    return [json.loads(row["data"]) for row in db.query(
        "SELECT data FROM results WHERE check_id = ? ORDER BY row_index", (check_id,))]


def save_results(check_id: int, items: list[tuple[int, dict]]) -> None:
    """Store (row index, full document) pairs and mark the check as touched."""
    db.execute_many("UPDATE results SET data = ? WHERE check_id = ? AND row_index = ?",
                    ((json.dumps(data), check_id, index) for index, data in items))
    db.execute("UPDATE checks SET updated = ? WHERE id = ?", (db.now(), check_id))


def set_status(check_id: int, status: str) -> None:
    db.execute("UPDATE checks SET status = ?, updated = ? WHERE id = ?",
               (status, db.now(), check_id))


def set_output(check_id: int, path: str) -> None:
    db.execute("UPDATE checks SET output = ? WHERE id = ?", (path, check_id))


def delete(check_id: int) -> None:
    db.execute("DELETE FROM checks WHERE id = ?", (check_id,))


def delete_all() -> None:
    db.execute("DELETE FROM checks")


def recover_interrupted() -> None:
    """A check still marked running when the app starts was cut off: make it resumable."""
    db.execute("UPDATE checks SET status = 'stopped' WHERE status = 'running'")


def counts() -> dict:
    row = db.query_one("SELECT COUNT(json_extract(data, '$.website_status')) AS checked "
                       "FROM results")
    return {"checked": row["checked"] if row else 0}
