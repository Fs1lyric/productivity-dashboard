"""dayboard's own SQLite store: one summary row per day, Claude's reports, tomorrow drafts, hand-logged numbers."""
import json
import sqlite3
import threading
from datetime import date, datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS days (date TEXT PRIMARY KEY, data TEXT NOT NULL, collected_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reports (date TEXT PRIMARY KEY, report TEXT, error TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS drafts (date TEXT PRIMARY KEY, plan TEXT NOT NULL, status TEXT NOT NULL,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '[]');
CREATE TABLE IF NOT EXISTS logs (id INTEGER PRIMARY KEY, date TEXT NOT NULL, ts TEXT NOT NULL, goal TEXT NOT NULL,
    kind TEXT NOT NULL, value REAL NOT NULL, note TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS logs_date ON logs(date);
"""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Store:
    def __init__(self, path: Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(path, check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._con.executescript(SCHEMA)

    def close(self):
        self._con.close()

    def _q(self, sql: str, args=()) -> list[sqlite3.Row]:
        with self._lock:
            rows = self._con.execute(sql, args).fetchall()
            self._con.commit()
            return rows

    def save_day(self, d: date, data: dict):
        self._q("INSERT INTO days VALUES (?,?,?) ON CONFLICT(date) DO UPDATE SET data=excluded.data, "
                "collected_at=excluded.collected_at", (d.isoformat(), json.dumps(data), _now()))

    def get_day(self, d: date) -> dict | None:
        rows = self._q("SELECT data FROM days WHERE date=?", (d.isoformat(),))
        return json.loads(rows[0]["data"]) if rows else None

    def days_between(self, first: date, last: date) -> list[dict]:
        rows = self._q("SELECT data FROM days WHERE date BETWEEN ? AND ? ORDER BY date",
                       (first.isoformat(), last.isoformat()))
        return [json.loads(r["data"]) for r in rows]

    def save_report(self, d: date, report: str | None, error: str | None):
        self._q("INSERT INTO reports VALUES (?,?,?,?) ON CONFLICT(date) DO UPDATE SET report=excluded.report, "
                "error=excluded.error, created_at=excluded.created_at", (d.isoformat(), report, error, _now()))

    def get_report(self, d: date) -> dict | None:
        rows = self._q("SELECT report, error, created_at FROM reports WHERE date=?", (d.isoformat(),))
        return dict(rows[0]) if rows else None

    def recent_reports(self, before: date, n: int) -> list[dict]:
        rows = self._q("SELECT date, report FROM reports WHERE date < ? AND report IS NOT NULL "
                       "ORDER BY date DESC LIMIT ?", (before.isoformat(), n))
        return [dict(r) for r in rows][::-1]

    def save_draft(self, d: date, plan: list[dict], status: str = "draft", notes: list[str] | None = None):
        now = _now()
        self._q("INSERT INTO drafts VALUES (?,?,?,?,?,?) ON CONFLICT(date) DO UPDATE SET plan=excluded.plan, "
                "status=excluded.status, updated_at=excluded.updated_at, notes=excluded.notes",
                (d.isoformat(), json.dumps(plan), status, now, now, json.dumps(notes or [])))

    def get_draft(self, d: date) -> dict | None:
        rows = self._q("SELECT plan, status, updated_at, notes FROM drafts WHERE date=?", (d.isoformat(),))
        if not rows:
            return None
        return {"date": d.isoformat(), "plan": json.loads(rows[0]["plan"]), "status": rows[0]["status"],
                "updated_at": rows[0]["updated_at"], "notes": json.loads(rows[0]["notes"])}

    def set_draft_status(self, d: date, status: str):
        self._q("UPDATE drafts SET status=?, updated_at=? WHERE date=?", (status, _now(), d.isoformat()))

    def add_log(self, d: date, goal: str, kind: str, value: float, note: str = ""):
        self._q("INSERT INTO logs (date, ts, goal, kind, value, note) VALUES (?,?,?,?,?,?)",
                (d.isoformat(), _now(), goal, kind, float(value), note))

    def logs_for(self, d: date) -> list[dict]:
        return [dict(r) for r in self._q("SELECT * FROM logs WHERE date=? ORDER BY id", (d.isoformat(),))]

    def logs_since(self, d: date) -> list[dict]:
        return [dict(r) for r in self._q("SELECT * FROM logs WHERE date>=? ORDER BY id", (d.isoformat(),))]
