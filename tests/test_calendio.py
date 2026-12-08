import tempfile
import unittest
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

from dayboard.collect.calendio import blocks
from dayboard.day import window
from tests.helpers import make_calendio

DHAKA = ZoneInfo("Asia/Dhaka")


class CalendioTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = make_calendio(Path(self.tmp.name) / "cal.db", [
            ("yesterday", "2026-11-23T10:00:00Z", "2026-11-23T11:00:00Z"),
            ("math revision", "2026-11-24T14:00:00Z", "2026-11-24T15:00:00Z"),  # 20:00-21:00 Dhaka
            ("chess", "2026-11-24T05:00:00Z", "2026-11-24T06:30:00Z"),  # 11:00-12:30 Dhaka
            ("late reading", "2026-11-24T20:00:00Z", "2026-11-24T21:00:00Z"),  # 02:00 next day = still the 24th
            ("next day", "2026-11-24T23:00:00Z", "2026-11-25T00:00:00Z"),  # 05:00 the 25th
        ])

    def tearDown(self):
        self.tmp.cleanup()

    def test_blocks_in_window_sorted_with_local_times(self):
        start, end = window(date(2026, 11, 24), DHAKA, 4)
        got = blocks(self.db, start, end, DHAKA)
        self.assertEqual([b["title"] for b in got], ["chess", "math revision", "late reading"])
        self.assertEqual(got[0]["start"], "2026-11-24T11:00:00+06:00")
        self.assertEqual(got[0]["minutes"], 90)
        self.assertEqual(got[0]["color"], "#f5dfb4")

    def test_missing_db_raises(self):
        start, end = window(date(2026, 11, 24), DHAKA, 4)
        with self.assertRaises(FileNotFoundError):
            blocks(Path(self.tmp.name) / "none.db", start, end, DHAKA)


if __name__ == "__main__":
    unittest.main()
