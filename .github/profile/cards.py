"""The cards of the profile that are words and figures, each as an SVG string for the dark or the light theme.

Every card is 846 wide (the width of a README on GitHub) with a transparent background, so it sits on the page
like the text around it. The two charts are in charts.py.
"""

import settings
from typeset import Canvas, clean, fit, measure, wrap

WIDTH = 846
# Text is ink or muted. Blue marks what is mine on a card; the four hues and the grey tell the languages apart, in
# an order checked for colour-blind readers on both backgrounds; s1 to s5 run from few to many.
THEMES = {
    "dark": {"ink": "#F0F3F6", "muted": "#9BA4AE", "rule": "#8B949E",
             "blue": "#338ced", "aqua": "#00a888", "violet": "#9887ef", "magenta": "#e24d8b", "other": "#6E7681",
             "s1": "#0e3d7e", "s2": "#1757ac", "s3": "#2370cd", "s4": "#338ced", "s5": "#84b9f3"},
    "light": {"ink": "#1F2328", "muted": "#59636E", "rule": "#8B949E",
              "blue": "#257de0", "aqua": "#00b894", "violet": "#6a4ce2", "magenta": "#ee7fac", "other": "#8c959f",
              "s1": "#84b9f3", "s2": "#519ced", "s3": "#257de0", "s4": "#1b64be", "s5": "#0f4a96"},
}
RULE = 0.3          # opacity of the hairlines between rows
ROW = 44            # height of a list row
SEPARATOR = "  ·  "
TILES_FROM = 348    # where the three smaller figures start, to the right of the big one
LAYER_TOOLS = 300   # where the tools of a layer start, to the right of its name


def compact(n: int) -> str:
    """A count short enough for a tile: 5,549, 21.9k, 477k, 1.2M."""
    if n < 10_000:
        return f"{n:,}"
    if n < 100_000:
        return f"{n / 1000:.1f}".rstrip("0").rstrip(".") + "k"
    if n < 1_000_000:
        return f"{round(n / 1000)}k"
    return f"{n / 1_000_000:.1f}".rstrip("0").rstrip(".") + "M"


def flow(items: list, size: float, weight: int, max_width: float) -> list:
    """The items joined with a dot between them, broken into lines no wider than max_width, never inside an item."""
    lines, line = [], ""
    for item in items:
        trial = f"{line}{SEPARATOR}{item}" if line else item
        if line and measure(trial, size, weight) > max_width:
            lines.append(line)
            line = item
        else:
            line = trial
    return lines + [line] if line else lines


def label_x(cx: float, width: float) -> float:
    """Where a label centred on cx starts, moved in from the edge if it would leave the card."""
    return min(max(cx - width / 2, 0), WIDTH - width)


def _head(canvas: Canvas, title: str, sub: str) -> int:
    """The title and the line under it; returns the y where the card's content starts."""
    canvas.text(0, 28, title, 26, 800, "ink")
    if not sub:
        return 50
    canvas.text(0, 54, sub, 15, 400, "muted")
    return 76


def _panel(canvas: Canvas, x: float, y: float, w: float, h: float):
    """A faintly filled box with a hairline around it."""
    canvas.rect(x, y, w, h, "ink", radius=10, opacity=0.04)
    canvas.outline(x, y, w, h, "rule", radius=10, opacity=0.35)


def hero(theme: str) -> str:
    canvas = Canvas(WIDTH, THEMES[theme])
    lines = wrap(settings.STATEMENT, 44, 800, WIDTH)
    for i, line in enumerate(lines):
        canvas.text(0, 42 + i * 48, line, 44, 800, "ink")
    return canvas.svg(len(lines) * 48 + 8, settings.STATEMENT)


def numbers(theme: str, data: dict) -> str:
    """The one big figure, and three smaller ones beside it."""
    canvas = Canvas(WIDTH, THEMES[theme])
    figure, size = f"{data['commits']:,}", 76
    while size > 32 and measure(figure, size, 800) > TILES_FROM - 36:
        size -= 4
    canvas.text(0, 62, figure, size, 800, "ink")
    canvas.text(0, 92, fit(settings.HEADLINE, 16, 400, TILES_FROM - 24), 16, 400, "muted")
    tiles = [(f"{data['active_days']:,}", "active days"), (f"{data['repositories']:,}", "repositories"),
             (compact(data["work"]["lines_added"]), "lines added at work")]
    column = (WIDTH - TILES_FROM) / len(tiles)
    for i, (value, what) in enumerate(tiles):
        x = TILES_FROM + i * column
        canvas.rect(x, 14, 1, 76, "rule", opacity=0.35)
        canvas.text(x + 22, 52, fit(value, 32, 800, column - 26), 32, 800, "ink")
        canvas.text(x + 22, 78, fit(what, 14, 400, column - 26), 14, 400, "muted")
    return canvas.svg(104, f"{figure} {settings.HEADLINE}. " + ", ".join(f"{value} {what}" for value, what in tiles) + ".")


def opensource(theme: str, commits: list) -> str:
    """The open-source project and the subjects of my latest commits in it, without their dates."""
    canvas = Canvas(WIDTH, THEMES[theme])
    shown = [clean(c.subject) for c in commits[:settings.COMMITS_SHOWN]]
    title = f"Open source: {settings.REPO_NAME}"
    sub = settings.REPO_ABOUT + (" Some of what I added to it." if shown else "")
    top = _head(canvas, title, sub)
    for i, subject in enumerate(shown):
        y = top + i * ROW
        canvas.rect(0, y, WIDTH, 1, "rule", opacity=RULE)
        canvas.rect(2, y + 19, 7, 7, "blue", radius=3.5)
        canvas.text(24, y + 28, fit(subject, 16, 500, WIDTH - 24), 16, 500, "ink")
    if not shown:
        return canvas.svg(top - 8, f"{title}. {sub}")
    bottom = top + len(shown) * ROW
    canvas.rect(0, bottom, WIDTH, 1, "rule", opacity=RULE)
    return canvas.svg(bottom + 1, f"{title}. {sub} " + " ".join(f"{subject}." for subject in shown))


def stack(theme: str) -> str:
    """What I build with, as layers from the screen down to the database."""
    canvas = Canvas(WIDTH, THEMES[theme])
    title, sub = "What I build with", "The stack from the screen down to the database, and what each layer is for."
    y = _head(canvas, title, sub) + 4
    room = WIDTH - LAYER_TOOLS - 20
    for name, about, tools in settings.STACK:
        lines = [fit(line, 15, 500, room) for line in flow(tools, 15, 500, room)]
        height = max(72, 30 + len(lines) * 24)
        _panel(canvas, 0, y, WIDTH, height)
        canvas.rect(0, y + 14, 3, height - 28, "blue", radius=1.5)
        canvas.text(22, y + height / 2 - 3, fit(name, 17, 700, LAYER_TOOLS - 40), 17, 700, "ink")
        canvas.text(22, y + height / 2 + 18, fit(about, 13, 400, LAYER_TOOLS - 40), 13, 400, "muted")
        first = y + height / 2 + 5 - (len(lines) - 1) * 12
        for i, line in enumerate(lines):
            canvas.text(LAYER_TOOLS, first + i * 24, line, 15, 500, "ink")
        y += height + 8
    return canvas.svg(int(y - 6), f"{title}. " + " ".join(f"{name}: {', '.join(tools)}." for name, _, tools in settings.STACK))
