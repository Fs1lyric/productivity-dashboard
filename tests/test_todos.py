import tempfile
import unittest
from datetime import date
from pathlib import Path

from dayboard.collect.todos import find_file, todos


class TodosTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "2026-11-9 Checklist.md").write_text(
            "- [x] study for exam for 4h\n- [ ] play chess\n* [X] Code for 30 minutes.\n\n[[2026-11-09]]\n"
        )
        (self.dir / "2026-11-24 Checklist.md").write_text("- [ ] math revision\n")
        (self.dir / "2026-11-2 to do list.md").write_text("- [x] journal\n")
        (self.dir / "2026-11-20.md").write_text("- [x] not the 2nd\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_finds_unpadded_and_padded_names(self):
        self.assertEqual(find_file(self.dir, date(2026, 11, 9)).name, "2026-11-9 Checklist.md")
        self.assertEqual(find_file(self.dir, date(2026, 11, 24)).name, "2026-11-24 Checklist.md")
        self.assertEqual(find_file(self.dir, date(2026, 11, 2)).name, "2026-11-2 to do list.md")
        self.assertIsNone(find_file(self.dir, date(2026, 11, 3)))

    def test_parses_checkboxes(self):
        got = todos(self.dir, date(2026, 11, 9))
        self.assertEqual(got["file"], "2026-11-9 Checklist.md")
        self.assertEqual(got["items"], [
            {"text": "study for exam for 4h", "done": True},
            {"text": "play chess", "done": False},
            {"text": "Code for 30 minutes.", "done": True},
        ])

    def test_no_file_gives_none(self):
        self.assertIsNone(todos(self.dir, date(2026, 1, 1)))
        self.assertIsNone(todos(self.dir / "missing", date(2026, 1, 1)))


if __name__ == "__main__":
    unittest.main()
