"""Draws every image of the profile into a directory.

    python3 .github/profile/draw.py --out dist

Two things are read. The commits of the open-source card come from GitHub with GITHUB_TOKEN. The figures and the two
charts come from data/work.json, which snapshot.py writes on my machine. A card whose source cannot be read is left
alone: the workflow restores the published images into the directory first, so the card that was up stays up
instead of a broken image.

Without the network, --input takes a JSON file {"commits": [REST commit items]}. --prune removes the images that no
card draws any more.
"""

import argparse
import json
import os
import sys

import cards
import charts
import github
import settings

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "work.json")


def read_count(path: str) -> dict:
    """The totals snapshot.py wrote, or an error that says what is wrong with the file."""
    with open(path, encoding="utf-8") as f:
        count = json.load(f)
    work = count.get("work") if isinstance(count, dict) else None
    missing = [key for key in ("commits", "repositories", "active_days", "work") if not isinstance(count, dict) or key not in count]
    missing += [f"work.{key}" for key in ("lines_added", "months", "hours") if not isinstance(work, dict) or key not in work]
    if missing:
        raise ValueError(f"{os.path.basename(path)} has no {', '.join(missing)}")
    return count


def main(argv=None, fetch_commits=github.fetch_commits) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True, help="directory the SVG files are written to")
    parser.add_argument("--input", help="JSON file to read instead of the GitHub API")
    parser.add_argument("--data", default=DATA, help="the totals written by snapshot.py")
    parser.add_argument("--prune", action="store_true", help="remove the images in --out that no card draws")
    args = parser.parse_args(argv)
    token = os.environ.get("GITHUB_TOKEN", "")

    if args.input:
        with open(args.input, encoding="utf-8") as f:
            data = json.load(f)

        def fetch_commits(*_):
            return github.parse_commits(data["commits"], settings.LOGIN, settings.AUTHOR_NAMES)

    fetched = {}

    def cache(key, fetch):
        """Each source is read once; a failure is remembered so the second theme does not ask again."""
        if key not in fetched:
            try:
                fetched[key] = fetch()
            except Exception as error:  # noqa: BLE001 - any failure to read means: keep the published card
                fetched[key] = error
        if isinstance(fetched[key], Exception):
            raise fetched[key]
        return fetched[key]

    def counted(card):
        return lambda theme: card(theme, cache("count", lambda: read_count(args.data)))

    def opensource(theme):
        commits = cache("commits", lambda: fetch_commits(settings.REPO, settings.LOGIN, settings.AUTHOR_NAMES, token))
        return cards.opensource(theme, commits)

    drawn = (("hero", cards.hero), ("numbers", counted(cards.numbers)), ("languages", counted(charts.languages)),
             ("hours", counted(charts.hours)), ("opensource", opensource), ("stack", cards.stack))
    os.makedirs(args.out, exist_ok=True)
    for name, card in drawn:
        for theme in cards.THEMES:
            try:
                svg = card(theme)
            except Exception as error:  # noqa: BLE001
                print(f"::warning::{name}-{theme}.svg not redrawn, the published one stays: {error}", file=sys.stderr)
                continue
            with open(os.path.join(args.out, f"{name}-{theme}.svg"), "w", encoding="utf-8") as f:
                f.write(svg)
    if args.prune:
        current = {f"{name}-{theme}.svg" for name, _ in drawn for theme in cards.THEMES}
        for file in os.listdir(args.out):
            if file.endswith(".svg") and file not in current:
                os.remove(os.path.join(args.out, file))
    return 0


if __name__ == "__main__":
    sys.exit(main())
