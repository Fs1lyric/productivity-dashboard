"""Claude's part: read the day, write a short honest report, and draft tomorrow's blocks around the rules."""
import json
import re
import subprocess
import tempfile
from datetime import date, datetime

from .goals import Goals

TIME = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
EARLIEST, LATEST = 5 * 60, 23 * 60 + 59


def _hhmm(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%H:%M")


def _mins(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _span(block: dict) -> tuple[int, int]:
    s, e = datetime.fromisoformat(block["start"]), datetime.fromisoformat(block["end"])
    a = s.hour * 60 + s.minute
    b = e.hour * 60 + e.minute + (24 * 60 if e.date() > s.date() else 0)
    return a, b


def _day_lines(day: dict, goals: Goals) -> list[str]:
    lines = [f"Day {day['date']}:"]
    lines.append("Planned blocks (status: done / away = PC idle, often paper study / drifted = on PC doing other "
                 "things / active = on PC, untagged / now / upcoming):")
    for b in day["blocks"] or []:
        apps = ", ".join(f"{a['app']} {a['minutes']}m" for a in b.get("top_apps", []))
        lines.append(f"- {_hhmm(b['start'])}-{_hhmm(b['end'])} {b['title']} [goal: {b.get('goal') or '-'}] "
                     f"{b['status']}" + (f" (apps: {apps})" if apps else ""))
    if not day["blocks"]:
        lines.append("- (nothing planned)")
    s = day["screen"]
    lines.append(f"Screen time: {s['minutes']} min. Top apps: " +
                 ", ".join(f"{a['app']} {a['minutes']}" for a in s["apps"][:8]))
    busy = [f"{h:02d}h {m}" for h, m in enumerate(s["hours"]) if m]
    lines.append("By hour (minutes): " + (", ".join(busy) or "none"))
    t = day.get("todos")
    if t:
        lines.append("Checklist: " + "; ".join(("[x] " if i["done"] else "[ ] ") + i["text"] for i in t["items"]))
    else:
        lines.append("Checklist: none for this day")
    lines.append(f"Commits: {len(day['commits'])}" + "".join(
        f"\n- {c['repo']}: {c['subject']} [goal: {c.get('goal') or '-'}]" for c in day["commits"][:15]))
    if day.get("logs"):
        lines.append("Logged by hand: " + "; ".join(f"{l['goal']} {l['kind']} {l['value']:g} {l['note']}".strip()
                                                    for l in day["logs"]))
    lines.append("Goal progress today (minutes = screen time on the goal's apps + idle-PC planned minutes + logged):")
    for g in goals.items:
        p = day["goals"].get(g.id, {})
        lines.append(f"- {g.title} ({g.id}): {p.get('minutes', 0)} min, blocks {p.get('blocks_done', 0)}/"
                     f"{p.get('blocks_planned', 0)}, todos {p.get('todos_done', 0)}/{p.get('todos_total', 0)}, "
                     f"commits {p.get('commits', 0)}" + (f", {g.metric} {p['metric']:g}" if p.get("metric") is not None else ""))
    if day.get("checks"):
        lines.append("Data problems: " + "; ".join(c["message"] for c in day["checks"]))
    return lines


def build_prompt(day: dict, history: list[dict], goals: Goals, rules: str, tomorrow: date,
                 tomorrow_blocks: list[dict], past_reports: list[dict]) -> str:
    parts = [
        "You are a blunt, kind productivity coach for a school student. Look at one day of their real data and "
        "write a short report, then draft tomorrow's plan. Use plain words. No em dashes. No hype.",
        "",
        "Their goals:",
        *[f"- {g.title} (id: {g.id})" for g in goals.items],
        "",
        *_day_lines(day, goals),
        "",
        "Last days, minutes per goal:",
    ]
    for h in history:
        mins = ", ".join(f"{gid} {v.get('minutes', 0)}" for gid, v in h.get("goals", {}).items() if v.get("minutes"))
        done = sum(1 for b in h.get("blocks", []) if b["status"] == "done")
        parts.append(f"- {h['date']}: blocks done {done}/{len(h.get('blocks', []))}; {mins or 'no goal minutes'}")
    if not history:
        parts.append("- (no history yet)")
    if past_reports:
        parts += ["", "Your last reports (don't repeat the same advice word for word):"]
        parts += [f"--- {r['date']}\n{r['report'][:800]}" for r in past_reports]
    parts += [
        "",
        f"Tomorrow is {tomorrow.isoformat()} ({tomorrow.strftime('%A')}). Already in Calendio, keep these fixed:",
        *([f"- {_hhmm(b['start'])}-{_hhmm(b['end'])} {b['title']}" for b in tomorrow_blocks] or ["- (nothing yet)"]),
        "",
        "Planning rules:",
        rules.strip(),
        "",
        "Reply with ONLY one JSON object, no other text:",
        '{"report": "<markdown, under 250 words, with the sections ### Wins, ### Leaks, ### Goals (one line per goal '
        'that moved or got ignored), ### One change for tomorrow>", '
        '"plan": [{"title": "<short block name>", "start": "HH:MM", "end": "HH:MM", "goal": "<goal id or empty>"}]}',
        "The plan covers tomorrow from wake-up to sleep, fills only the free gaps, and follows every rule.",
    ]
    return "\n".join(parts)


def run_claude(prompt: str, cmd: str, timeout: int = 600) -> str:
    args = [cmd, "-p", "--tools", "", "--no-session-persistence", "--strict-mcp-config", "--output-format", "text"]
    with tempfile.TemporaryDirectory() as cwd:  # neutral dir, so no project instructions get pulled in
        try:
            r = subprocess.run(args, input=prompt, capture_output=True, text=True, timeout=timeout, cwd=cwd)
        except (OSError, subprocess.TimeoutExpired) as e:
            raise RuntimeError(f"couldn't run {cmd}: {e}") from e
    if r.returncode != 0:
        raise RuntimeError(f"{cmd} exited {r.returncode}: {(r.stderr or r.stdout).strip()[-400:]}")
    return r.stdout


def parse_response(text: str) -> dict:
    a, b = text.find("{"), text.rfind("}")
    if a != -1 and b > a:
        try:
            obj = json.loads(text[a:b + 1])
            if isinstance(obj, dict) and isinstance(obj.get("report"), str):
                plan = obj.get("plan") if isinstance(obj.get("plan"), list) else []
                return {"report": obj["report"].strip(), "plan": plan}
        except json.JSONDecodeError:
            pass
    return {"report": text.strip(), "plan": [], "parse_error": True}


def validate_plan(plan: list, existing: list[dict], goals: Goals) -> tuple[list[dict], list[str]]:
    problems: list[str] = []
    items = []
    for raw in plan:
        if not isinstance(raw, dict):
            problems.append("dropped a block that wasn't an object")
            continue
        title = str(raw.get("title", "")).strip()[:80]
        s, e = str(raw.get("start", "")), str(raw.get("end", ""))
        if not title:
            problems.append(f"dropped an untitled block at {s}")
            continue
        if not (TIME.match(s) and TIME.match(e)) or _mins(s) >= _mins(e):
            problems.append(f"dropped '{title}': bad times {s}-{e}")
            continue
        if _mins(s) < EARLIEST or _mins(e) > LATEST:
            problems.append(f"dropped '{title}': {s}-{e} is outside 05:00-23:59")
            continue
        goal = raw.get("goal") if raw.get("goal") in goals.ids() else goals.tag(title)
        items.append({"title": title, "start": s, "end": e, "goal": goal})
    items.sort(key=lambda i: _mins(i["start"]))
    clean: list[dict] = []
    taken = [_span(b) for b in existing]
    for it in items:
        a, b = _mins(it["start"]), _mins(it["end"])
        if clean and a < _mins(clean[-1]["end"]):
            problems.append(f"dropped '{it['title']}': overlaps '{clean[-1]['title']}'")
            continue
        it["clash"] = any(a < y and x < b for x, y in taken)
        clean.append(it)
    return clean, problems
