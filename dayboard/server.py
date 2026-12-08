"""Local web server for the dashboard. Binds to 127.0.0.1 only; POSTs need an X-Dayboard header so other
websites in the browser can't trigger them."""
import json
import threading
from datetime import date, datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from urllib.parse import parse_qs, urlparse

from .calendio_write import accept
from .collect.pipeline import collect_day
from .config import Config
from .day import day_of
from .nightly import load_goals, make_report
from .report import validate_plan
from .store import Store

ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css"), "/words.js": ("words.js", "text/javascript")}
KINDS = {"minutes", "wpm", "score"}


class BadRequest(Exception):
    pass


class DayboardServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, cfg: Config, port: int, clock):
        self.cfg, self.clock = cfg, clock
        self.store = Store(cfg.db_path)
        self.report_lock = threading.Lock()
        super().__init__(("127.0.0.1", port), Handler)

    def today(self) -> date:
        return day_of(self.clock(), self.cfg.tz, self.cfg.day_start_hour)

    def state(self, d: date) -> dict:
        goals = load_goals(self.cfg)
        stored = self.store.get_day(d)
        if d >= self.today() - timedelta(days=1) or not stored or not stored.get("finished"):
            data = collect_day(d, self.cfg, goals, self.store, now=self.clock())
        else:
            data = stored
        trend = []
        by_date = {x["date"]: x for x in self.store.days_between(d - timedelta(days=13), d)}
        for i in range(13, -1, -1):
            day = (d - timedelta(days=i)).isoformat()
            x = by_date.get(day)
            trend.append({
                "date": day,
                "goals": {gid: v.get("minutes", 0) for gid, v in (x or {}).get("goals", {}).items()},
                "screen": (x or {}).get("screen", {}).get("minutes", 0),
                "done": sum(1 for b in (x or {}).get("blocks", []) if b["status"] == "done"),
                "planned": len((x or {}).get("blocks", [])),
            } if x else {"date": day, "goals": {}, "screen": 0, "done": 0, "planned": 0})
        metrics: dict[str, list] = {}
        for log in self.store.logs_since(d - timedelta(days=90)):
            if log["kind"] in ("wpm", "score") and log["date"] <= d.isoformat():
                metrics.setdefault(log["goal"], []).append({"date": log["date"], "value": log["value"],
                                                            "kind": log["kind"], "note": log["note"]})
        return {
            "date": d.isoformat(),
            "today": self.today().isoformat(),
            "data": data,
            "report": self.store.get_report(d),
            "draft": self.store.get_draft(d + timedelta(days=1)),
            "goals": [g.to_dict() for g in goals.items],
            "trend": trend,
            "metrics": metrics,
            "report_running": self.report_lock.locked(),
        }


def _date(value, fallback: date) -> date:
    if not value:
        return fallback
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as e:
        raise BadRequest(f"bad date: {value}") from e


class Handler(BaseHTTPRequestHandler):
    server: DayboardServer

    def log_message(self, fmt, *args):  # keep the journal quiet
        pass

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200):
        self._send(code, json.dumps(obj).encode(), "application/json")

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ASSETS:
            name, ctype = ASSETS[url.path]
            body = resources.files("dayboard").joinpath("web", name).read_bytes()
            return self._send(200, body, ctype + "; charset=utf-8")
        if url.path == "/api/state":
            q = parse_qs(url.query)
            try:
                d = _date(q.get("date", [None])[0], self.server.today())
            except BadRequest as e:
                return self._json({"error": str(e)}, 400)
            return self._json(self.server.state(d))
        self._json({"error": "not found"}, 404)

    def do_POST(self):
        if self.headers.get("X-Dayboard") != "1":
            return self._json({"error": "missing X-Dayboard header"}, HTTPStatus.FORBIDDEN)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise BadRequest("body must be a JSON object")
            return self._json(self._post(urlparse(self.path).path, body))
        except BadRequest as e:
            return self._json({"error": str(e)}, 400)
        except (ValueError, json.JSONDecodeError) as e:
            return self._json({"error": f"bad request: {e}"}, 400)
        except LookupError as e:
            return self._json({"error": str(e)}, 404)

    def _post(self, path: str, body: dict) -> dict:
        srv, cfg = self.server, self.server.cfg
        d = _date(body.get("date"), srv.today())
        if path == "/api/log":
            goals = load_goals(cfg)
            if body.get("goal") not in goals.ids():
                raise BadRequest("unknown goal")
            if body.get("kind") not in KINDS:
                raise BadRequest("kind must be minutes, wpm or score")
            value = float(body.get("value"))
            if not 0 <= value <= 1000:
                raise BadRequest("value out of range")
            srv.store.add_log(d, body["goal"], body["kind"], value, str(body.get("note", ""))[:200])
            return srv.state(d)
        if path == "/api/report":
            if not srv.report_lock.acquire(blocking=False):
                raise BadRequest("a report is already being written")
            try:
                result = make_report(d, cfg, srv.store, now=srv.clock())
            finally:
                srv.report_lock.release()
            return {**srv.state(d), "result": result}
        if path == "/api/draft":
            if not isinstance(body.get("plan"), list):
                raise BadRequest("plan must be a list")
            draft = srv.store.get_draft(d)
            plan, problems = validate_plan(body["plan"], [], load_goals(cfg))
            if draft:  # keep clash marks computed against Calendio
                clash = {(p["title"], p["start"]): p.get("clash", False) for p in draft["plan"]}
                for p in plan:
                    p["clash"] = clash.get((p["title"], p["start"]), False)
            srv.store.save_draft(d, plan, notes=(draft or {}).get("notes", []) + problems)
            return {"draft": srv.store.get_draft(d)}
        if path == "/api/accept":
            draft = srv.store.get_draft(d)
            if not draft:
                raise LookupError("no draft for that date")
            res = accept(d, draft["plan"], cfg, load_goals(cfg))
            srv.store.set_draft_status(d, "accepted")
            return {"accepted": res, "draft": srv.store.get_draft(d)}
        raise LookupError("not found")


def make_server(cfg: Config, port: int | None = None, clock=None) -> DayboardServer:
    clock = clock or (lambda: datetime.now(cfg.tz))
    return DayboardServer(cfg, cfg.port if port is None else port, clock)
