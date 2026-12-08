"""Builds a believable fake fortnight under ROOT for the CI screenshot, then writes ROOT/env.

  python tests/make_demo.py /tmp/demo && set -a && . /tmp/demo/env && set +a && python -m dayboard serve
"""
import json
import os
import random
import stat
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dayboard.collect.pipeline import collect_day  # noqa: E402
from dayboard.config import Config  # noqa: E402
from dayboard.nightly import load_goals, make_report  # noqa: E402
from dayboard.store import Store  # noqa: E402
from tests.helpers import make_calendio  # noqa: E402

TZ = ZoneInfo("Asia/Dhaka")
DAY = date(2026, 11, 24)
PLAN = [  # (title, start, end, app used during it or None for away-from-PC)
    ("typing drill (keybr)", "09:00", "09:15", "keybr"),
    ("vimtutor lesson 3", "09:15", "09:45", "nvim"),
    ("python: lists and dicts", "10:00", "11:00", "ghostty"),
    ("chess puzzles", "11:30", "12:15", "zen"),
    ("lunch break", "13:00", "14:00", None),
    ("C++ loops practice", "14:30", "15:30", "zen"),
    ("study group homework (physics)", "16:00", "17:30", None),
    ("math revision (finals)", "18:00", "19:30", None),
    ("chemistry chapter 4", "19:30", "21:00", "zen"),
    ("dinner", "21:00", "21:30", None),
    ("biology revision", "21:30", "22:00", None),
]

REPLY = {
    "report": (
        "### Wins\n- Math revision ran the full 90 minutes away from the PC. That's the block that matters most.\n"
        "- Vim and typing drills both happened before 10:00.\n\n"
        "### Leaks\n- Chemistry (19:30-21:00) turned into 80 minutes of Zen. That's the biggest leak today.\n"
        "- C++ practice was also mostly browser time with no commit to show for it.\n\n"
        "### Goals\n- **Finals:** 3 of 4 study blocks kept. Chemistry slipped.\n- **Typing:** 58 wpm, up 4 on last week.\n"
        "- **Python:** one commit in sample-project. **C++:** nothing written.\n- **Assessment, scholarship:** no direct work today.\n\n"
        "### One change for tomorrow\nPut the phone and the browser away for the 19:30 block. Do chemistry on paper."
    ),
    "plan": [
        {"title": "typing drill", "start": "09:00", "end": "09:15", "goal": "typing"},
        {"title": "vim motions drill", "start": "09:15", "end": "09:30", "goal": "vim"},
        {"title": "C++: write fizzbuzz + loops", "start": "10:00", "end": "11:00", "goal": "cpp"},
        {"title": "Assessment past paper (math)", "start": "11:30", "end": "12:30", "goal": "assessment"},
        {"title": "study group", "start": "16:00", "end": "17:30", "goal": "finals"},
        {"title": "math revision", "start": "18:00", "end": "19:30", "goal": "finals"},
        {"title": "chemistry on paper", "start": "19:30", "end": "21:00", "goal": "finals"},
        {"title": "dinner", "start": "21:00", "end": "21:30", "goal": ""},
        {"title": "scholarship practice set", "start": "21:30", "end": "22:00", "goal": "scholarship"},
    ],
}


def utc(d: date, hhmm: str) -> str:
    h, m = map(int, hhmm.split(":"))
    return datetime(d.year, d.month, d.day, h, m, tzinfo=TZ).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(root: Path):
    rnd = random.Random(7)
    root.mkdir(parents=True, exist_ok=True)
    (root / "wb").mkdir(exist_ok=True)
    (root / "todo").mkdir(exist_ok=True)
    events = []
    for back in range(13, -1, -1):
        d = DAY - timedelta(days=back)
        lines = []
        for title, s, e, app in PLAN:
            if rnd.random() < 0.15 and back:
                continue
            events.append((title, utc(d, s), utc(d, e)))
            h1, m1 = map(int, s.split(":"))
            h2, m2 = map(int, e.split(":"))
            t = datetime(d.year, d.month, d.day, h1, m1, tzinfo=TZ)
            end = datetime(d.year, d.month, d.day, h2, m2, tzinfo=TZ)
            while t < end:
                if app and rnd.random() < 0.9:
                    lines.append(f"{int(t.timestamp())}\t{app}")
                elif not app and rnd.random() < 0.05:
                    lines.append(f"{int(t.timestamp())}\tzen")
                t += timedelta(minutes=1)
        for extra in range(rnd.randint(30, 90)):  # evening scrolling
            t = datetime(d.year, d.month, d.day, 22, 15, tzinfo=TZ) + timedelta(minutes=extra)
            lines.append(f"{int(t.timestamp())}\t{rnd.choice(['zen', 'zen', 'vesktop', 'ghostty'])}")
        lines.sort()
        (root / "wb" / f"{d.isoformat()}.tsv").write_text("\n".join(lines) + "\n")
        (root / "todo" / f"{d.year}-{d.month}-{d.day} Checklist.md").write_text(
            f"- [x] math revision\n- [{'x' if rnd.random() < .7 else ' '}] chemistry chapter 4\n"
            f"- [x] typing drill\n- [{'x' if rnd.random() < .5 else ' '}] C++ loops practice\n"
            "- [x] journal\n- [ ] read 10 pages\n")
    events.append(("study group", utc(DAY + timedelta(days=1), "16:00"), utc(DAY + timedelta(days=1), "17:30")))
    make_calendio(root / "cal.db", events)

    repo = root / "repos" / "sample-project"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    for i, (msg, f) in enumerate([("Add the score counter", "score.py"), ("Fix lantern flicker", "lantern.py")]):
        (repo / f).write_text(msg)
        when = datetime(2026, 11, 24, 10, 20 + 20 * i, tzinfo=TZ).isoformat()
        env = dict(os.environ, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
        subprocess.run(["git", "-C", str(repo), "add", f], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=demo", "-c", "user.email=demo@example.com",
                        "commit", "-qm", msg], check=True, env=env)

    (root / "reply.json").write_text(json.dumps(REPLY))
    fake = root / "fake-claude"
    fake.write_text(f"#!/bin/sh\ncat >/dev/null\ncat '{root}/reply.json'\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)

    env = {
        "DAYBOARD_TZ": "Asia/Dhaka", "DAYBOARD_CALENDIO_DB": str(root / "cal.db"),
        "DAYBOARD_WELLBEING_DIR": str(root / "wb"), "DAYBOARD_TODO_DIR": str(root / "todo"),
        "DAYBOARD_REPOS_ROOT": str(root / "repos"), "DAYBOARD_DATA_DIR": str(root / "data"),
        "DAYBOARD_CONFIG_DIR": str(root / "conf"), "DAYBOARD_CLAUDE": str(fake),
    }
    (root / "env").write_text("".join(f"{k}='{v}'\n" for k, v in env.items()))
    os.environ.update(env)

    cfg = Config.from_env()
    store = Store(cfg.db_path)
    goals = load_goals(cfg)
    for back, wpm in zip(range(13, -1, -1), [44, 45, 45, 47, 46, 49, 50, 50, 52, 53, 54, 54, 56, 58]):
        d = DAY - timedelta(days=back)
        if back % 3 == 0:
            store.add_log(d, "typing", "wpm", wpm, "30s test")
        if back in (9, 2):
            store.add_log(d, "finals", "score", 74 if back == 9 else 81, "math mock")
        collect_day(d, cfg, goals, store, now=datetime(d.year, d.month, d.day, 23, 59, tzinfo=TZ) + timedelta(hours=5))
    make_report(DAY, cfg, store, now=datetime(2026, 11, 25, 4, 5, tzinfo=TZ))
    store.close()
    print(f"demo ready in {root}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
