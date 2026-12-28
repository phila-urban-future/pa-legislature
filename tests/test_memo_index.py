"""harvester/memos.py fetch: a block or outage page must stop the run, not read as a session with no memos."""
import argparse
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "harvester"))
import memos  # noqa: E402


class MemoIndex(unittest.TestCase):
    def fetch(self, page):
        args = argparse.Namespace(session="2027", delay=0, refresh_days=7, min_age_minutes=60, limit=None)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(memos, "cache_dir", lambda s: d), \
             mock.patch.object(memos, "get", lambda url: page), contextlib.redirect_stderr(io.StringIO()):
            memos.fetch(args)

    def test_a_block_page_stops_the_run(self):
        with self.assertRaises(SystemExit):
            self.fetch("<html><title>Access Denied</title><body>Checking your browser</body></html>")

    def test_an_empty_search_does_not(self):
        self.fetch("<title>Co-Sponsorship Memo Search Results - 2027-2028 Regular Session</title>")


if __name__ == "__main__":
    unittest.main()
