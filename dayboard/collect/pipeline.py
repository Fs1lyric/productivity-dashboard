"""collect → check → store, for one day. A broken source becomes a visible check, never a silent gap."""
from datetime import date, datetime, timedelta

from ..analyze import block_statuses, goal_progress
from ..config import Config
from ..day import window
from ..goals import Goals
from ..store import Store
from . import calendio, gitlog, todos, wellbeing

MIN_SCREEN_MINUTES = 120  # a finished day with less than this probably means the logger was off


def collect_day(d: date, cfg: Config, goals: Goals, store: Store, now: datetime | None = None) -> dict:
    tz = cfg.tz
    now = (now or datetime.now(tz)).astimezone(tz)
    start, end = window(d, tz, cfg.day_start_hour)
    checks: list[dict] = []

    def check(source: str, message: str, level: str = "warn"):
        checks.append({"source": source, "level": level, "message": message})

    blocks: list[dict] = []
    try:
        blocks = calendio.blocks(cfg.calendio_db, start, end, tz)
        if not blocks:
            check("calendio", "Nothing planned in Calendio for this day.")
        if any(b["repeats"] for b in blocks):
            check("calendio", "Repeating events are shown only on their first date.")
    except Exception as e:  # noqa: BLE001 — every failure must surface as a check
        check("calendio", f"Couldn't read Calendio: {e}", "error")

    smp: list[tuple[int, str]] = []
    try:
        smp = wellbeing.samples(cfg.wellbeing_dir, start, end)
        elapsed = (min(now, end) - start).total_seconds() / 60
        if elapsed > 60 and not smp:
            check("wellbeing", "fluidity-wellbeing logged nothing for this day. Is its watch loop running?")
        elif now >= end and len(smp) < MIN_SCREEN_MINUTES:
            check("wellbeing", f"Only {len(smp)} minutes of screen time logged; the logger may have been off.")
    except Exception as e:  # noqa: BLE001
        check("wellbeing", f"Couldn't read screen time: {e}", "error")

    checklist = None
    try:
        checklist = todos.todos(cfg.todo_dir, d)
        if checklist is None and now >= start + timedelta(hours=8):
            check("todos", "No checklist in the checklist directory for this day.")
    except Exception as e:  # noqa: BLE001
        check("todos", f"Couldn't read the checklist: {e}", "error")

    commits: list[dict] = []
    try:
        commits = gitlog.commits(cfg.repos_root, start, end)
        for c in commits:
            c["goal"] = goals.tag_commit(c["repo"], c["files"]) or goals.tag(c["subject"])
            c["files"] = c["files"][:20]
    except Exception as e:  # noqa: BLE001
        check("git", f"Couldn't read git history: {e}", "error")

    logs = store.logs_for(d)
    statuses = block_statuses(blocks, smp, checklist, goals, now)
    data = {
        "date": d.isoformat(),
        "window": [start.isoformat(), end.isoformat()],
        "finished": now >= end,
        "blocks": statuses,
        "screen": wellbeing.summarize(smp, tz),
        "todos": checklist,
        "commits": commits,
        "logs": logs,
        "goals": goal_progress(statuses, smp, checklist, commits, logs, goals),
        "checks": checks,
        "collected_at": now.isoformat(),
    }
    store.save_day(d, data)
    return data
