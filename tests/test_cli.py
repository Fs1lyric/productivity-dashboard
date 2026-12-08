import os
import stat
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

from dayboard.__main__ import main


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        fake = root / "claude"
        fake.write_text('#!/bin/sh\ncat >/dev/null\necho \'{"report": "ok", "plan": []}\'\n')
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        self.env = mock.patch.dict(os.environ, {
            "DAYBOARD_DATA_DIR": str(root / "data"), "DAYBOARD_CONFIG_DIR": str(root / "conf"),
            "DAYBOARD_CALENDIO_DB": str(root / "none.db"), "DAYBOARD_WELLBEING_DIR": str(root / "wb"),
            "DAYBOARD_TODO_DIR": str(root / "todo"), "DAYBOARD_REPOS_ROOT": str(root / "repos"),
            "DAYBOARD_CLAUDE": str(fake), "DAYBOARD_TZ": "Asia/Dhaka"})
        self.env.start()
        self.root = root

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def run_cli(self, *args):
        out = StringIO()
        with redirect_stdout(out):
            code = main(list(args))
        return code, out.getvalue()

    def test_init_writes_config(self):
        code, out = self.run_cli("init")
        self.assertEqual(code, 0)
        self.assertTrue((self.root / "conf/goals.md").is_file())

    def test_nightly_then_skip(self):
        code, out = self.run_cli("nightly", "2026-11-24")
        self.assertEqual(code, 0)
        self.assertIn("report written", out)
        code, out = self.run_cli("nightly", "2026-11-24")
        self.assertIn("skipping", out)

    def test_collect_and_backfill(self):
        self.assertIn("0 blocks", self.run_cli("collect", "2026-11-24")[1])
        code, out = self.run_cli("backfill", "3")
        self.assertEqual(len(out.strip().splitlines()), 3)


if __name__ == "__main__":
    unittest.main()
