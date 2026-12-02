"""Draws every image of the profile into a directory.

    python3 .github/profile/draw.py --out dist

Reads GitHub with GITHUB_TOKEN. A card whose data cannot be read is left alone: the workflow restores the
published images into the directory first, so yesterday's card stays up instead of a broken image.

Without the network, --input takes a JSON file {"commits": [REST commit items], "days": {GraphQL response}}.
"""

import argparse
import datetime as dt
import json
import os
import sys

import cards
import github
import settings


def main(argv=None, fetch_commits=github.fetch_commits, fetch_days=github.fetch_days) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", required=True, help="directory the SVG files are written to")
    parser.add_argument("--input", help="JSON file to read instead of the GitHub API")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=dt.datetime.now(dt.timezone.utc).date())
    args = parser.parse_args(argv)
    token = os.environ.get("GITHUB_TOKEN", "")

    if args.input:
        with open(args.input, encoding="utf-8") as f:
            data = json.load(f)

        def fetch_commits(*_):
            return github.parse_commits(data["commits"], settings.LOGIN, settings.AUTHOR_NAMES)

        def fetch_days(*_):
            return github.parse_days(data["days"], args.today)

    def synclane(theme):
        commits = cache("commits", lambda: fetch_commits(settings.REPO, settings.LOGIN, settings.AUTHOR_NAMES, token))
        return cards.synclane(theme, commits, args.today)

    def days(theme):
        month, private = cache("days", lambda: fetch_days(settings.LOGIN, token, args.today))
        return cards.days(theme, month, private)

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

    os.makedirs(args.out, exist_ok=True)
    for name, card in (("hero", cards.hero), ("synclane", synclane), ("days", days), ("tools", cards.tools)):
        for theme in cards.THEMES:
            try:
                svg = card(theme)
            except Exception as error:  # noqa: BLE001
                print(f"::warning::{name}-{theme}.svg not redrawn, the published one stays: {error}", file=sys.stderr)
                continue
            with open(os.path.join(args.out, f"{name}-{theme}.svg"), "w", encoding="utf-8") as f:
                f.write(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
