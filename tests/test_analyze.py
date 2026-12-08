import unittest
from datetime import datetime, timedelta
from importlib import resources
from zoneinfo import ZoneInfo

from dayboard.analyze import block_statuses, goal_progress
from dayboard.goals import parse_goals

DHAKA = ZoneInfo("Asia/Dhaka")
GOALS = parse_goals(resources.files("dayboard").joinpath("defaults/goals.md").read_text())


def at(h, m=0):
    return datetime(2026, 11, 24, h, m, tzinfo=DHAKA)


def block(title, h1, h2):
    s, e = at(h1), at(h2)
    return {"title": title, "start": s.isoformat(), "end": e.isoformat(), "minutes": int((e - s).seconds / 60)}


def minutes(app, h1, h2):
    t, end, out = at(h1), at(h2), []
    while t < end:
        out.append((int(t.timestamp()), app))
        t += timedelta(minutes=1)
    return out


class BlockStatusTest(unittest.TestCase):
    def test_statuses(self):
        blocks = [
            block("vimtutor practice", 9, 10),       # in nvim the whole time -> done
            block("math revision", 10, 11),          # PC idle -> away (likely paper study)
            block("learn vim motions", 11, 12),      # on zen instead -> drifted
            block("lunch", 12, 13),                  # untagged, on PC -> active
            block("play chess", 13, 14),             # ticked on the checklist -> done
            block("python basics", 20, 21),          # in the future -> upcoming
        ]
        smp = minutes("nvim", 9, 10) + minutes("zen", 11, 12) + minutes("ghostty", 12, 13) + minutes("zen", 13, 14)
        todos = {"items": [{"text": "play chess", "done": True}, {"text": "math revision", "done": False}]}
        got = block_statuses(blocks, smp, todos, GOALS, now=at(15))
        self.assertEqual([b["status"] for b in got], ["done", "away", "drifted", "active", "done", "upcoming"])
        self.assertEqual(got[0]["goal"], "vim")
        self.assertEqual(got[2]["top_apps"], [{"app": "zen", "minutes": 60}])
        self.assertEqual(got[1]["screen_minutes"], 0)

    def test_shared_app_counts_for_the_block_goal(self):
        # ghostty belongs to python and cpp: inside a python block it is python work
        got = block_statuses([block("python basics", 9, 10)], minutes("ghostty", 9, 10), None, GOALS, now=at(15))
        self.assertEqual(got[0]["status"], "done")
        p = goal_progress(got, minutes("ghostty", 9, 10) + minutes("ghostty", 16, 17), None, [], [], GOALS)
        self.assertEqual(p["python"]["screen_minutes"], 60)  # the 16:00 hour is ambiguous, so not counted
        self.assertEqual(p["cpp"]["screen_minutes"], 0)

    def test_generic_words_do_not_match_todos(self):
        todos = {"items": [{"text": "math revision", "done": True}, {"text": "play chess", "done": True}]}
        got = block_statuses([block("biology revision", 9, 10), block("chess puzzles", 10, 11)], [], todos,
                             GOALS, now=at(15))
        self.assertEqual([b["status"] for b in got], ["away", "done"])

    def test_ticked_block_is_done_even_before_its_time(self):
        todos = {"items": [{"text": "chemistry chapter 4", "done": True}]}
        got = block_statuses([block("chemistry chapter 4", 19, 21)], [], todos, GOALS, now=at(15))
        self.assertEqual(got[0]["status"], "done")

    def test_block_in_progress_is_now(self):
        got = block_statuses([block("math revision", 14, 16)], [], None, GOALS, now=at(15))
        self.assertEqual(got[0]["status"], "now")


class GoalProgressTest(unittest.TestCase):
    def test_progress_adds_screen_offscreen_and_logged_minutes(self):
        blocks = block_statuses(
            [block("math revision", 10, 11), block("vimtutor", 9, 10)],
            minutes("nvim", 9, 10), {"items": [{"text": "Assessment mock test", "done": True}]}, GOALS, now=at(15))
        commits = [{"repo": "sample-project", "files": ["game.py"], "subject": "x"}]
        logs = [{"goal": "typing", "kind": "wpm", "value": 52}, {"goal": "typing", "kind": "wpm", "value": 61},
                {"goal": "cpp", "kind": "minutes", "value": 25}]
        p = goal_progress(blocks, minutes("nvim", 9, 10), {"items": [{"text": "Assessment mock test", "done": True}]},
                          commits, logs, GOALS)
        self.assertEqual(p["vim"]["screen_minutes"], 60)
        self.assertEqual(p["finals"]["offscreen_minutes"], 60)
        self.assertEqual(p["finals"]["minutes"], 60)
        self.assertEqual(p["assessment"]["todos_done"], 1)
        self.assertEqual(p["python"]["commits"], 1)
        self.assertEqual(p["typing"]["metric"], 61)
        self.assertEqual(p["cpp"]["minutes"], 25)
        self.assertEqual(p["scholarship"]["minutes"], 0)


if __name__ == "__main__":
    unittest.main()
