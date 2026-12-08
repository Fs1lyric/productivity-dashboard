import unittest
from importlib import resources

from dayboard.goals import parse_goals


class GoalsTest(unittest.TestCase):
    def setUp(self):
        text = resources.files("dayboard").joinpath("defaults/goals.md").read_text()
        self.goals = parse_goals(text)

    def test_default_goals_parse(self):
        self.assertEqual([g.id for g in self.goals.items],
                         ["finals", "assessment", "scholarship", "python", "cpp", "vim", "typing", "setup"])
        self.assertEqual(self.goals.get("typing").metric, "wpm")
        self.assertEqual(self.goals.get("finals").color, "#ff6b6b")

    def test_tag_text_uses_word_boundaries(self):
        self.assertEqual(self.goals.tag("Math revision (finals 22nd)"), "finals")
        self.assertEqual(self.goals.tag("C++ practice on codeforces"), "cpp")
        self.assertEqual(self.goals.tag("30 min vimtutor"), "vim")
        self.assertEqual(self.goals.tag("Assessment model test"), "assessment")
        self.assertIsNone(self.goals.tag("happy dinner"))  # "py" must not match inside "happy"
        self.assertIsNone(self.goals.tag("typewriter shopping"))

    def test_tag_app(self):
        self.assertEqual(self.goals.tag_app("nvim"), "vim")
        self.assertIsNone(self.goals.tag_app("ghostty"))  # shared by python and cpp, so no single goal
        self.assertEqual(self.goals.app_goals("ghostty"), ["python", "cpp"])

    def test_tag_commit_prefers_repo_then_extension(self):
        self.assertEqual(self.goals.tag_commit("fluidity", ["bin/x.py"]), "setup")
        self.assertEqual(self.goals.tag_commit("atomsim", ["src/a.cpp", "src/a.hpp", "README.md"]), "cpp")
        self.assertEqual(self.goals.tag_commit("sample-project", ["game.py"]), "python")
        self.assertIsNone(self.goals.tag_commit("notes", ["a.md"]))

    def test_bad_goal_without_id_is_skipped(self):
        g = parse_goals("## Nameless\nkeywords: x\n\n## Real\nid: real\nkeywords: y\n")
        self.assertEqual([x.id for x in g.items], ["real"])


if __name__ == "__main__":
    unittest.main()
