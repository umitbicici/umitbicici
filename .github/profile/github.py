"""What the cards read from GitHub: one person's commits in a repository.

parse_commits takes the API's JSON and is tested on its own; fetch_commits only adds the requests.
"""

import datetime as dt
import json
import urllib.request
from collections import namedtuple

API = "https://api.github.com"
Commit = namedtuple("Commit", "day subject")


def _get(url: str, token: str):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-cards"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        return json.load(response)


def parse_commits(items: list, login: str, names: tuple) -> list:
    """His commits among the API's commit items, newest first, without merges.

    A commit is his when GitHub links it to his login, or, for commits made with an e-mail the account does not
    know, when the author name is one of names.
    """
    wanted = {n.strip().lower() for n in names}
    commits = []
    for item in items:
        author = item["commit"]["author"]
        by_login = ((item.get("author") or {}).get("login") or "").lower() == login.lower()
        by_name = (author.get("name") or "").strip().lower() in wanted
        if len(item.get("parents", [])) > 1 or not (by_login or by_name):
            continue
        day = dt.datetime.fromisoformat(author["date"].replace("Z", "+00:00")).date()
        commits.append(Commit(day, item["commit"]["message"].strip().split("\n")[0].strip()))
    return sorted(commits, key=lambda c: c.day, reverse=True)


def fetch_commits(repo: str, login: str, names: tuple, token: str, get=_get) -> list:
    """His commits in repo. Asks by login first; if that finds none, reads the latest 1,000 and matches by name."""
    def pages(query: str, limit: int) -> list:
        items = []
        for page in range(1, limit + 1):
            batch = get(f"{API}/repos/{repo}/commits?{query}per_page=100&page={page}", token)
            items += batch
            if len(batch) < 100:
                break
        return items

    return parse_commits(pages(f"author={login}&", 5), login, names) or parse_commits(pages("", 10), login, names)
