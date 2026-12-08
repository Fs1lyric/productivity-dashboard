"""Plan vs actual: what happened in each Calendio block, and how much each goal moved."""
import re
from datetime import datetime

from .goals import Goals

STOP = {"with", "from", "into", "minutes", "hour", "hours", "about", "some", "more", "then", "that", "this", "your"}
# words that say how, not what: "math revision" must not tick off "biology revision"
GENERIC = {"revision", "revise", "practice", "practise", "study", "homework", "chapter", "session", "drill",
           "lesson", "work", "read", "reading", "learn", "learning", "basics", "test", "finals", "exam"}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9+]+", (text or "").lower()) if len(w) >= 4 and w not in STOP}


def _top_apps(smp: list[tuple[int, str]], n: int = 3) -> list[dict]:
    counts: dict[str, int] = {}
    for _, app in smp:
        counts[app] = counts.get(app, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
    return [{"app": a, "minutes": m} for a, m in ranked]


def block_statuses(blocks: list[dict], smp: list[tuple[int, str]], todos: dict | None,
                   goals: Goals, now: datetime) -> list[dict]:
    """done: the checklist says so, or most screen time was on the goal's apps.
    away: barely on the PC (often paper study, so not a miss). drifted: on the PC, doing something else.
    active: on the PC during a block no goal claims. now / upcoming: not over yet."""
    done_words = [_words(i["text"]) for i in (todos or {}).get("items", []) if i["done"]]
    out = []
    for b in blocks:
        s, e = datetime.fromisoformat(b["start"]), datetime.fromisoformat(b["end"])
        goal = goals.tag(b["title"])
        inside = [x for x in smp if s.timestamp() <= x[0] < e.timestamp()]
        on_goal = sum(1 for _, app in inside if goal and goal in goals.app_goals(app))
        ticked = any((_words(b["title"]) & w) - GENERIC for w in done_words)
        if ticked:
            status = "done"
        elif now < s:
            status = "upcoming"
        elif now < e:
            status = "now"
        elif len(inside) < 0.2 * max(b["minutes"], 1):
            status = "away"
        elif goal and on_goal >= 0.5 * len(inside):
            status = "done"
        elif goal:
            status = "drifted"
        else:
            status = "active"
        out.append({**b, "goal": goal, "status": status, "screen_minutes": len(inside), "top_apps": _top_apps(inside)})
    return out


def goal_progress(blocks: list[dict], smp: list[tuple[int, str]], todos: dict | None,
                  commits: list[dict], logs: list[dict], goals: Goals) -> dict:
    p = {g.id: {"minutes": 0, "screen_minutes": 0, "offscreen_minutes": 0, "logged_minutes": 0,
                "blocks_done": 0, "blocks_planned": 0, "todos_done": 0, "todos_total": 0,
                "commits": 0, "metric": None} for g in goals.items}
    spans = [(datetime.fromisoformat(b["start"]).timestamp(), datetime.fromisoformat(b["end"]).timestamp(), b["goal"])
             for b in blocks if b.get("goal")]
    for t, app in smp:
        in_goal = next((g for s, e, g in spans if s <= t < e), None)
        if in_goal and in_goal in goals.app_goals(app):
            gid = in_goal
        else:
            gid = goals.tag_app(app)
        if gid:
            p[gid]["screen_minutes"] += 1
    for b in blocks:
        gid = b.get("goal")
        if not gid:
            continue
        p[gid]["blocks_planned"] += 1
        if b["status"] == "done":
            p[gid]["blocks_done"] += 1
        if b["status"] == "away":
            p[gid]["offscreen_minutes"] += b["minutes"]
    for item in (todos or {}).get("items", []):
        gid = goals.tag(item["text"])
        if gid:
            p[gid]["todos_total"] += 1
            p[gid]["todos_done"] += int(item["done"])
    for c in commits:
        gid = goals.tag_commit(c["repo"], c["files"]) or goals.tag(c["subject"])
        if gid:
            p[gid]["commits"] += 1
    for log in logs:
        gid = log.get("goal")
        if gid not in p:
            continue
        if log["kind"] == "minutes":
            p[gid]["logged_minutes"] += int(log["value"])
        elif log["kind"] == "wpm":
            cur = p[gid]["metric"]
            p[gid]["metric"] = log["value"] if cur is None else max(cur, log["value"])
        else:
            p[gid]["metric"] = log["value"]
    for v in p.values():
        v["minutes"] = v["screen_minutes"] + v["offscreen_minutes"] + v["logged_minutes"]
    return p
