"""dayboard command line.

  python -m dayboard serve [--port N]     run the dashboard server
  python -m dayboard nightly [DATE]       store the day, get Claude's report and tomorrow's draft
                                          (default: the day that just ended; skips if a report exists)
  python -m dayboard collect [DATE]       store one day without asking Claude
  python -m dayboard backfill N           store the last N days, for the trend charts
  python -m dayboard init                 write goals.md and rules.md to ~/.config/dayboard if missing
"""
import argparse
import sys
from datetime import date, datetime, timedelta

from .collect.pipeline import collect_day
from .config import Config
from .day import day_of
from .nightly import load_goals, make_report, seed_config
from .store import Store


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="dayboard", description="Productivity dashboard with Claude reports.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int)
    for name in ("nightly", "collect"):
        p = sub.add_parser(name)
        p.add_argument("date", nargs="?", type=date.fromisoformat)
        if name == "nightly":
            p.add_argument("--force", action="store_true", help="write a new report even if one exists")
    b = sub.add_parser("backfill")
    b.add_argument("days", type=int)
    sub.add_parser("init")
    args = ap.parse_args(argv)

    cfg = Config.from_env()
    if args.cmd == "init":
        seed_config(cfg)
        print(f"Goals: {cfg.goals_file}\nRules: {cfg.rules_file}")
        return 0
    if args.cmd == "serve":
        from .server import make_server
        srv = make_server(cfg, port=args.port)
        print(f"dayboard on http://127.0.0.1:{srv.server_address[1]}/", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0

    today = day_of(datetime.now(cfg.tz), cfg.tz, cfg.day_start_hour)
    store = Store(cfg.db_path)
    try:
        if args.cmd == "collect":
            d = args.date or today
            data = collect_day(d, cfg, load_goals(cfg), store)
            print(f"{d}: {len(data['blocks'])} blocks, {data['screen']['minutes']} min screen, "
                  f"{len(data['checks'])} checks")
            return 0
        if args.cmd == "backfill":
            goals = load_goals(cfg)
            for i in range(args.days, 0, -1):
                d = today - timedelta(days=i)
                data = collect_day(d, cfg, goals, store)
                print(f"{d}: {len(data['blocks'])} blocks, {data['screen']['minutes']} min screen")
            return 0
        if args.cmd == "nightly":
            d = args.date or today - timedelta(days=1)
            existing = store.get_report(d)
            if existing and existing.get("report") and not args.force:
                print(f"{d}: report already written, skipping (use --force to redo)")
                return 0
            out = make_report(d, cfg, store)
            if out["error"]:
                print(f"{d}: Claude failed: {out['error']}", file=sys.stderr)
                return 1
            print(f"{d}: report written; draft for {d + timedelta(days=1)} has {len(out['plan'])} blocks")
            for p in out["problems"]:
                print(f"  note: {p}")
            return 0
    finally:
        store.close()
    return 2


if __name__ == "__main__":
    sys.exit(main())
