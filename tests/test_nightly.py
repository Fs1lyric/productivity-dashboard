import json
import sqlite3
import stat
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dayboard.calendio_write import accept
from dayboard.nightly import load_goals, make_report
from dayboard.store import Store
from tests.helpers import make_calendio
from tests.test_collect import cfg_for

DHAKA = ZoneInfo("Asia/Dhaka")

REPLY = {
    "report": "### Wins\nShowed up.",
    "plan": [
        {"title": "typing drill", "start": "09:00", "end": "09:15", "goal": "typing"},
        {"title": "chess", "start": "16:00", "end": "17:00", "goal": ""},  # clashes with study group
        {"title": "math revision", "start": "18:00", "end": "19:30", "goal": "finals"},
    ],
}


class NightlyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cfg = cfg_for(self.root)
        make_calendio(self.cfg.calendio_db, [
            ("math revision", "2026-11-24T12:00:00Z", "2026-11-24T13:00:00Z"),
            ("study group", "2026-11-25T09:30:00Z", "2026-11-25T11:30:00Z"),  # 15:30-17:30 on the 25th
        ])
        fake = self.root / "fake-claude"
        (self.root / "reply.json").write_text(json.dumps(REPLY))
        fake.write_text(f"#!/bin/sh\ncat > {self.root}/prompt.txt\ncat {self.root}/reply.json\n")
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        self.cfg.claude_cmd = str(fake)
        self.store = Store(self.cfg.db_path)
        self.now = datetime(2026, 11, 25, 4, 5, tzinfo=DHAKA)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_seeds_config_files(self):
        goals = load_goals(self.cfg)
        self.assertTrue(self.cfg.goals_file.is_file())
        self.assertTrue(self.cfg.rules_file.is_file())
        self.assertIn("finals", goals.ids())

    def test_report_and_draft_saved(self):
        out = make_report(date(2026, 11, 24), self.cfg, self.store, now=self.now)
        self.assertIsNone(out["error"])
        self.assertEqual(self.store.get_report(date(2026, 11, 24))["report"], "### Wins\nShowed up.")
        draft = self.store.get_draft(date(2026, 11, 25))
        self.assertEqual([p["title"] for p in draft["plan"]], ["typing drill", "chess", "math revision"])
        self.assertTrue(draft["plan"][1]["clash"])
        self.assertEqual(draft["notes"], [])
        prompt = (self.root / "prompt.txt").read_text()
        self.assertIn("study group", prompt)  # tomorrow's fixed events reach Claude

    def test_plan_problems_are_kept_with_the_draft(self):
        (self.root / "reply.json").write_text(json.dumps({"report": "r", "plan": [
            {"title": "x", "start": "25:00", "end": "26:00"}]}))
        make_report(date(2026, 11, 24), self.cfg, self.store, now=self.now)
        self.assertIn("bad times", self.store.get_draft(date(2026, 11, 25))["notes"][0])

    def test_claude_failure_is_recorded(self):
        self.cfg.claude_cmd = "false"
        out = make_report(date(2026, 11, 24), self.cfg, self.store, now=self.now)
        self.assertIn("exited 1", out["error"])
        self.assertIn("exited 1", self.store.get_report(date(2026, 11, 24))["error"])

    def test_accepted_draft_is_not_overwritten(self):
        make_report(date(2026, 11, 24), self.cfg, self.store, now=self.now)
        self.store.set_draft_status(date(2026, 11, 25), "accepted")
        make_report(date(2026, 11, 24), self.cfg, self.store, now=self.now)
        self.assertEqual(self.store.get_draft(date(2026, 11, 25))["status"], "accepted")

    def test_accept_backs_up_and_inserts_free_blocks_only(self):
        make_report(date(2026, 11, 24), self.cfg, self.store, now=self.now)
        goals = load_goals(self.cfg)
        res = accept(date(2026, 11, 25), self.store.get_draft(date(2026, 11, 25))["plan"], self.cfg, goals,
                     now=self.now)
        self.assertEqual(res["added"], 2)
        self.assertEqual(res["skipped"], ["chess"])
        self.assertTrue(Path(res["backup"]).is_file())
        con = sqlite3.connect(self.cfg.calendio_db)
        rows = con.execute("SELECT title, start, end, tz, color, calendar_id FROM events "
                           "WHERE notes LIKE 'Planned with dayboard%' ORDER BY start").fetchall()
        con.close()
        self.assertEqual(rows[0], ("typing drill", "2026-11-25T03:00:00Z", "2026-11-25T03:15:00Z",
                                   "Asia/Dhaka", "#f783ac", 1))
        self.assertEqual(rows[1][0], "math revision")
        # accepting twice adds nothing new
        res2 = accept(date(2026, 11, 25), self.store.get_draft(date(2026, 11, 25))["plan"], self.cfg, goals,
                      now=self.now)
        self.assertEqual(res2["added"], 0)


if __name__ == "__main__":
    unittest.main()
