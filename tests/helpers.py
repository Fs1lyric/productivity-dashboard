"""Builds throwaway copies of the user's data sources for tests and the CI screenshot."""
import sqlite3
from pathlib import Path

CALENDIO_SCHEMA = """
CREATE TABLE calendars (id INTEGER PRIMARY KEY, name TEXT NOT NULL, color TEXT NOT NULL DEFAULT '#2457b2',
    visible INTEGER NOT NULL DEFAULT 1);
CREATE TABLE events (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '',
    start TEXT NOT NULL, end TEXT NOT NULL, all_day INTEGER NOT NULL DEFAULT 0, tz TEXT NOT NULL,
    rrule TEXT, color TEXT, reminder_minutes INTEGER, booking_id INTEGER,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL, calendar_id INTEGER NOT NULL DEFAULT 1);
INSERT INTO calendars (id, name) VALUES (1, 'Personal'), (2, 'Google Calendar');
"""


def make_calendio(path: Path, events: list[tuple[str, str, str]]) -> Path:
    """events: (title, start_utc_z, end_utc_z)."""
    con = sqlite3.connect(path)
    con.executescript(CALENDIO_SCHEMA)
    for title, start, end in events:
        con.execute(
            "INSERT INTO events (title, start, end, tz, color, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
            (title, start, end, "Asia/Dhaka", "#f5dfb4", "2026-11-01T00:00:00Z", "2026-11-01T00:00:00Z"),
        )
    con.commit()
    con.close()
    return path
