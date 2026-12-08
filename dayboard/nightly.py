"""The nightly job: store yesterday, ask Claude for a report, and save tomorrow's draft plan."""
import shutil
from datetime import date, datetime, timedelta
from importlib import resources

from .collect import calendio
from .collect.pipeline import collect_day
from .config import Config
from .day import window
from .goals import Goals, parse_goals
from .report import build_prompt, parse_response, run_claude, validate_plan
from .store import Store


def seed_config(cfg: Config):
    cfg.config_dir.mkdir(parents=True, exist_ok=True)
    for name, dest in (("goals.md", cfg.goals_file), ("rules.md", cfg.rules_file)):
        if not dest.exists():
            with resources.as_file(resources.files("dayboard").joinpath("defaults", name)) as src:
                shutil.copyfile(src, dest)


def load_goals(cfg: Config) -> Goals:
    seed_config(cfg)
    return parse_goals(cfg.goals_file.read_text())


def load_rules(cfg: Config) -> str:
    seed_config(cfg)
    return cfg.rules_file.read_text()


def make_report(d: date, cfg: Config, store: Store, now: datetime | None = None) -> dict:
    goals = load_goals(cfg)
    day = collect_day(d, cfg, goals, store, now=now)
    history = store.days_between(d - timedelta(days=7), d - timedelta(days=1))
    tomorrow = d + timedelta(days=1)
    try:
        t_start, t_end = window(tomorrow, cfg.tz, cfg.day_start_hour)
        tomorrow_blocks = calendio.blocks(cfg.calendio_db, t_start, t_end, cfg.tz)
    except Exception:  # noqa: BLE001 — the report still works without tomorrow's events
        tomorrow_blocks = []
    prompt = build_prompt(day, history, goals, load_rules(cfg), tomorrow, tomorrow_blocks,
                          store.recent_reports(d, 2))
    try:
        reply = run_claude(prompt, cfg.claude_cmd)
    except RuntimeError as e:
        store.save_report(d, None, str(e))
        return {"date": d.isoformat(), "error": str(e)}
    parsed = parse_response(reply)
    plan, problems = validate_plan(parsed["plan"], tomorrow_blocks, goals)
    if parsed.get("parse_error"):
        problems.insert(0, "Claude didn't reply with JSON, so there is no draft plan.")
    store.save_report(d, parsed["report"], None)
    existing = store.get_draft(tomorrow)
    if not existing or existing["status"] != "accepted":
        store.save_draft(tomorrow, plan, notes=problems)
    return {"date": d.isoformat(), "error": None, "problems": problems, "plan": plan}
