import unittest
from datetime import date, datetime
from zoneinfo import ZoneInfo

from dayboard.day import day_of, window

DHAKA = ZoneInfo("Asia/Dhaka")


class WindowTest(unittest.TestCase):
    def test_day_runs_from_4am_to_4am_next_day(self):
        start, end = window(date(2026, 11, 24), DHAKA, 4)
        self.assertEqual(start, datetime(2026, 11, 24, 4, 0, tzinfo=DHAKA))
        self.assertEqual(end, datetime(2026, 11, 25, 4, 0, tzinfo=DHAKA))

    def test_late_night_counts_toward_previous_day(self):
        self.assertEqual(day_of(datetime(2026, 11, 25, 2, 30, tzinfo=DHAKA), DHAKA, 4), date(2026, 11, 24))
        self.assertEqual(day_of(datetime(2026, 11, 25, 4, 0, tzinfo=DHAKA), DHAKA, 4), date(2026, 11, 25))

    def test_day_of_converts_other_zones(self):
        utc = datetime(2026, 11, 24, 21, 0, tzinfo=ZoneInfo("UTC"))  # 03:00 in Dhaka next day
        self.assertEqual(day_of(utc, DHAKA, 4), date(2026, 11, 24))


if __name__ == "__main__":
    unittest.main()
