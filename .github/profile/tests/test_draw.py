import contextlib
import datetime as dt
import io
import json
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import draw  # noqa: E402
from github import Commit  # noqa: E402

ALL = sorted(f"{name}-{theme}.svg" for name in ("hero", "synclane", "days", "tools") for theme in ("dark", "light"))
INPUT = {
    "commits": [{"commit": {"author": {"name": "umit", "date": "2026-11-23T09:00:00Z"}, "message": "A job carries arguments"},
                 "author": {"login": "umitbicici"}, "parents": [{"sha": "a"}]}],
    "days": {"data": {"user": {"contributionsCollection": {
        "restrictedContributionsCount": 3,
        "contributionCalendar": {"weeks": [{"contributionDays": [{"date": "2026-12-01", "contributionCount": 4}]}]}}}}},
}


def boom(*args, **kwargs):
    raise OSError("HTTP Error 403: rate limit exceeded")


def some_commits(*args, **kwargs):
    return [Commit(dt.date(2026, 11, 23), "A job carries arguments")]


def some_days(login, token, today, **kwargs):
    return [(today - dt.timedelta(days=29 - i), i % 3) for i in range(30)], False


class DrawTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.out = self.dir.name

    def test_input_file_gives_all_eight_images(self):
        path = os.path.join(self.out, "in.json")
        with open(path, "w") as f:
            json.dump(INPUT, f)
        code = draw.main(["--out", self.out, "--input", path, "--today", "2026-12-02"])
        self.assertEqual(code, 0)
        self.assertEqual(sorted(n for n in os.listdir(self.out) if n.endswith(".svg")), ALL)

    def test_a_failed_commit_fetch_keeps_the_published_card_and_draws_the_rest(self):
        kept = os.path.join(self.out, "synclane-dark.svg")
        with open(kept, "w") as f:
            f.write("yesterday's card")
        log = io.StringIO()
        with contextlib.redirect_stderr(log):
            code = draw.main(["--out", self.out, "--today", "2026-12-02"], fetch_commits=boom, fetch_days=some_days)
        self.assertEqual(code, 0)
        self.assertIn("synclane-dark.svg not redrawn", log.getvalue())
        self.assertIn("rate limit exceeded", log.getvalue())
        with open(kept) as f:
            self.assertEqual(f.read(), "yesterday's card")
        written = sorted(n for n in os.listdir(self.out) if n.endswith(".svg"))
        self.assertEqual(written, [n for n in ALL if n != "synclane-light.svg"])

    def test_a_failed_contributions_fetch_still_draws_the_commits(self):
        with contextlib.redirect_stderr(io.StringIO()):
            code = draw.main(["--out", self.out, "--today", "2026-12-02"], fetch_commits=some_commits, fetch_days=boom)
        self.assertEqual(code, 0)
        written = sorted(n for n in os.listdir(self.out) if n.endswith(".svg"))
        self.assertEqual(written, [n for n in ALL if not n.startswith("days-")])

    def test_creates_the_output_directory(self):
        out = os.path.join(self.out, "new", "dist")
        draw.main(["--out", out, "--today", "2026-12-02"], fetch_commits=some_commits, fetch_days=some_days)
        self.assertEqual(sorted(os.listdir(out)), ALL)


class ReadmeTest(unittest.TestCase):
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

    def test_the_readme_shows_exactly_the_images_that_are_drawn(self):
        with open(os.path.join(self.ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        shown = set(re.findall(r"/umitbicici/umitbicici/output/([a-z]+-(?:dark|light)\.svg)", readme))
        self.assertEqual(sorted(shown), ALL)

    def test_every_picture_has_an_alt_text(self):
        with open(os.path.join(self.ROOT, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        self.assertEqual(len(re.findall(r"<img [^>]*alt=\"[^\"]{10,}\"", readme)), 4)


if __name__ == "__main__":
    unittest.main()
