"""The two charts of the profile, drawn from data/work.json: the languages of each month, and the hours of the week.

Both say how things are in general. Nothing on them is tied to today, so they read the same until the next count.
"""

import datetime as dt

from cards import THEMES, WIDTH, _head, label_x
from typeset import Canvas, measure

# In this order from the baseline up, and each language always in its own colour.
LANGUAGES = (("TypeScript", "blue"), ("C#", "aqua"), ("HTML", "violet"), ("SCSS", "magenta"), ("Other", "other"))
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
PLOT = 156          # height of the tallest column
LEFT = 52           # room for the numbers of the scale
NOTHING = "Nothing counted yet."


def ticks(peak: int) -> list:
    """Round values for the lines of the scale: three to five of them, none above the peak."""
    if peak <= 0:
        return []
    steps = [int(base * 10 ** power) for power in range(10) for base in (1, 2, 2.5, 5) if (base * 10 ** power).is_integer()]
    step = max((s for s in steps if peak / s >= 3), default=1)
    return list(range(step, peak + 1, step))


def level(n: int, peak: int) -> int:
    """How dark a cell is, 1 to 5, by its share of the busiest cell; 0 when it has nothing."""
    if n <= 0 or peak <= 0:
        return 0
    share = n / peak
    return 5 if share > 0.8 else 4 if share > 0.6 else 3 if share > 0.38 else 2 if share > 0.12 else 1


def languages(theme: str, data: dict) -> str:
    """One column a month, split by language."""
    canvas = Canvas(WIDTH, THEMES[theme])
    months = data["work"]["months"]
    totals = {name: sum(files.get(name, 0) for _, files in months) for name, _ in LANGUAGES}
    whole = sum(totals.values())
    title = "What I write, month by month"
    if not whole:
        return canvas.svg(_head(canvas, title, NOTHING) - 8, f"{title}. {NOTHING}")
    sub = "Files I changed in each language at work. Totals only, from private repositories."
    base = _head(canvas, title, sub) + 12 + PLOT
    peak = max(sum(files.get(name, 0) for name, _ in LANGUAGES) for _, files in months)

    for tick in ticks(peak) + [0]:
        y = base - tick / peak * PLOT
        if tick:
            canvas.rect(LEFT, y, WIDTH - LEFT, 1, "rule", opacity=0.22)
        canvas.text(LEFT - 10, y + 4, f"{tick:,}", 12, 400, "muted", "end")

    slot = (WIDTH - LEFT) / len(months)
    width = max(4, min(24, slot * 0.7))
    labelled_to = -1
    for i, (month, files) in enumerate(months):
        x = LEFT + i * slot + (slot - width) / 2
        present = [(color, files[name]) for name, color in LANGUAGES if files.get(name)]
        y = base
        for j, (color, n) in enumerate(present):
            h = n / peak * PLOT
            if j < len(present) - 1:                      # a 2px gap of background separates it from the next
                canvas.rect(x, y - h + 2, width, max(h - 2, 1), color)
            else:
                top = min(y - h, y - 2)
                canvas.bar(x, top, width, y - top, color)
            y -= h
        if i == 0 or month.endswith("-01"):
            name = f"{dt.date(int(month[:4]), int(month[5:7]), 1):%b %Y}" if i == 0 else month[:4]
            start = label_x(x + measure(name, 13, 400) / 2, measure(name, 13, 400))
            if start > labelled_to + 12:
                canvas.text(start, base + 22, name, 13, 400, "muted")
                labelled_to = start + measure(name, 13, 400)
    canvas.rect(LEFT, base, WIDTH - LEFT, 1, "rule", opacity=0.6)

    x, y = LEFT, base + 58
    shares = [(name, color, round(totals[name] / whole * 100)) for name, color in LANGUAGES if totals[name]]
    for name, color, share in shares:
        canvas.rect(x, y - 10, 10, 10, color, radius=2)
        x += 16
        x += canvas.text(x, y, name, 14, 600, "ink") + 6
        x += canvas.text(x, y, f"{share}%", 14, 400, "muted") + 26
    return canvas.svg(y + 12, f"{title}. {sub} " + ", ".join(f"{name} {share}%" for name, _, share in shares) + ".")


def hours(theme: str, data: dict) -> str:
    """The week as a grid: a row a weekday, a column an hour, darker where more commits land."""
    canvas = Canvas(WIDTH, THEMES[theme])
    cells = {(weekday, hour): n for weekday, hour, n in data["work"]["hours"] if n}
    title = "When the commits land"
    if not cells:
        return canvas.svg(_head(canvas, title, NOTHING) - 8, f"{title}. {NOTHING}")
    (day, hour), peak = max(cells.items(), key=lambda cell: (cell[1], -cell[0][0], -cell[0][1]))
    sub = f"Work commits by weekday and hour. The peak is {WEEKDAYS[day - 1]} at {hour:02d}:00."
    top = _head(canvas, title, sub) + 8
    left, pitch = 48, 26
    column = (WIDTH - left) / 24
    for row, name in enumerate(WEEKDAYS):
        y = top + row * pitch
        canvas.text(0, y + 16, name[:3], 13, 400, "muted")
        for at in range(24):
            shade = level(cells.get((row + 1, at), 0), peak)
            canvas.rect(left + at * column, y, column - 3, pitch - 3, f"s{shade}" if shade else "ink", radius=4,
                        opacity=1 if shade else 0.05)
    bottom = top + 7 * pitch
    for at in range(0, 24, 3):
        canvas.text(left + at * column, bottom + 16, f"{at:02d}:00", 13, 400, "muted")
    x = WIDTH - canvas.text(WIDTH, bottom + 46, "More", 13, 400, "muted", "end") - 8
    for shade in (5, 4, 3, 2, 1):
        x -= 16
        canvas.rect(x, bottom + 35, 13, 13, f"s{shade}", radius=3)
    canvas.text(x - 8, bottom + 46, "Fewer commits", 13, 400, "muted", "end")
    return canvas.svg(bottom + 56, f"{title}. {sub}")
