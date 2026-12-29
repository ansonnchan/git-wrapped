from datetime import date
from pathlib import Path

# made once by benchmark/percentiles.py
FILE = Path(__file__).with_name("rankings.json")
# only rankings in the top half are shown
PERCENTS = range(50, 100)


def is_active(contributions: int, joined: bool, day: date) -> bool:
    """One contribution a month so far, not counting joining GitHub."""
    return contributions - joined >= day.month
