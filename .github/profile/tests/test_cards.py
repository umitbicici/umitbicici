import datetime as dt
import os
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cards  # noqa: E402
from github import Commit  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"
TODAY = dt.date(2026, 12, 2)


def month(counts):
    """Thirty days ending TODAY with the given counts (padded with zeros at the start)."""
    counts = [0] * (30 - len(counts)) + list(counts)
    return [(TODAY - dt.timedelta(days=29 - i), n) for i, n in enumerate(counts)]


COMMITS = [
    Commit(dt.date(2026, 11, 23), "A job carries arguments its handler reads"),
    Commit(dt.date(2026, 11, 20), "Search the actions log and count it on request"),
]
MONTH = month([0, 2, 7, 10, 4, 0, 1, 3, 12, 2, 8, 0, 0, 5, 9, 3, 6, 0, 4, 2, 1, 0, 0, 2, 9, 6, 3, 0, 5, 7])


class AgoTest(unittest.TestCase):
    def ago(self, days):
        return cards.ago(TODAY - dt.timedelta(days=days), TODAY)

    def test_today_and_yesterday(self):
        self.assertEqual(self.ago(0), "today")
        self.assertEqual(self.ago(1), "yesterday")

    def test_days_up_to_thirteen(self):
        self.assertEqual(self.ago(2), "2 days ago")
        self.assertEqual(self.ago(13), "13 days ago")

    def test_weeks_from_fourteen_days(self):
        self.assertEqual(self.ago(14), "2 weeks ago")
        self.assertEqual(self.ago(59), "8 weeks ago")

    def test_months_from_sixty_days(self):
        self.assertEqual(self.ago(60), "2 months ago")


class CopyTest(unittest.TestCase):
    def test_days_title_counts_the_month(self):
        self.assertEqual(cards.days_title(MONTH), "111 contributions in the last 30 days")

    def test_days_title_for_one(self):
        self.assertEqual(cards.days_title(month([1])), "1 contribution in the last 30 days")

    def test_days_title_for_none(self):
        self.assertEqual(cards.days_title(month([])), "No contributions in the last 30 days")

    def test_days_sub_says_how_many_days_were_active(self):
        self.assertEqual(cards.days_sub(MONTH, False), "Active on 22 of 30 days.")

    def test_days_sub_says_when_private_work_is_included(self):
        self.assertEqual(cards.days_sub(MONTH, True), "Active on 22 of 30 days, private repositories included.")

    def test_days_sub_is_empty_for_an_empty_month(self):
        self.assertEqual(cards.days_sub(month([]), True), "")

    def test_synclane_sub_counts_commits_and_dates_the_latest(self):
        self.assertEqual(cards.synclane_sub(COMMITS, TODAY), "2 commits so far, the latest 9 days ago.")

    def test_synclane_sub_for_one_commit(self):
        self.assertEqual(cards.synclane_sub(COMMITS[:1], TODAY), "1 commit so far, the latest 9 days ago.")

    def test_synclane_sub_without_commits(self):
        self.assertEqual(cards.synclane_sub([], TODAY), "Nothing here yet.")


class CardTest(unittest.TestCase):
    def every(self):
        for theme in ("dark", "light"):
            yield cards.hero(theme)
            yield cards.synclane(theme, COMMITS, TODAY)
            yield cards.days(theme, MONTH, True)
            yield cards.tools(theme)

    def test_every_card_is_a_well_formed_846_wide_svg_without_text_elements(self):
        for svg in self.every():
            root = ET.fromstring(svg)
            self.assertEqual(root.get("width"), "846")
            self.assertNotIn("<text", svg)
            self.assertGreater(int(root.get("height")), 40)

    def test_dark_and_light_differ(self):
        self.assertNotEqual(cards.tools("dark"), cards.tools("light"))
        self.assertIn(cards.THEMES["light"]["ink"], cards.tools("light"))

    def test_days_draws_one_bar_per_active_day(self):
        root = ET.fromstring(cards.days("dark", MONTH, False))
        self.assertEqual(len(root.findall(f"{SVG}path")), 22)

    def test_days_draws_no_bar_for_an_empty_month(self):
        root = ET.fromstring(cards.days("dark", month([]), False))
        self.assertEqual(len(root.findall(f"{SVG}path")), 0)

    def test_no_bar_is_taller_than_the_plot(self):
        tall = month([500] + [1] * 29)
        root = ET.fromstring(cards.days("dark", tall, False))
        self.assertEqual(len(root.findall(f"{SVG}path")), 30)
        self.assertLessEqual(int(root.get("height")), 260)

    def test_a_label_near_an_edge_is_moved_inside_the_card(self):
        self.assertEqual(cards.label_x(14, 40), 0)
        self.assertEqual(cards.label_x(832, 40), 806)
        self.assertEqual(cards.label_x(400, 40), 380)

    def test_a_monday_on_the_first_or_last_day_keeps_its_date_inside_the_card(self):
        for today in (dt.date(2026, 12, 1), dt.date(2026, 11, 30)):      # window starts, then ends, on a Monday
            window = [(today - dt.timedelta(days=29 - i), 1000) for i in range(30)]
            for g in ET.fromstring(cards.days("dark", window, False)).findall(f"{SVG}g"):
                self.assertGreaterEqual(float(g.get("transform").split("translate(")[1].split()[0]), 0)

    def test_synclane_shows_at_most_five_commits(self):
        many = [Commit(dt.date(2026, 11, 1 + i), f"Commit number {i}") for i in range(12)]
        five = cards.synclane("dark", many[:5], TODAY)
        self.assertEqual(ET.fromstring(cards.synclane("dark", many, TODAY)).get("height"), ET.fromstring(five).get("height"))

    def test_synclane_without_commits_is_still_a_card(self):
        root = ET.fromstring(cards.synclane("dark", [], TODAY))
        self.assertIn("Nothing here yet.", root.get("aria-label"))

    def test_a_very_long_subject_stays_inside_the_card(self):
        long = [Commit(dt.date(2026, 11, 23), "word " * 80)]
        short = [Commit(dt.date(2026, 11, 23), "word")]
        self.assertEqual(ET.fromstring(cards.synclane("dark", long, TODAY)).get("height"),
                         ET.fromstring(cards.synclane("dark", short, TODAY)).get("height"))
        for g in ET.fromstring(cards.synclane("dark", long, TODAY)).findall(f"{SVG}g"):
            scale = float(g.get("transform").split("scale(")[1].split()[0])
            x0 = float(g.get("transform").split("translate(")[1].split()[0])
            last = g.findall(f"{SVG}use")[-1]
            self.assertLess(x0 + float(last.get("x")) * scale, 846)

    def test_markup_and_emoji_in_a_subject_do_not_break_the_card(self):
        odd = [Commit(dt.date(2026, 11, 23), 'Fix <T> & "quotes" 🚀 日本語 in jobs')]
        root = ET.fromstring(cards.synclane("light", odd, TODAY))
        self.assertEqual(root.get("width"), "846")


if __name__ == "__main__":
    unittest.main()
