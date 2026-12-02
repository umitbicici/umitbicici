"""The four cards of the profile, each as an SVG string for the dark or the light theme.

Every card is 846 wide (the width of a README on GitHub) with a transparent background, so it sits on the page
like the text around it.
"""

import datetime as dt

import settings
from typeset import Canvas, clean, fit, measure, wrap

WIDTH = 846
THEMES = {
    "dark": {"ink": "#F0F3F6", "muted": "#9BA4AE", "bar": "#EB6A22", "rule": "#8B949E"},
    "light": {"ink": "#1F2328", "muted": "#59636E", "bar": "#D4571A", "rule": "#8B949E"},
}
RULE = 0.3          # opacity of the hairlines between rows
ROW = 44            # height of a list row
PLOT = 124          # height of the tallest bar


def ago(day: dt.date, today: dt.date) -> str:
    days = (today - day).days
    if days <= 0:
        return "today"
    if days == 1:
        return "yesterday"
    if days < 14:
        return f"{days} days ago"
    if days < 60:
        return f"{round(days / 7)} weeks ago"
    return f"{round(days / 30)} months ago"


def label_x(cx: float, width: float) -> float:
    """Where a label centred on cx starts, moved in from the edge if it would leave the card."""
    return min(max(cx - width / 2, 0), WIDTH - width)


def _count(n: int, noun: str) -> str:
    return f"{n:,} {noun}" + ("" if n == 1 else "s")


def days_title(days: list) -> str:
    total = sum(n for _, n in days)
    return f"{_count(total, 'contribution') if total else 'No contributions'} in the last 30 days"


def days_sub(days: list, private: bool) -> str:
    active = sum(1 for _, n in days if n)
    if not active:
        return ""
    return f"Active on {active} of {len(days)} days{', private repositories included' if private else ''}."


def synclane_sub(commits: list, today: dt.date) -> str:
    if not commits:
        return "Nothing here yet."
    return f"{_count(len(commits), 'commit')} so far, the latest {ago(commits[0].day, today)}."


def _head(canvas: Canvas, title: str, sub: str) -> int:
    """The title and the line under it; returns the y where the card's content starts."""
    canvas.text(0, 28, title, 26, 800, "ink")
    if not sub:
        return 50
    canvas.text(0, 54, sub, 15, 400, "muted")
    return 76


def _rows(canvas: Canvas, top: int, rows: list, left: int) -> int:
    """A list with hairlines: a short muted or bold cell at the left, the main text from `left`. Returns its bottom."""
    for i, (label, label_weight, label_color, value, value_weight, value_color) in enumerate(rows):
        y = top + i * ROW
        canvas.rect(0, y, WIDTH, 1, "rule", opacity=RULE)
        canvas.text(0, y + 28, label, 16, label_weight, label_color)
        canvas.text(left, y + 28, fit(value, 16, value_weight, WIDTH - left), 16, value_weight, value_color)
    bottom = top + len(rows) * ROW
    canvas.rect(0, bottom, WIDTH, 1, "rule", opacity=RULE)
    return bottom + 1


def hero(theme: str) -> str:
    canvas = Canvas(WIDTH, THEMES[theme])
    lines = wrap(settings.STATEMENT, 44, 800, WIDTH)
    for i, line in enumerate(lines):
        canvas.text(0, 42 + i * 48, line, 44, 800, "ink")
    return canvas.svg(len(lines) * 48 + 8, settings.STATEMENT)


def synclane(theme: str, commits: list, today: dt.date) -> str:
    canvas = Canvas(WIDTH, THEMES[theme])
    title, sub = f"Lately in {settings.REPO_NAME}", synclane_sub(commits, today)
    top = _head(canvas, title, sub)
    shown = commits[:settings.COMMITS_SHOWN]
    rows = [(f"{c.day:%b} {c.day.day}", 400, "muted", clean(c.subject), 500, "ink") for c in shown]
    height = _rows(canvas, top, rows, 92) if rows else top - 8
    return canvas.svg(height, f"{title}. {sub} " + " ".join(f"{c.day:%b} {c.day.day}: {c.subject}." for c in shown))


def days(theme: str, days: list, private: bool) -> str:
    canvas = Canvas(WIDTH, THEMES[theme])
    title, sub = days_title(days), days_sub(days, private)
    top = _head(canvas, title, sub) + 22            # room for the number above the tallest bar
    base = top + PLOT
    slot = WIDTH / len(days)
    peak = max(n for _, n in days)
    labelled = False
    for i, (day, n) in enumerate(days):
        cx = i * slot + slot / 2
        if n:
            height = max(4, n / peak * PLOT)
            canvas.bar(cx - 8, base - height, 16, height, "bar")
            if n == peak and not labelled:
                canvas.text(label_x(cx, measure(f"{n:,}", 13, 700)), base - height - 7, f"{n:,}", 13, 700, "ink")
                labelled = True
        if day.weekday() == 0:
            tick = f"{day:%b} {day.day}"
            canvas.text(label_x(cx, measure(tick, 13, 400)), base + 22, tick, 13, 400, "muted")
    canvas.rect(0, base, WIDTH, 1, "rule", opacity=0.6)
    return canvas.svg(base + 30, f"{title}. {sub}".strip())


def tools(theme: str) -> str:
    canvas = Canvas(WIDTH, THEMES[theme])
    title = "What I build with"
    top = _head(canvas, title, "")
    rows = [(area, 700, "ink", used, 400, "muted") for area, used in settings.TOOLS]
    height = _rows(canvas, top, rows, 190)
    return canvas.svg(height, f"{title}. " + " ".join(f"{area}: {used}." for area, used in settings.TOOLS))
