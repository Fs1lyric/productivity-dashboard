import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dayboard.collect.wellbeing import samples, summarize, tidy
from dayboard.day import window

DHAKA = ZoneInfo("Asia/Dhaka")


def ts(y, mo, d, h, mi):
    return int(datetime(y, mo, d, h, mi, tzinfo=DHAKA).timestamp())


class WellbeingTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "2026-11-24.tsv").write_text(
            f"{ts(2026, 11, 24, 3, 50)}\tghostty\n"  # before the day starts
            f"{ts(2026, 11, 24, 10, 0)}\tcom.mitchellh.ghostty\n"
            f"{ts(2026, 11, 24, 10, 1)}\tzen-browser\n"
            f"{ts(2026, 11, 24, 10, 2)}\tzen\n"
            "garbage line\n"
        )
        (self.dir / "2026-11-25.tsv").write_text(
            f"{ts(2026, 11, 25, 1, 0)}\tghostty\n"  # late night, still the 24th
            f"{ts(2026, 11, 25, 5, 0)}\tghostty\n"  # next day
        )

    def tearDown(self):
        self.tmp.cleanup()

    def test_tidy_matches_fluidity_wellbeing(self):
        self.assertEqual(tidy("com.mitchellh.ghostty"), "ghostty")
        self.assertEqual(tidy("zen-browser"), "zen")
        self.assertEqual(tidy("Helium-bin"), "helium")

    def test_samples_cover_only_the_day_window(self):
        start, end = window(date(2026, 11, 24), DHAKA, 4)
        got = samples(self.dir, start, end)
        self.assertEqual([a for _, a in got], ["ghostty", "zen", "zen", "ghostty"])

    def test_missing_dir_gives_no_samples(self):
        start, end = window(date(2026, 11, 24), DHAKA, 4)
        self.assertEqual(samples(self.dir / "nope", start, end), [])

    def test_summarize_counts_minutes_per_app_and_hour(self):
        start, end = window(date(2026, 11, 24), DHAKA, 4)
        s = summarize(samples(self.dir, start, end), DHAKA)
        self.assertEqual(s["minutes"], 4)
        self.assertEqual(s["apps"], [{"app": "ghostty", "minutes": 2}, {"app": "zen", "minutes": 2}])
        self.assertEqual(s["hours"][10], 3)
        self.assertEqual(s["hours"][1], 1)


if __name__ == "__main__":
    unittest.main()
