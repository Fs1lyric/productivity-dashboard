import os
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

from dayboard.collect.gitlog import commits
from dayboard.day import window

DHAKA = ZoneInfo("Asia/Dhaka")


def commit(repo: Path, name: str, when: str, msg: str):
    (repo / name).write_text(msg)
    env = dict(os.environ, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
    subprocess.run(["git", "-C", str(repo), "add", name], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", msg],
                   check=True, env=env)


class GitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        a = root / "pyproj"
        a.mkdir()
        subprocess.run(["git", "init", "-q", str(a)], check=True)
        commit(a, "old.py", "2026-11-23T12:00:00+06:00", "old")
        commit(a, "main.py", "2026-11-24T12:00:00+06:00", "add main")
        commit(a, "algo.cpp", "2026-11-25T01:00:00+06:00", "late night cpp")
        (root / "not-a-repo").mkdir()
        self.root = root

    def tearDown(self):
        self.tmp.cleanup()

    def test_commits_in_day_window_with_files(self):
        start, end = window(date(2026, 11, 24), DHAKA, 4)
        got = commits(self.root, start, end)
        self.assertEqual([c["subject"] for c in got], ["add main", "late night cpp"])
        self.assertEqual(got[0]["repo"], "pyproj")
        self.assertEqual(got[1]["files"], ["algo.cpp"])

    def test_missing_root_gives_nothing(self):
        start, end = window(date(2026, 11, 24), DHAKA, 4)
        self.assertEqual(commits(self.root / "nope", start, end), [])


if __name__ == "__main__":
    unittest.main()
