import tempfile
import unittest
from datetime import date
from pathlib import Path

from dayboard.store import Store


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "sub" / "d.db")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_day_roundtrip_and_range(self):
        for n in (20, 21, 23):
            self.store.save_day(date(2026, 11, n), {"date": f"2026-11-{n}", "x": n})
        self.store.save_day(date(2026, 11, 21), {"date": "2026-11-21", "x": 99})
        self.assertEqual(self.store.get_day(date(2026, 11, 21))["x"], 99)
        self.assertIsNone(self.store.get_day(date(2026, 11, 22)))
        self.assertEqual([d["x"] for d in self.store.days_between(date(2026, 11, 21), date(2026, 11, 23))], [99, 23])

    def test_report_and_draft(self):
        self.store.save_report(date(2026, 11, 24), "## Good day", None)
        self.assertEqual(self.store.get_report(date(2026, 11, 24))["report"], "## Good day")
        self.store.save_draft(date(2026, 11, 25), [{"title": "math", "start": "09:00", "end": "10:00"}])
        d = self.store.get_draft(date(2026, 11, 25))
        self.assertEqual(d["status"], "draft")
        self.store.set_draft_status(date(2026, 11, 25), "accepted")
        self.assertEqual(self.store.get_draft(date(2026, 11, 25))["status"], "accepted")

    def test_logs(self):
        self.store.add_log(date(2026, 11, 24), "typing", "wpm", 55.5, "30s test")
        self.store.add_log(date(2026, 11, 23), "finals", "score", 82, "math mock")
        self.assertEqual([l["value"] for l in self.store.logs_for(date(2026, 11, 24))], [55.5])
        self.assertEqual(len(self.store.logs_since(date(2026, 11, 1))), 2)


if __name__ == "__main__":
    unittest.main()
