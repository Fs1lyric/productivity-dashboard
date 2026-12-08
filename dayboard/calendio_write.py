"""The only place dayboard writes to Calendio: accepted draft blocks, after a backup, into free gaps only."""
import sqlite3
from datetime import date, datetime, time, timezone

from .collect.calendio import blocks as read_blocks
from .config import Config
from .day import window
from .goals import Goals


def _utc(d: date, hhmm: str, cfg: Config) -> datetime:
    h, m = map(int, hhmm.split(":"))
    return datetime.combine(d, time(h, m), tzinfo=cfg.tz).astimezone(timezone.utc)


def _z(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def backup(cfg: Config, now: datetime) -> str:
    dest_dir = cfg.calendio_db.parent / "backups"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"cal-before-dayboard-{now.strftime('%Y%m%d-%H%M%S')}.db"
    src = sqlite3.connect(cfg.calendio_db)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return str(dest)


def accept(plan_date: date, plan: list[dict], cfg: Config, goals: Goals, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    start, end = window(plan_date, cfg.tz, cfg.day_start_hour)
    taken = [(datetime.fromisoformat(b["start"]), datetime.fromisoformat(b["end"]))
             for b in read_blocks(cfg.calendio_db, start, end, cfg.tz)]
    saved = backup(cfg, now)
    stamp = _z(now.astimezone(timezone.utc))
    added, skipped = 0, []
    con = sqlite3.connect(cfg.calendio_db)
    try:
        cal = con.execute("SELECT id FROM calendars ORDER BY (name='Personal') DESC, id LIMIT 1").fetchone()
        cal_id = cal[0] if cal else 1
        for item in plan:
            s, e = _utc(plan_date, item["start"], cfg), _utc(plan_date, item["end"], cfg)
            if any(s < te and ts < e for ts, te in taken):
                skipped.append(item["title"])
                continue
            g = goals.get(item.get("goal") or "")
            con.execute(
                "INSERT INTO events (title, notes, start, end, all_day, tz, rrule, color, reminder_minutes, "
                "created_at, updated_at, calendar_id) VALUES (?,?,?,?,0,?,NULL,?,10,?,?,?)",
                (item["title"], f"Planned with dayboard" + (f" (goal: {g.title})" if g else ""),
                 _z(s), _z(e), cfg.tz_name, g.color if g else "#8e8e93", stamp, stamp, cal_id),
            )
            taken.append((s, e))
            added += 1
        con.commit()
    finally:
        con.close()
    return {"added": added, "skipped": skipped, "backup": saved}
