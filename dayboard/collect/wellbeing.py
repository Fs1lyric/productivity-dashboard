"""Reads fluidity-wellbeing's log: one `epoch<TAB>window-class` line per minute, one file per date."""
import re
from datetime import datetime, timedelta, tzinfo
from pathlib import Path


def tidy(cls: str) -> str:
    """Same app-name cleanup fluidity-wellbeing does, so names match its own reports."""
    name = cls.strip().lower()
    name = re.sub(r"^.*\.", "", name)
    return re.sub(r"-(bin|browser|desktop)$", "", name)


def samples(directory: Path, start: datetime, end: datetime) -> list[tuple[int, str]]:
    lo, hi = start.timestamp(), end.timestamp()
    out = []
    d = (start - timedelta(days=1)).date()
    while d <= end.date():
        f = Path(directory) / f"{d.isoformat()}.tsv"
        d += timedelta(days=1)
        if not f.is_file():
            continue
        for line in f.read_text(errors="replace").splitlines():
            parts = line.split("\t")
            if len(parts) < 2 or not parts[0].isdigit():
                continue
            t = int(parts[0])
            if lo <= t < hi:
                out.append((t, tidy(parts[1])))
    out.sort()
    return out


def summarize(smp: list[tuple[int, str]], tz: tzinfo) -> dict:
    per_app: dict[str, int] = {}
    hours = [0] * 24
    for t, app in smp:
        per_app[app] = per_app.get(app, 0) + 1
        hours[datetime.fromtimestamp(t, tz).hour] += 1
    apps = [{"app": a, "minutes": m} for a, m in sorted(per_app.items(), key=lambda kv: (-kv[1], kv[0]))]
    return {"minutes": len(smp), "apps": apps, "hours": hours}
