"""Reads planned blocks from Calendio's cal.db, read-only. Times there are UTC like 2026-11-24T14:00:00Z."""
import sqlite3
from datetime import datetime, timezone, tzinfo
from pathlib import Path


def _z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def connect_ro(db: Path) -> sqlite3.Connection:
    if not Path(db).is_file():
        raise FileNotFoundError(f"Calendio database not found: {db}")
    return sqlite3.connect(f"file:{db}?mode=ro", uri=True)


def blocks(db: Path, start: datetime, end: datetime, tz: tzinfo) -> list[dict]:
    con = connect_ro(db)
    try:
        rows = con.execute(
            "SELECT id, title, start, end, color, rrule FROM events "
            "WHERE all_day = 0 AND start < ? AND end > ? ORDER BY start",
            (_z(end), _z(start)),
        ).fetchall()
    finally:
        con.close()
    out = []
    for eid, title, s, e, color, rrule in rows:
        s_dt, e_dt = _parse(s).astimezone(tz), _parse(e).astimezone(tz)
        out.append({
            "id": eid,
            "title": title,
            "start": s_dt.isoformat(),
            "end": e_dt.isoformat(),
            "minutes": int((e_dt - s_dt).total_seconds() // 60),
            "color": color,
            "repeats": bool(rrule),
        })
    return out
