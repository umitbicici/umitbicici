"""What the cards read from GitHub: one person's commits in a repository, and their last 30 days of contributions.

The parse functions take the API's JSON and are tested on their own; the fetch functions only add the requests.
"""

import datetime as dt
import json
import urllib.request
from collections import namedtuple

API = "https://api.github.com"
Commit = namedtuple("Commit", "day subject")

DAYS_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      restrictedContributionsCount
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""


def _get(url: str, token: str):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-cards"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
        return json.load(response)


def _post(url: str, token: str, body: dict):
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-cards"}
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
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


def parse_days(payload: dict, today: dt.date) -> tuple:
    """The 30 days ending today as (date, count), and whether private work is in the counts."""
    if payload.get("errors") or not (payload.get("data") or {}).get("user"):
        raise RuntimeError(f"GitHub did not return contributions: {payload.get('errors') or payload}")
    collection = payload["data"]["user"]["contributionsCollection"]
    counts = {d["date"]: d["contributionCount"]
              for week in collection["contributionCalendar"]["weeks"] for d in week["contributionDays"]}
    span = [today - dt.timedelta(days=back) for back in range(29, -1, -1)]
    return [(day, counts.get(day.isoformat(), 0)) for day in span], collection["restrictedContributionsCount"] > 0


def fetch_days(login: str, token: str, today: dt.date, post=_post) -> tuple:
    start = today - dt.timedelta(days=29)
    variables = {"login": login, "from": f"{start.isoformat()}T00:00:00Z", "to": f"{today.isoformat()}T23:59:59Z"}
    return parse_days(post(f"{API}/graphql", token, {"query": DAYS_QUERY, "variables": variables}), today)
