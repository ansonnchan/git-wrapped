import json
from bisect import bisect_right
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any

# made once by benchmark/percentiles.py
FILE = Path(__file__).with_name("rankings.json")
FIRST_YEAR = 2026  # the year we crawled
# only rankings in the top half are shown
PERCENTS = range(50, 100)


def is_active(contributions: int, joined: bool, day: date) -> bool:
    """One contribution a month so far, not counting joining GitHub."""
    return contributions - joined >= day.month


@cache
def load() -> dict[str, Any] | None:
    return json.loads(FILE.read_text()) if FILE.exists() else None


def get_rankings(numbers: dict[str, int], joined: bool, end: date, finished: bool) -> dict[str, int]:
    """The percent of active people each number beats, leaving out any below half."""
    benchmark = load()
    if not benchmark or end.year < FIRST_YEAR or not is_active(numbers["contributions"], joined, end):
        return {}
    # the same point in the year we crawled, which has no February 29
    day = end.replace(year=FIRST_YEAR, day=min(end.day, 28) if end.month == 2 else end.day)
    index = min((day - date(FIRST_YEAR, 1, 1)).days, len(benchmark["days"]) - 1)
    needed = {name: values for name, values in benchmark["days"][index].items() if name != "people"}
    if finished:
        needed["pull_requests"] = benchmark["pull_requests"]
    beaten = {name: bisect_right(values, numbers[name]) for name, values in needed.items()}
    return {name: PERCENTS[count - 1] for name, count in beaten.items() if count}
