import os
import stat
import tempfile
import unittest
from datetime import date
from importlib import resources
from pathlib import Path

from dayboard.goals import parse_goals
from dayboard.report import build_prompt, parse_response, run_claude, validate_plan

GOALS = parse_goals(resources.files("dayboard").joinpath("defaults/goals.md").read_text())


class ParseTest(unittest.TestCase):
    def test_json_inside_code_fence(self):
        text = 'Sure!\n```json\n{"report": "## Day\\nGood.", "plan": [{"title": "math", "start": "18:00", "end": "19:00", "goal": "finals"}]}\n```'
        got = parse_response(text)
        self.assertEqual(got["report"], "## Day\nGood.")
        self.assertEqual(got["plan"][0]["title"], "math")

    def test_plain_text_falls_back_to_report_only(self):
        got = parse_response("Just words, no JSON.")
        self.assertEqual(got, {"report": "Just words, no JSON.", "plan": [], "parse_error": True})


class ValidateTest(unittest.TestCase):
    def test_drops_bad_items_and_marks_clashes(self):
        plan = [
            {"title": "math revision", "start": "18:00", "end": "19:30", "goal": "finals"},
            {"title": "overlaps math", "start": "19:00", "end": "20:00", "goal": "finals"},
            {"title": "backwards", "start": "12:00", "end": "11:00"},
            {"title": "", "start": "10:00", "end": "11:00"},
            {"title": "too early", "start": "03:00", "end": "04:00"},
            {"title": "typing drill", "start": "10:00", "end": "10:15", "goal": "nonsense"},
            {"title": "vim drill", "start": "16:00", "end": "16:15", "goal": "vim"},
        ]
        existing = [{"title": "study group", "start": "2026-11-25T15:30:00+06:00", "end": "2026-11-25T17:00:00+06:00"}]
        clean, problems = validate_plan(plan, existing, GOALS)
        self.assertEqual([p["title"] for p in clean], ["typing drill", "vim drill", "math revision"])
        self.assertEqual(clean[0]["goal"], "typing")  # unknown goal id re-tagged from the title
        self.assertTrue(clean[1]["clash"])
        self.assertFalse(clean[2]["clash"])
        self.assertEqual(len(problems), 4)


class PromptTest(unittest.TestCase):
    def test_prompt_carries_goals_rules_day_and_gaps(self):
        day = {"date": "2026-11-24", "blocks": [{"title": "math", "start": "2026-11-24T18:00:00+06:00",
               "end": "2026-11-24T19:00:00+06:00", "status": "away", "goal": "finals", "top_apps": []}],
               "screen": {"minutes": 300, "apps": [{"app": "zen", "minutes": 200}], "hours": [0] * 24},
               "todos": {"items": [{"text": "math", "done": True}]}, "commits": [], "logs": [],
               "goals": {g: {"minutes": 0} for g in GOALS.ids()}, "checks": []}
        p = build_prompt(day, [], GOALS, "- Math is never cut.", date(2026, 11, 25), [], [])
        self.assertIn("Prepare for exams", p)
        self.assertIn("Math is never cut", p)
        self.assertIn("2026-11-25 (Wednesday)", p)
        self.assertIn("zen 200", p)
        self.assertIn('"plan"', p)


class RunTest(unittest.TestCase):
    def test_runs_command_with_prompt_on_stdin(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "claude"
            fake.write_text('#!/bin/sh\necho "args: $*"\ncat\n')
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            out = run_claude("hello prompt", str(fake))
            self.assertIn("hello prompt", out)
            self.assertIn("-p", out)
            self.assertIn("--no-session-persistence", out)

    def test_failure_raises(self):
        with self.assertRaises(RuntimeError):
            run_claude("x", "false")


if __name__ == "__main__":
    unittest.main()
