"""Counts my commits in the repositories on this machine and writes the totals the cards draw from.

    python3 .github/profile/snapshot.py FOLDER... --work-remote TEXT [--clone URL]...

Every git repository under the folders is read. One whose origin address contains TEXT is work: it feeds the two
charts and the line count. Every other one, and every --clone URL (fetched without its files), only adds to the
headline: commits, repositories, active days.

Work repositories are private and only this machine can read them, so this runs here and not in the workflow.
What it writes, data/work.json, holds totals and nothing else: no repository name, path, address or commit.
Commit the file to publish new numbers.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter, namedtuple

import settings

Record = namedtuple("Record", "sha day weekday hour files lines")

HERE = os.path.dirname(os.path.abspath(__file__))
LANGUAGES = {"cs": "C#", "ts": "TypeScript", "tsx": "TypeScript", "html": "HTML", "cshtml": "HTML",
             "scss": "SCSS", "css": "SCSS", "less": "SCSS"}
# Folders and files that are generated, vendored or bulk assets: changing them is not writing code.
SKIPPED_FOLDERS = {"node_modules", "dist", "wwwroot", "Migrations", "bin", "obj", "assets", ".angular", "vendor", "lib",
                   "libs", "public"}
SKIPPED_ENDINGS = ("package-lock.json", "yarn.lock", ".min.js", ".min.css", ".designer.cs", ".snap", ".svg", ".map")
DEPTH = 4           # how far below a folder a repository is looked for
RENAMED = re.compile(r"\{[^{}]* => ([^{}]*)\}")
LOG_FORMAT = ["--date=format:%Y-%m-%d %u %H", "--format=@%H%x09%an%x09%ad"]


def _key(name: str) -> str:
    """A name for comparing: any case, and the Turkish capital İ equal to i."""
    return name.strip().lower().replace("̇", "")


def language(path: str):
    """The language a changed file counts for, or None when the file is not counted."""
    path = RENAMED.sub(r"\1", path).split(" => ")[-1]        # git writes a rename as a/{old => new}/b or old => new
    parts = [part for part in path.split("/") if part]
    if SKIPPED_FOLDERS.intersection(parts[:-1]) or path.lower().endswith(SKIPPED_ENDINGS):
        return None
    name = parts[-1]
    return LANGUAGES.get(name.rsplit(".", 1)[-1].lower(), "Other") if "." in name else "Other"


def parse_log(text: str, names: tuple) -> list:
    """The commits of the named author in the output of git log, each with its changed files when the log has them."""
    wanted = {_key(n) for n in names}
    records, current = [], None
    for line in text.splitlines():
        if line.startswith("@"):
            sha, author, when = line[1:].split("\t")
            current = None
            if _key(author) in wanted:
                day, weekday, hour = when.split()
                current = [sha, day, int(weekday), int(hour), Counter(), 0]
                records.append(current)
        elif current and line.count("\t") >= 2:
            added, _, path = line.split("\t", 2)
            kind = language(path)
            if added != "-" and kind:
                current[4][kind] += 1
                current[5] += int(added)
    return [Record(sha, day, weekday, hour, dict(files), lines) for sha, day, weekday, hour, files, lines in records]


def _months(first: str, last: str) -> list:
    year, month = int(first[:4]), int(first[5:7])
    out = []
    while f"{year}-{month:02d}" <= last:
        out.append(f"{year}-{month:02d}")
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return out


def summarise(work: list, other: list) -> dict:
    """The totals of the repositories given, one list of records each. A commit found twice counts once."""
    seen, repositories = set(), 0
    kept = {"work": [], "other": []}
    for group, repos in (("work", work), ("other", other)):
        for records in repos:
            new = [r for r in records if r.sha not in seen]
            seen.update(r.sha for r in new)
            repositories += bool(new)
            kept[group] += new
    mine = kept["work"]
    by_month = {}
    for r in mine:
        by_month.setdefault(r.day[:7], Counter()).update(r.files)
    months = _months(min(by_month), max(by_month)) if by_month else []
    hours = Counter((r.weekday, r.hour) for r in mine)
    return {
        "commits": len(seen),
        "repositories": repositories,
        "active_days": len({r.day for r in mine + kept["other"]}),
        "work": {
            "since": min(by_month) if by_month else None,
            "commits": len(mine),
            "lines_added": sum(r.lines for r in mine),
            "months": [[m, dict(sorted(by_month.get(m, {}).items()))] for m in months],
            "hours": [[weekday, hour, n] for (weekday, hour), n in sorted(hours.items())],
        },
    }


def _git(path: str, *args, given: str = "") -> str:
    """What a git command prints, or nothing when it fails. given is what it reads."""
    done = subprocess.run(["git", "-C", path, "-c", "core.quotepath=off", *args], input=given.encode(), capture_output=True)
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else ""


def find_repos(root: str) -> list:
    """The git repositories at or below root, DEPTH folders down at most, leaving node_modules and hidden folders alone."""
    root = os.path.abspath(os.path.expanduser(root))
    found = []
    for folder, subfolders, files in os.walk(root):
        if ".git" in subfolders or ".git" in files:
            found.append(folder)
        depth = 0 if folder == root else os.path.relpath(folder, root).count(os.sep) + 1
        subfolders[:] = [] if depth >= DEPTH - 1 else sorted(d for d in subfolders if d != "node_modules" and not d.startswith("."))
    return found


def origin(path: str) -> str:
    return _git(path, "config", "--get", "remote.origin.url").strip()


def read_repo(path: str, names: tuple, stat: bool) -> list:
    """My commits on every branch of the repository at path, without merges; with their changed files if stat.

    The files are asked for my commits only: git would otherwise compare every commit of everyone in the repository.
    """
    mine = parse_log(_git(path, "log", "--all", "--no-merges", *LOG_FORMAT), names)
    if not (stat and mine):
        return mine
    return parse_log(_git(path, "log", "--no-walk=unsorted", "--stdin", "--numstat", *LOG_FORMAT,
                          given="\n".join(r.sha for r in mine) + "\n"), names)


def dumps(summary: dict) -> str:
    """The summary as JSON with one month and one hour to a line, so a change reads well in a diff."""
    work = summary["work"]

    def rows(items):
        return ",\n".join("   " + json.dumps(i, ensure_ascii=False) for i in items)

    return (
        "{\n"
        + "".join(f' "{k}": {json.dumps(summary[k])},\n' for k in ("commits", "repositories", "active_days"))
        + ' "work": {\n'
        + "".join(f'  "{k}": {json.dumps(work[k])},\n' for k in ("since", "commits", "lines_added"))
        + f'  "months": [\n{rows(work["months"])}\n  ],\n'
        + f'  "hours": [\n{rows(work["hours"])}\n  ]\n'
        + " }\n}\n"
    )


def main(argv=None, names=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("folders", nargs="+", help="folders that hold the repositories")
    parser.add_argument("--work-remote", default="", help="text in the origin address of a work repository")
    parser.add_argument("--clone", action="append", default=[], metavar="URL", help="a repository that is not on this machine")
    parser.add_argument("--out", default=os.path.join(HERE, "data", "work.json"))
    args = parser.parse_args(argv)
    names = names or settings.AUTHOR_NAMES

    work, other = [], []
    for folder in args.folders:
        for path in find_repos(folder):
            is_work = bool(args.work_remote) and args.work_remote in origin(path)
            (work if is_work else other).append(read_repo(path, names, stat=is_work))
    with tempfile.TemporaryDirectory() as scratch:
        for i, url in enumerate(args.clone):
            path = os.path.join(scratch, str(i))
            fetched = subprocess.run(["git", "clone", "--quiet", "--bare", "--filter=blob:none", url, path], capture_output=True)
            if fetched.returncode:
                print(f"not counted, could not be fetched: {url}", file=sys.stderr)
                continue
            other.append(read_repo(path, names, stat=False))

    summary = summarise(work, other)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(dumps(summary))
    print(f"commits: {summary['commits']:,} · repositories: {summary['repositories']} · "
          f"active days: {summary['active_days']:,} · commits at work: {summary['work']['commits']:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
