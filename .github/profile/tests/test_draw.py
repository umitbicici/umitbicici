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

CARDS = ("hero", "numbers", "languages", "hours", "opensource", "stack")
NEEDS_THE_COUNT = ("numbers", "languages", "hours")
ALL = sorted(f"{name}-{theme}.svg" for name in CARDS for theme in ("dark", "light"))
INPUT = {
    "commits": [{"commit": {"author": {"name": "umit", "date": "2026-11-23T09:00:00Z"}, "message": "A job carries arguments"},
                 "author": {"login": "umitbicici"}, "parents": [{"sha": "a"}]}],
}
COUNT = {"commits": 12, "repositories": 2, "active_days": 3,
         "work": {"since": "2026-10", "commits": 9, "lines_added": 300,
                  "months": [["2026-10", {"C#": 4}], ["2026-11", {"TypeScript": 5}]], "hours": [[1, 10, 9]]}}


def boom(*args, **kwargs):
    raise OSError("HTTP Error 403: rate limit exceeded")


def some_commits(*args, **kwargs):
    return [Commit(dt.date(2026, 11, 23), "A job carries arguments")]


class DrawTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.out = os.path.join(self.dir.name, "dist")
        os.makedirs(self.out)
        self.count = os.path.join(self.dir.name, "work.json")
        with open(self.count, "w") as f:
            json.dump(COUNT, f)

    def written(self):
        return sorted(n for n in os.listdir(self.out) if n.endswith(".svg"))

    def draw(self, *more, fetch_commits=some_commits):
        log = io.StringIO()
        with contextlib.redirect_stderr(log):
            code = draw.main(["--out", self.out, "--data", self.count, *more], fetch_commits=fetch_commits)
        return code, log.getvalue()

    def test_input_file_gives_all_twelve_images(self):
        path = os.path.join(self.dir.name, "in.json")
        with open(path, "w") as f:
            json.dump(INPUT, f)
        code, _ = self.draw("--input", path)
        self.assertEqual(code, 0)
        self.assertEqual(self.written(), ALL)

    def test_the_count_that_is_committed_is_what_is_drawn_by_default(self):
        with contextlib.redirect_stderr(io.StringIO()):
            code = draw.main(["--out", self.out], fetch_commits=some_commits)
        self.assertEqual(code, 0)
        self.assertEqual(self.written(), ALL)

    def test_a_failed_commit_fetch_keeps_the_published_card_and_draws_the_rest(self):
        kept = os.path.join(self.out, "opensource-dark.svg")
        with open(kept, "w") as f:
            f.write("yesterday's card")
        code, log = self.draw(fetch_commits=boom)
        self.assertEqual(code, 0)
        self.assertIn("opensource-dark.svg not redrawn", log)
        self.assertIn("rate limit exceeded", log)
        with open(kept) as f:
            self.assertEqual(f.read(), "yesterday's card")
        self.assertEqual(self.written(), [n for n in ALL if n != "opensource-light.svg"])

    def test_a_missing_count_keeps_the_three_cards_that_need_it_and_draws_the_rest(self):
        os.remove(self.count)
        code, log = self.draw()
        self.assertEqual(code, 0)
        self.assertIn("numbers-dark.svg not redrawn", log)
        self.assertEqual(self.written(), [n for n in ALL if not n.startswith(NEEDS_THE_COUNT)])

    def test_a_count_that_is_not_json_is_treated_like_a_missing_one(self):
        with open(self.count, "w") as f:
            f.write("{ not json")
        code, log = self.draw()
        self.assertEqual(code, 0)
        self.assertIn("hours-light.svg not redrawn", log)
        self.assertEqual(self.written(), [n for n in ALL if not n.startswith(NEEDS_THE_COUNT)])

    def test_a_count_with_a_part_missing_is_treated_like_a_missing_one(self):
        with open(self.count, "w") as f:
            json.dump({"commits": 3}, f)
        code, _ = self.draw()
        self.assertEqual(code, 0)
        self.assertEqual(self.written(), [n for n in ALL if not n.startswith(NEEDS_THE_COUNT)])

    def test_creates_the_output_directory(self):
        self.out = os.path.join(self.dir.name, "new", "dist")
        self.draw()
        self.assertEqual(sorted(os.listdir(self.out)), ALL)

    def test_images_no_card_draws_any_more_stay_unless_asked(self):
        for name in ("days-dark.svg", "tools-light.svg"):
            open(os.path.join(self.out, name), "w").close()
        self.draw()
        self.assertEqual(self.written(), sorted(ALL + ["days-dark.svg", "tools-light.svg"]))

    def test_prune_removes_images_no_card_draws_any_more_and_nothing_else(self):
        for name in ("days-dark.svg", "tools-light.svg", "notes.txt"):
            open(os.path.join(self.out, name), "w").close()
        self.draw("--prune")
        self.assertEqual(sorted(os.listdir(self.out)), sorted(ALL + ["notes.txt"]))

    def test_prune_keeps_a_published_card_that_could_not_be_redrawn(self):
        kept = os.path.join(self.out, "opensource-dark.svg")
        open(kept, "w").close()
        self.draw("--prune", fetch_commits=boom)
        self.assertTrue(os.path.exists(kept))


class RepositoryTest(unittest.TestCase):
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

    def readme(self):
        with open(os.path.join(self.ROOT, "README.md"), encoding="utf-8") as f:
            return f.read()

    def test_the_readme_shows_exactly_the_images_that_are_drawn(self):
        shown = set(re.findall(r"/umitbicici/umitbicici/output/([a-z]+-(?:dark|light)\.svg)", self.readme()))
        self.assertEqual(sorted(shown), ALL)

    def test_every_picture_has_an_alt_text(self):
        self.assertEqual(len(re.findall(r"<img [^>]*alt=\"[^\"]{10,}\"", self.readme())), len(CARDS))

    def test_the_committed_count_holds_totals_and_names_nothing(self):
        with open(os.path.join(self.ROOT, ".github", "profile", "data", "work.json"), encoding="utf-8") as f:
            count = json.load(f)
        self.assertEqual(sorted(count), ["active_days", "commits", "repositories", "work"])
        self.assertEqual(sorted(count["work"]), ["commits", "hours", "lines_added", "months", "since"])
        for month, files in count["work"]["months"]:
            self.assertRegex(month, r"^\d{4}-\d{2}$")
            self.assertLessEqual(set(files), {"TypeScript", "C#", "HTML", "SCSS", "Other"})
        for cell in count["work"]["hours"]:
            self.assertTrue(all(isinstance(n, int) for n in cell) and len(cell) == 3)


if __name__ == "__main__":
    unittest.main()
