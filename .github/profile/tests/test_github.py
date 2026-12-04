import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from github import Commit, fetch_commits, parse_commits  # noqa: E402

NAMES = ("umit", "Ümit Biçici")


def item(message, date, login=None, name="someone", parents=1):
    return {
        "commit": {"author": {"name": name, "date": date}, "message": message},
        "author": {"login": login} if login else None,
        "parents": [{"sha": str(i)} for i in range(parents)],
    }


class ParseCommitsTest(unittest.TestCase):
    def test_matches_by_login(self):
        commits = parse_commits([item("One job can be read by its id", "2026-11-23T09:10:00Z", login="umitbicici")], "umitbicici", NAMES)
        self.assertEqual(commits, [Commit(dt.date(2026, 11, 23), "One job can be read by its id")])

    def test_matches_by_author_name_when_the_account_is_not_linked(self):
        commits = parse_commits([item("A job carries arguments", "2026-11-23T09:10:00Z", name="UMIT")], "umitbicici", NAMES)
        self.assertEqual([c.subject for c in commits], ["A job carries arguments"])

    def test_leaves_out_other_people(self):
        items = [item("Not his", "2026-11-23T09:10:00Z", login="ferhatblnk", name="Ferhat")]
        self.assertEqual(parse_commits(items, "umitbicici", NAMES), [])

    def test_leaves_out_merges(self):
        items = [item("Merge pull request #90", "2026-12-01T09:10:00Z", login="umitbicici", parents=2)]
        self.assertEqual(parse_commits(items, "umitbicici", NAMES), [])

    def test_subject_is_the_first_line_only(self):
        items = [item("Docs for job arguments\n\nLonger body here.\nMore.", "2026-11-23T09:10:00Z", login="umitbicici")]
        self.assertEqual(parse_commits(items, "umitbicici", NAMES)[0].subject, "Docs for job arguments")

    def test_newest_first(self):
        items = [item("old", "2026-11-20T09:00:00Z", login="umitbicici"), item("new", "2026-11-23T09:00:00Z", login="umitbicici")]
        self.assertEqual([c.subject for c in parse_commits(items, "umitbicici", NAMES)], ["new", "old"])


class FetchCommitsTest(unittest.TestCase):
    def test_falls_back_to_author_name_when_the_login_finds_nothing(self):
        asked = []

        def get(url, token):
            asked.append(url)
            if "author=" in url:
                return []
            if "page=1" in url:
                return [item("By name", "2026-11-23T09:00:00Z", name="umit"), item("Theirs", "2026-11-22T09:00:00Z", name="Ferhat")]
            return []

        commits = fetch_commits("synclane-dev/synclane", "umitbicici", NAMES, "t", get=get)
        self.assertEqual([c.subject for c in commits], ["By name"])
        self.assertTrue(any("author=umitbicici" in u for u in asked))

    def test_the_name_fallback_reads_past_the_first_few_hundred_commits(self):
        def get(url, token):
            if "author=" in url:
                return []
            page = int(url.split("page=")[-1])
            if page < 5:
                return [item("Theirs", "2026-12-01T09:00:00Z", name="Ferhat")] * 100
            return [item("His, further back", "2026-11-23T09:00:00Z", name="umit")] if page == 5 else []

        commits = fetch_commits("synclane-dev/synclane", "umitbicici", NAMES, "t", get=get)
        self.assertEqual([c.subject for c in commits], ["His, further back"])

    def test_uses_the_login_result_when_there_is_one(self):
        def get(url, token):
            if "author=" in url and "page=1" in url:
                return [item("By login", "2026-11-23T09:00:00Z", login="umitbicici")]
            return []

        commits = fetch_commits("synclane-dev/synclane", "umitbicici", NAMES, "t", get=get)
        self.assertEqual([c.subject for c in commits], ["By login"])


if __name__ == "__main__":
    unittest.main()
