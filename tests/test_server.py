import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dayboard.server import make_server
from tests.helpers import make_calendio
from tests.test_collect import cfg_for

DHAKA = ZoneInfo("Asia/Dhaka")


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = cfg_for(Path(self.tmp.name))
        make_calendio(self.cfg.calendio_db, [("math revision", "2026-11-24T12:00:00Z", "2026-11-24T13:00:00Z")])
        self.srv = make_server(self.cfg, port=0, clock=lambda: datetime(2026, 11, 24, 20, tzinfo=DHAKA))
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.srv.store.close()
        self.tmp.cleanup()

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return r.status, r.read().decode()

    def post(self, path, body, header=True):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", **({"X-Dayboard": "1"} if header else {})})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())

    def test_page_and_assets(self):
        status, html = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn("dayboard", html)
        self.assertEqual(self.get("/app.js")[0], 200)
        with self.assertRaises(urllib.error.HTTPError):
            self.get("/../config.py")

    def test_state_defaults_to_current_day(self):
        state = json.loads(self.get("/api/state")[1])
        self.assertEqual(state["date"], "2026-11-24")
        self.assertEqual(state["today"], "2026-11-24")
        self.assertEqual(state["data"]["blocks"][0]["title"], "math revision")
        self.assertEqual(state["goals"][0]["id"], "finals")
        self.assertIsNone(state["report"])

    def test_log_then_state_shows_metric(self):
        self.post("/api/log", {"date": "2026-11-24", "goal": "typing", "kind": "wpm", "value": 57})
        state = json.loads(self.get("/api/state?date=2026-11-24")[1])
        self.assertEqual(state["data"]["goals"]["typing"]["metric"], 57)
        self.assertEqual(state["metrics"]["typing"][-1]["value"], 57)

    def test_post_without_header_is_refused(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.post("/api/log", {"goal": "typing", "kind": "wpm", "value": 1}, header=False)
        self.assertEqual(e.exception.code, 403)

    def test_bad_log_is_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.post("/api/log", {"goal": "nope", "kind": "wpm", "value": 1})
        self.assertEqual(e.exception.code, 400)

    def test_edit_draft(self):
        self.srv.store.save_draft(date(2026, 11, 25), [{"title": "a", "start": "09:00", "end": "10:00", "goal": None}])
        out = self.post("/api/draft", {"date": "2026-11-25", "plan": []})
        self.assertEqual(out["draft"]["plan"], [])


if __name__ == "__main__":
    unittest.main()
