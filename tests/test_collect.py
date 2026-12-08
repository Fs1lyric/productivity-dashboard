import tempfile
import unittest
from datetime import date, datetime
from importlib import resources
from pathlib import Path
from zoneinfo import ZoneInfo

from dayboard.collect.pipeline import collect_day
from dayboard.config import Config
from dayboard.goals import parse_goals
from dayboard.store import Store
from tests.helpers import make_calendio

DHAKA = ZoneInfo("Asia/Dhaka")
GOALS = parse_goals(resources.files("dayboard").joinpath("defaults/goals.md").read_text())


def cfg_for(root: Path) -> Config:
    return Config(tz_name="Asia/Dhaka", day_start_hour=4, port=0, calendio_db=root / "cal.db",
                  wellbeing_dir=root / "wb", todo_dir=root / "todo", repos_root=root / "repos",
                  data_dir=root / "data", config_dir=root / "conf", claude_cmd="false")


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cfg = cfg_for(self.root)
        self.store = Store(self.cfg.db_path)

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_everything_missing_gives_checks_not_a_crash(self):
        data = collect_day(date(2026, 11, 24), self.cfg, GOALS, self.store,
                           now=datetime(2026, 11, 25, 5, tzinfo=DHAKA))
        sources = {c["source"] for c in data["checks"]}
        self.assertEqual(sources, {"calendio", "wellbeing", "todos"})
        self.assertEqual(data["blocks"], [])
        self.assertEqual(self.store.get_day(date(2026, 11, 24))["date"], "2026-11-24")

    def test_full_day(self):
        make_calendio(self.cfg.calendio_db, [("vimtutor", "2026-11-24T03:00:00Z", "2026-11-24T04:00:00Z")])
        self.cfg.wellbeing_dir.mkdir()
        t0 = int(datetime(2026, 11, 24, 9, tzinfo=DHAKA).timestamp())
        (self.cfg.wellbeing_dir / "2026-11-24.tsv").write_text(
            "".join(f"{t0 + 60 * i}\tnvim\n" for i in range(60)))
        self.cfg.todo_dir.mkdir()
        (self.cfg.todo_dir / "2026-11-24 Checklist.md").write_text("- [x] typing practice\n")
        self.store.add_log(date(2026, 11, 24), "typing", "wpm", 48, "")
        data = collect_day(date(2026, 11, 24), self.cfg, GOALS, self.store,
                           now=datetime(2026, 11, 25, 5, tzinfo=DHAKA))
        self.assertEqual(data["blocks"][0]["status"], "done")
        self.assertEqual(data["screen"]["minutes"], 60)
        self.assertEqual(data["goals"]["vim"]["screen_minutes"], 60)
        self.assertEqual(data["goals"]["typing"]["metric"], 48)
        self.assertEqual(data["goals"]["typing"]["todos_done"], 1)
        self.assertEqual([c["source"] for c in data["checks"]], ["wellbeing"])  # only 60 min logged all day


if __name__ == "__main__":
    unittest.main()
