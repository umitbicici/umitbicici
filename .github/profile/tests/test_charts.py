import os
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cards  # noqa: E402
import charts  # noqa: E402

SVG = "{http://www.w3.org/2000/svg}"


def data(months=(), hours=()):
    return {"commits": 9, "repositories": 2, "active_days": 3,
            "work": {"since": months[0][0] if months else None, "commits": 9, "lines_added": 10,
                     "months": [list(m) for m in months], "hours": [list(h) for h in hours]}}


MONTHS = [("2025-11", {"C#": 4}), ("2025-12", {}), ("2026-01", {"C#": 2, "TypeScript": 2, "Other": 1})]
HOURS = [(1, 10, 5), (3, 10, 3), (5, 17, 1)]


def fills(svg, tag):
    return [e.get("fill") for e in ET.fromstring(svg).findall(f"{SVG}{tag}")]


def label(svg):
    return ET.fromstring(svg).get("aria-label")


class TicksTest(unittest.TestCase):
    def test_round_steps_below_the_peak(self):
        self.assertEqual(charts.ticks(1745), [500, 1000, 1500])
        self.assertEqual(charts.ticks(90), [25, 50, 75])
        self.assertEqual(charts.ticks(1000), [250, 500, 750, 1000])

    def test_small_peaks_count_in_ones(self):
        self.assertEqual(charts.ticks(3), [1, 2, 3])
        self.assertEqual(charts.ticks(1), [1])

    def test_nothing_to_measure_has_no_ticks(self):
        self.assertEqual(charts.ticks(0), [])


class LevelTest(unittest.TestCase):
    def test_no_commits_is_level_zero(self):
        self.assertEqual(charts.level(0, 195), 0)
        self.assertEqual(charts.level(0, 0), 0)

    def test_the_peak_is_the_top_level(self):
        self.assertEqual(charts.level(195, 195), 5)

    def test_levels_follow_the_share_of_the_peak(self):
        self.assertEqual([charts.level(n, 195) for n in (15, 54, 93, 138, 162)], [1, 2, 3, 4, 5])

    def test_a_single_commit_is_visible(self):
        self.assertEqual(charts.level(1, 195), 1)


class LanguagesTest(unittest.TestCase):
    def test_is_a_well_formed_card_in_both_themes(self):
        for theme in ("dark", "light"):
            svg = charts.languages(theme, data(MONTHS))
            self.assertEqual(ET.fromstring(svg).get("width"), "846")
            self.assertNotIn("<text", svg)

    def test_every_month_with_commits_gets_one_column_with_a_rounded_top(self):
        self.assertEqual(len(fills(charts.languages("dark", data(MONTHS)), "path")), 2)

    def test_a_month_without_commits_leaves_its_slot_empty(self):
        with_gap = charts.languages("dark", data(MONTHS))
        without = charts.languages("dark", data([MONTHS[0], MONTHS[2]]))
        self.assertEqual(len(fills(with_gap, "path")), len(fills(without, "path")))
        self.assertEqual(ET.fromstring(with_gap).get("height"), ET.fromstring(without).get("height"))

    def test_each_language_keeps_its_colour(self):
        theme = cards.THEMES["dark"]
        only_csharp = charts.languages("dark", data([("2026-01", {"C#": 3})]))
        self.assertIn(theme["aqua"], fills(only_csharp, "path"))
        self.assertNotIn(theme["blue"], fills(only_csharp, "path") + fills(only_csharp, "rect"))

    def test_says_the_share_of_each_language(self):
        said = label(charts.languages("dark", data(MONTHS)))
        self.assertIn("C# 67%", said)
        self.assertIn("TypeScript 22%", said)
        self.assertIn("Other 11%", said)
        self.assertNotIn("HTML", said)

    def test_no_bar_is_taller_than_the_plot(self):
        tall = data([("2026-01", {"C#": 1}), ("2026-02", {"C#": 100000})])
        small = data([("2026-01", {"C#": 1}), ("2026-02", {"C#": 2})])
        self.assertEqual(ET.fromstring(charts.languages("dark", tall)).get("height"),
                         ET.fromstring(charts.languages("dark", small)).get("height"))

    def test_nothing_counted_is_still_a_card(self):
        svg = charts.languages("light", data())
        self.assertIn("Nothing counted yet", label(svg))
        self.assertEqual(fills(svg, "path"), [])

    def test_names_no_month_of_this_year_as_current(self):
        said = label(charts.languages("dark", data(MONTHS)))
        for word in ("today", "this month", "so far", "latest"):
            self.assertNotIn(word, said)


class HoursTest(unittest.TestCase):
    def test_is_a_well_formed_card_in_both_themes(self):
        for theme in ("dark", "light"):
            svg = charts.hours(theme, data(hours=HOURS))
            self.assertEqual(ET.fromstring(svg).get("width"), "846")
            self.assertNotIn("<text", svg)

    def test_one_coloured_cell_per_hour_with_commits(self):
        theme = cards.THEMES["dark"]
        scale = {theme[f"s{i}"] for i in range(1, 6)}
        cells = [f for f in fills(charts.hours("dark", data(hours=HOURS)), "rect") if f in scale]
        self.assertEqual(len(cells), 3 + 5)            # the three hours, and the five swatches of the scale

    def test_the_busiest_hour_takes_the_top_of_the_scale(self):
        theme = cards.THEMES["dark"]
        svg = charts.hours("dark", data(hours=[(1, 10, 50)]))
        self.assertEqual(fills(svg, "rect").count(theme["s5"]), 2)   # the cell and its swatch

    def test_says_when_the_peak_is(self):
        self.assertIn("The peak is Monday at 10:00", label(charts.hours("dark", data(hours=HOURS))))

    def test_draws_all_seven_days_and_all_hours(self):
        root = ET.fromstring(charts.hours("dark", data(hours=[(7, 0, 1), (1, 23, 1)])))
        self.assertEqual(len([r for r in root.findall(f"{SVG}rect") if r.get("rx") == "4"]), 7 * 24)

    def test_nothing_counted_is_still_a_card(self):
        self.assertIn("Nothing counted yet", label(charts.hours("light", data())))


if __name__ == "__main__":
    unittest.main()
