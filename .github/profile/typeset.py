"""Text as outlines, and the small SVG canvas the cards are drawn on.

An SVG shown through an <img> cannot load a web font, so text set with <text> falls back to whatever the reader's
system has. Here HarfBuzz shapes every string with the bundled font and the glyph outlines go into the file: each
distinct glyph once in <defs>, placed with <use>. The cards then look the same everywhere.
"""

import os
from functools import lru_cache
from xml.sax.saxutils import escape, quoteattr

import uharfbuzz as hb

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "BricolageGrotesque[opsz,wdth,wght].ttf")
ELLIPSIS = "…"


def _n(value: float) -> str:
    """A number as short as SVG allows."""
    return f"{value:.2f}".rstrip("0").rstrip(".")


@lru_cache(maxsize=None)
def _face() -> hb.Face:
    with open(FONT, "rb") as f:
        return hb.Face(f.read())


@lru_cache(maxsize=None)
def _font(weight: int, opsz: int) -> hb.Font:
    font = hb.Font(_face())
    font.set_variations({"wght": weight, "opsz": opsz, "wdth": 100})
    return font


def _opsz(size: float) -> int:
    """The optical size the font should draw at for this type size."""
    return int(max(12, min(96, round(size))))


def _shape(text: str, size: float, weight: int):
    """Glyph ids and advances, in font units, for one line of text."""
    font = _font(weight, _opsz(size))
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    return font, [(i.codepoint, p.x_advance, p.x_offset, p.y_offset) for i, p in zip(buf.glyph_infos, buf.glyph_positions)]


def measure(text: str, size: float, weight: int) -> float:
    """How wide the text is at this size and weight, in pixels."""
    if not text:
        return 0
    _, glyphs = _shape(text, size, weight)
    return sum(g[1] for g in glyphs) * size / _face().upem


def clean(text: str) -> str:
    """The text without the characters the font cannot draw, so no empty boxes reach a card."""
    font = _font(400, 14)
    kept = "".join(c if c.isspace() or font.get_nominal_glyph(ord(c)) else " " for c in text)
    return " ".join(kept.split())


def fit(text: str, size: float, weight: int, max_width: float) -> str:
    """The text, cut with an ellipsis if it is wider than max_width."""
    if measure(text, size, weight) <= max_width:
        return text
    cut = text
    while cut and measure(cut.rstrip(" ,.;:") + ELLIPSIS, size, weight) > max_width:
        cut = cut[:-1]
    return cut.rstrip(" ,.;:") + ELLIPSIS


def wrap(text: str, size: float, weight: int, max_width: float) -> list[str]:
    """The text broken into lines no wider than max_width, at word boundaries."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and measure(trial, size, weight) > max_width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


class _PathPen:
    """Collects a glyph outline as SVG path data, in whole font units (1000 to the em is fine enough)."""

    def __init__(self):
        self.d = []

    def moveTo(self, p):
        self.d.append(f"M{round(p[0])} {round(p[1])}")

    def lineTo(self, p):
        self.d.append(f"L{round(p[0])} {round(p[1])}")

    def qCurveTo(self, c, p):
        self.d.append(f"Q{round(c[0])} {round(c[1])} {round(p[0])} {round(p[1])}")

    def curveTo(self, c1, c2, p):
        self.d.append(f"C{round(c1[0])} {round(c1[1])} {round(c2[0])} {round(c2[1])} {round(p[0])} {round(p[1])}")

    def closePath(self):
        self.d.append("Z")

    def endPath(self):
        pass


class Canvas:
    """One card: shapes and outlined text in the theme's colours. Colour arguments are keys of the theme."""

    def __init__(self, width: int, theme: dict):
        self.width = width
        self.theme = theme
        self.defs = {}
        self.body = []

    def text(self, x: float, y: float, text: str, size: float, weight: int, color: str, anchor: str = "start") -> float:
        """Draws one line with its baseline at y and returns its width. anchor is start, middle or end."""
        if not text:
            return 0
        font, glyphs = _shape(text, size, weight)
        scale = size / _face().upem
        width = sum(g[1] for g in glyphs) * scale
        x -= {"start": 0, "middle": width / 2, "end": width}[anchor]
        uses, pen_x = [], 0
        for gid, advance, dx, dy in glyphs:
            key = f"g{weight}-{_opsz(size)}-{gid}"
            if key not in self.defs:
                pen = _PathPen()
                font.draw_glyph_with_pen(gid, pen)
                self.defs[key] = "".join(pen.d)
            if self.defs[key]:
                uses.append(f'<use href="#{key}" x="{_n(pen_x + dx)}" y="{_n(dy)}"/>')
            pen_x += advance
        self.body.append(
            f'<g transform="translate({_n(x)} {_n(y)}) scale({scale:.5f} -{scale:.5f})" fill="{self.theme[color]}">'
            + "".join(uses) + "</g>")
        return width

    def rect(self, x: float, y: float, w: float, h: float, color: str, radius: float = 0, opacity: float = 1):
        extra = (f' rx="{_n(radius)}"' if radius else "") + (f' opacity="{_n(opacity)}"' if opacity != 1 else "")
        self.body.append(f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" fill="{self.theme[color]}"{extra}/>')

    def outline(self, x: float, y: float, w: float, h: float, color: str, radius: float = 0, opacity: float = 1):
        """A rectangle drawn as a hairline, with nothing inside."""
        self.body.append(f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" rx="{_n(radius)}" fill="none" '
                         f'stroke="{self.theme[color]}" stroke-opacity="{_n(opacity)}"/>')

    def bar(self, x: float, y: float, w: float, h: float, color: str):
        """A column with its top at y: rounded at the data end, square where it stands on the baseline."""
        r = min(4, h, w / 2)
        self.body.append(
            f'<path d="M{_n(x)} {_n(y + h)}V{_n(y + r)}Q{_n(x)} {_n(y)} {_n(x + r)} {_n(y)}H{_n(x + w - r)}'
            f'Q{_n(x + w)} {_n(y)} {_n(x + w)} {_n(y + r)}V{_n(y + h)}Z" fill="{self.theme[color]}"/>')

    def svg(self, height: int, label: str) -> str:
        defs = "".join(f'<path id="{key}" d="{d}"/>' for key, d in self.defs.items() if d)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{height}" '
                f'viewBox="0 0 {self.width} {height}" role="img" aria-label={quoteattr(label)}>'
                f"<title>{escape(label)}</title><defs>{defs}</defs>{''.join(self.body)}</svg>\n")
