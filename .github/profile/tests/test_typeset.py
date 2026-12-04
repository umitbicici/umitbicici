import os
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from typeset import Canvas, clean, fit, measure, wrap  # noqa: E402

THEME = {"ink": "#F0F3F6", "muted": "#9BA4AE", "bar": "#EB6A22", "rule": "#8B949E"}
SVG = "{http://www.w3.org/2000/svg}"


class MeasureTest(unittest.TestCase):
    def test_empty_text_has_no_width(self):
        self.assertEqual(measure("", 16, 400), 0)

    def test_bigger_type_is_wider(self):
        self.assertGreater(measure("SyncLane", 26, 400), measure("SyncLane", 16, 400))

    def test_heavier_type_is_wider(self):
        self.assertGreater(measure("SyncLane", 16, 800), measure("SyncLane", 16, 400))


class CleanTest(unittest.TestCase):
    def test_drops_characters_the_font_lacks(self):
        self.assertEqual(clean("ok 🚀 日本"), "ok")

    def test_keeps_turkish_letters(self):
        self.assertEqual(clean("Ümit Biçici ığşöİ"), "Ümit Biçici ığşöİ")


class FitTest(unittest.TestCase):
    def test_text_that_fits_is_unchanged(self):
        self.assertEqual(fit("Short", 16, 500, 400), "Short")

    def test_long_text_is_cut_with_an_ellipsis_inside_the_width(self):
        long = "A job enqueued again under its key replaces the one that is there " * 5
        cut = fit(long, 16, 500, 300)
        self.assertTrue(cut.endswith("…"))
        self.assertLessEqual(measure(cut, 16, 500), 300)
        self.assertGreater(len(cut), 10)


class WrapTest(unittest.TestCase):
    TEXT = "I build .NET backends and the apps that sit on top of them."

    def test_keeps_every_word_in_order(self):
        lines = wrap(self.TEXT, 44, 800, 600)
        self.assertGreater(len(lines), 1)
        self.assertEqual(" ".join(lines), self.TEXT)

    def test_no_line_is_wider_than_the_width(self):
        for line in wrap(self.TEXT, 44, 800, 600):
            self.assertLessEqual(measure(line, 44, 800), 600)


class CanvasTest(unittest.TestCase):
    def test_svg_is_well_formed_at_the_canvas_size(self):
        c = Canvas(846, THEME)
        c.text(0, 30, "Lately in SyncLane", 26, 800, "ink")
        root = ET.fromstring(c.svg(120, "Lately in SyncLane"))
        self.assertEqual(root.get("viewBox"), "0 0 846 120")
        self.assertEqual(root.get("width"), "846")

    def test_text_is_drawn_as_outlines_not_text_elements(self):
        c = Canvas(846, THEME)
        c.text(0, 30, "Outlines", 26, 800, "ink")
        out = c.svg(60, "x")
        self.assertNotIn("<text", out)
        self.assertGreater(len(ET.fromstring(out).findall(f".//{SVG}use")), 0)

    def test_a_repeated_glyph_is_defined_once(self):
        c = Canvas(846, THEME)
        c.text(0, 30, "aa", 16, 400, "ink")
        root = ET.fromstring(c.svg(60, "x"))
        self.assertEqual(len(root.findall(f"{SVG}defs/{SVG}path")), 1)
        self.assertEqual(len(root.findall(f".//{SVG}use")), 2)

    def test_text_returns_its_width_and_uses_the_theme_colour(self):
        c = Canvas(846, THEME)
        w = c.text(0, 30, "Width", 16, 400, "muted")
        self.assertAlmostEqual(w, measure("Width", 16, 400), places=3)
        self.assertIn("#9BA4AE", c.svg(60, "x"))

    def test_end_anchor_finishes_at_x(self):
        left, right = Canvas(846, THEME), Canvas(846, THEME)
        left.text(0, 30, "aa", 16, 400, "ink")
        right.text(846, 30, "aa", 16, 400, "ink", anchor="end")
        self.assertNotEqual(left.svg(60, "x"), right.svg(60, "x"))

    def test_label_with_markup_characters_still_parses(self):
        c = Canvas(846, THEME)
        root = ET.fromstring(c.svg(60, 'Fix <b> & "quotes"'))
        self.assertEqual(root.get("aria-label"), 'Fix <b> & "quotes"')

    def test_bar_and_rect_are_drawn(self):
        c = Canvas(846, THEME)
        c.rect(0, 10, 846, 1, "rule", opacity=0.3)
        c.bar(10, 20, 16, 40, "bar")
        root = ET.fromstring(c.svg(80, "x"))
        self.assertEqual(len(root.findall(f"{SVG}rect")), 1)
        self.assertIn("#EB6A22", ET.tostring(root, encoding="unicode"))

    def test_an_outline_is_a_rectangle_that_is_not_filled(self):
        canvas = Canvas(846, THEME)
        canvas.outline(0, 0, 100, 40, "rule", radius=10, opacity=0.35)
        rect = ET.fromstring(canvas.svg(40, "x")).find(f"{SVG}rect")
        self.assertEqual((rect.get("fill"), rect.get("stroke"), rect.get("rx")), ("none", THEME["rule"], "10"))
        self.assertEqual(rect.get("stroke-opacity"), "0.35")


if __name__ == "__main__":
    unittest.main()
