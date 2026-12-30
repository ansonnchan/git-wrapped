"""Turn everyone's numbers into the small file the API ranks people with.

uv run python -m benchmark.percentiles
"""

import json
import sqlite3
import sys
from datetime import date, timedelta
from typing import Any

from app.rankings import FILE, PERCENTS, is_active
from benchmark.find import DATABASE, YEAR, open_database
from benchmark.pipeline import batches, create_table


def breakpoints(values: list[int]) -> list[int]:
    """The lowest number that beats each percent of these people. Ties do not count as beating."""
    ordered = sorted(values)
    # rounded up, so "more than 80%" is never really 79.9%
    return [ordered[-(-percent * len(ordered) // 100) - 1] + 1 for percent in PERCENTS]


def work_out(people: list[tuple[int, bool, list[int]]]) -> dict[str, Any]:
    """Takes each person's pull requests, whether they joined this year, and daily counts."""
    length = min(len(days) for _, _, days in people)
    totals, active_days, streaks, longest = ([0] * len(people) for _ in range(4))
    by_day = []
    for index in range(length):
        day = date(YEAR, 1, 1) + timedelta(days=index)
        active = []
        for person, (_, joined, days) in enumerate(people):
            if count := days[index]:
                totals[person] += count
                active_days[person] += 1
                streaks[person] += 1
                longest[person] = max(longest[person], streaks[person])
            else:
                streaks[person] = 0
            if is_active(totals[person], joined, day):
                active.append(person)
        if not active:
            sys.exit(f"nobody was active by {day}, so there is nobody to compare with")
        by_day.append({
            "people": len(active),
            "contributions": breakpoints([totals[person] for person in active]),
            "active_days": breakpoints([active_days[person] for person in active]),
            "longest_streak": breakpoints([longest[person] for person in active]),
        })
    return {
        "end": day.isoformat(),
        # we only know the yearly total, so these are for whole years
        "pull_requests": breakpoints([people[person][0] for person in active]),
        "days": by_day,  # from January 1, so an unfinished year is compared with the same point in this one
    }


def read_people(database: sqlite3.Connection) -> list[tuple[int, bool, list[int]]]:
    rows = database.execute("SELECT pull_requests, joined, days FROM years WHERE status = 'OK'")
    return [(pull_requests, joined is not None, json.loads(days)) for pull_requests, joined, days in rows]


if __name__ == "__main__":
    database = open_database(DATABASE)
    create_table(database)
    if left := len(batches(database)):
        sys.exit(f"{left:,} batches are still to collect")
    if not (everyone := read_people(database)):
        sys.exit("nobody has been collected yet")
    results = work_out(everyone)
    FILE.write_text(json.dumps(results, separators=(",", ":")) + "\n")
    failed = database.execute("SELECT COUNT(*) FROM years WHERE status = 'Failed'").fetchone()[0]
    print(f"{failed:,} people failed, often the busiest, and are left out")
    print(f"ranked {results['days'][-1]['people']:,} active people of {len(everyone):,}, up to {results['end']}")
