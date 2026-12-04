import datetime as dt
import os
import sys
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cards  # noqa: E402
import settings  # noqa: E402
from github import Commit  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"
COMMITS = [
    Commit(dt.date(2026, 11, 23), "A job carries arguments its handler reads"),
    Commit(dt.date(2026, 11, 20), "Search the actions log and count it on request"),
]
DATA = {"commits": 5549, "repositories": 69, "active_days": 629,
        "work": {"since": "2024-05", "commits": 5217, "lines_added": 477259, "months": [], "hours": []}}
EMPTY = {"commits": 0, "repositories": 0, "active_days": 0,
         "work": {"since": None, "commits": 0, "lines_added": 0, "months": [], "hours": []}}


def height(svg):
    return int(ET.fromstring(svg).get("height"))


def label(svg):
    return ET.fromstring(svg).get("aria-label")


def right_edges(svg):
    """Where the last glyph of every line of text starts, to check that nothing leaves the card."""
    for g in ET.fromstring(svg).findall(f"{SVG}g"):
        scale = float(g.get("transform").split("scale(")[1].split()[0])
        x0 = float(g.get("transform").split("translate(")[1].split()[0])
        yield x0 + float(g.findall(f"{SVG}use")[-1].get("x")) * scale


class CompactTest(unittest.TestCase):
    def test_small_numbers_are_written_out(self):
        self.assertEqual(cards.compact(0), "0")
        self.assertEqual(cards.compact(999), "999")
        self.assertEqual(cards.compact(5549), "5,549")

    def test_tens_of_thousands_keep_one_decimal(self):
        self.assertEqual(cards.compact(21895), "21.9k")
        self.assertEqual(cards.compact(20000), "20k")

    def test_hundreds_of_thousands_are_whole(self):
        self.assertEqual(cards.compact(477259), "477k")

    def test_millions(self):
        self.assertEqual(cards.compact(1200000), "1.2M")


class FlowTest(unittest.TestCase):
    def test_items_that_fit_stay_on_one_line(self):
        self.assertEqual(cards.flow(["C#", ".NET"], 15, 500, 400), ["C#  ·  .NET"])

    def test_a_line_breaks_between_items_and_never_ends_with_the_separator(self):
        lines = cards.flow(["PostgreSQL", "SQL Server", "MongoDB", "Redis"], 15, 500, 200)
        self.assertGreater(len(lines), 1)
        self.assertEqual("  ·  ".join(lines), "PostgreSQL  ·  SQL Server  ·  MongoDB  ·  Redis")

    def test_no_items_no_lines(self):
        self.assertEqual(cards.flow([], 15, 500, 200), [])


class CardTest(unittest.TestCase):
    def every(self):
        for theme in ("dark", "light"):
            yield cards.hero(theme)
            yield cards.numbers(theme, DATA)
            yield cards.opensource(theme, COMMITS)
            yield cards.stack(theme)

    def test_every_card_is_a_well_formed_846_wide_svg_without_text_elements(self):
        for svg in self.every():
            root = ET.fromstring(svg)
            self.assertEqual(root.get("width"), "846")
            self.assertNotIn("<text", svg)
            self.assertGreater(int(root.get("height")), 40)

    def test_nothing_is_drawn_outside_the_card(self):
        for svg in self.every():
            for edge in right_edges(svg):
                self.assertLess(edge, 846)

    def test_dark_and_light_differ(self):
        self.assertNotEqual(cards.stack("dark"), cards.stack("light"))
        self.assertIn(cards.THEMES["light"]["ink"], cards.stack("light"))

    def test_no_card_uses_the_old_orange(self):
        for svg in self.every():
            self.assertNotIn("#EB6A22", svg)
            self.assertNotIn("#D4571A", svg)


class NumbersTest(unittest.TestCase):
    def test_says_the_totals(self):
        said = label(cards.numbers("dark", DATA))
        self.assertIn("5,549 commits, at work and on my own projects", said)
        self.assertIn("629 active days", said)
        self.assertIn("69 repositories", said)
        self.assertIn("477k lines added at work", said)

    def test_says_nothing_about_a_date(self):
        said = label(cards.numbers("dark", DATA))
        for word in ("today", "week", "2024", "2026", "since"):
            self.assertNotIn(word, said)

    def test_an_empty_count_is_still_a_card(self):
        self.assertIn("0 commits", label(cards.numbers("light", EMPTY)))

    def test_a_very_large_count_stays_inside_the_card(self):
        huge = dict(DATA, commits=123456789, active_days=99999, repositories=9999)
        for edge in right_edges(cards.numbers("dark", huge)):
            self.assertLess(edge, 846)


class OpenSourceTest(unittest.TestCase):
    def test_names_the_project_and_what_it_is(self):
        said = label(cards.opensource("dark", COMMITS))
        self.assertIn("Open source: SyncLane", said)
        self.assertIn(settings.REPO_ABOUT, said)
        self.assertIn("A job carries arguments its handler reads", said)

    def test_shows_no_dates(self):
        said = label(cards.opensource("dark", COMMITS))
        for word in ("Nov", "2026", "ago", "latest"):
            self.assertNotIn(word, said)

    def test_shows_at_most_five_subjects(self):
        many = [Commit(dt.date(2026, 11, 1 + i), f"Commit number {i}") for i in range(12)]
        self.assertEqual(height(cards.opensource("dark", many)), height(cards.opensource("dark", many[:5])))
        self.assertNotIn("Commit number 5", label(cards.opensource("dark", many)))

    def test_without_commits_it_is_still_a_card(self):
        self.assertIn("Open source: SyncLane", label(cards.opensource("dark", [])))

    def test_a_very_long_subject_stays_inside_the_card(self):
        long = [Commit(dt.date(2026, 11, 23), "word " * 80)]
        short = [Commit(dt.date(2026, 11, 23), "word")]
        self.assertEqual(height(cards.opensource("dark", long)), height(cards.opensource("dark", short)))
        for edge in right_edges(cards.opensource("dark", long)):
            self.assertLess(edge, 846)

    def test_markup_and_emoji_in_a_subject_do_not_break_the_card(self):
        odd = [Commit(dt.date(2026, 11, 23), 'Fix <T> & "quotes" 🚀 日本語 in jobs')]
        self.assertEqual(ET.fromstring(cards.opensource("light", odd)).get("width"), "846")


class StackTest(unittest.TestCase):
    def test_says_every_layer_with_its_tools(self):
        said = label(cards.stack("dark"))
        for name, about, tools in settings.STACK:
            self.assertIn(name, said)
            self.assertIn(tools[0], said)
            self.assertIn(tools[-1], said)

    def test_a_layer_with_many_tools_makes_the_card_taller_instead_of_wider(self):
        long = [("Backend", "Services", [f"Tool number {i}" for i in range(40)])]
        with mock.patch.object(settings, "STACK", long):
            tall = cards.stack("dark")
        with mock.patch.object(settings, "STACK", [("Backend", "Services", ["C#"])]):
            short = cards.stack("dark")
        self.assertGreater(height(tall), height(short) + 100)
        for edge in right_edges(tall):
            self.assertLess(edge, 846)


if __name__ == "__main__":
    unittest.main()
