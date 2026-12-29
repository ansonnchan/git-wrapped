"""Find random people who were active on GitHub this year. Stop it any time; it carries on from there.

uv run --env-file ../.env python -m benchmark.find [how many people]
"""

import base64
import random
import sqlite3
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from benchmark.github import CrawlStopped, QueryFailed, query

YEAR = 2026
TARGET = 50_000
BATCH = 50
# outside the repo, so it can't be committed or deleted with a branch
DATABASE = Path.home() / "git-wrapped-benchmark.db"

NEWEST_QUERY = """
query($search: String!) { search(type: USER, query: $search, first: 100) { nodes { ... on User { databaseId } } } }
"""
CHECK_QUERY = """
query($ids: [ID!]!, $from: DateTime!, $to: DateTime!) {
  nodes(ids: $ids) { __typename ... on User { contributionsCollection(from: $from, to: $to) {
    joinedGitHubContribution { occurredAt } contributionCalendar { totalContributions }
  } } }
}
"""

# account number, type, and contributions if it is a person
Account = tuple[int, str, int | None]


def open_database(path: Path | str) -> sqlite3.Connection:
    database = sqlite3.connect(path)
    # everyone checked is kept, so nobody is picked twice
    database.execute("CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY, type TEXT, contributions INTEGER)")
    return database


def node_id(number: int) -> str:
    """GitHub's own ID for an account number, so we can ask without knowing the username."""
    packed = b"\x92\x00\xce" + number.to_bytes(4, "big")
    return "U_" + base64.urlsafe_b64encode(packed).decode().rstrip("=")


def newest_account() -> int:
    since = datetime.now(UTC) - timedelta(days=2)
    found = query(NEWEST_QUERY, search=f"created:>={since:%Y-%m-%d}")["search"]["nodes"]
    return max(node["databaseId"] for node in found if node)


def pick(database: sqlite3.Connection, newest: int) -> list[int]:
    picked: set[int] = set()
    while len(picked) < BATCH:
        number = random.randint(1, newest)
        if not database.execute("SELECT 1 FROM accounts WHERE id = ?", (number,)).fetchone():
            picked.add(number)
    return list(picked)


def read_account(number: int, node: dict[str, Any] | None) -> Account:
    if not node:
        return number, "Missing", None
    if node["__typename"] != "User":
        return number, node["__typename"], None
    stats = node["contributionsCollection"]
    # joining github counts as a contribution, but doesn't make someone active
    joined = 1 if stats["joinedGitHubContribution"] else 0
    return number, "User", stats["contributionCalendar"]["totalContributions"] - joined


def check(numbers: list[int], retry: bool = True) -> list[Account]:
    try:
        data = query(
            CHECK_QUERY,
            ids=[node_id(number) for number in numbers],
            **{"from": f"{YEAR}-01-01T00:00:00Z"},
            to=f"{YEAR}-12-31T23:59:59Z",
        )
    except QueryFailed:
        if len(numbers) > 1:
            half = len(numbers) // 2
            return check(numbers[:half]) + check(numbers[half:])
        if retry:
            time.sleep(60)  # github may be having a bad moment
            return check(numbers, retry=False)
        # keep a record, since losing very busy people would skew the results
        return [(numbers[0], "Failed", None)]
    return [read_account(number, node) for number, node in zip(numbers, data["nodes"], strict=True)]


def count_active(database: sqlite3.Connection) -> int:
    return database.execute("SELECT COUNT(*) FROM accounts WHERE contributions > 0").fetchone()[0]


def find(database: sqlite3.Connection, target: int) -> None:
    active = count_active(database)
    if active >= target:
        return
    newest = newest_account()
    while active < target:
        accounts = check(pick(database, newest))
        with database:
            database.executemany("INSERT INTO accounts VALUES (?, ?, ?)", accounts)
        active = count_active(database)
        print(f"{datetime.now():%H:%M:%S} found {active:,} of {target:,}")


def summary(database: sqlite3.Connection) -> str:
    types = database.execute("SELECT type, COUNT(*) FROM accounts GROUP BY type ORDER BY 2 DESC").fetchall()
    return f"{count_active(database):,} active people. Checked: " + ", ".join(f"{n:,} {name}" for name, n in types)


if __name__ == "__main__":
    accounts_database = open_database(DATABASE)
    try:
        find(accounts_database, int(sys.argv[1]) if len(sys.argv) > 1 else TARGET)
    except KeyboardInterrupt:
        print("\nstopped. run it again to carry on")
    except (CrawlStopped, QueryFailed) as problem:
        print(f"stopped: {problem}")
    print(summary(accounts_database))
