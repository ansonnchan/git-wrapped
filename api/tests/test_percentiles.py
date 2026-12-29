import json
import random
from datetime import date

import pytest

from app import rankings
from app.rankings import PERCENTS
from benchmark import find, percentiles, pipeline


def test_breakpoints_beat_at_least_that_many_people() -> None:
    chance = random.Random(1)
    for size in (1, 2, 3, 50, 99, 100, 101, 997):
        values = [chance.choice([0, 0, 0, 1, 2, chance.randint(0, 500)]) for _ in range(size)]
        for percent, needed in zip(PERCENTS, percentiles.breakpoints(values), strict=True):
            assert sum(value < needed for value in values) * 100 >= percent * size
            # one less would not be enough
            assert sum(value < needed - 1 for value in values) * 100 < percent * size


def test_ties_do_not_count_as_beating() -> None:
    # 60 of 100 people have none, so a single one beats 60%, and two are needed after that
    needed = dict(zip(PERCENTS, percentiles.breakpoints([0] * 60 + [1] * 40), strict=True))
    assert (needed[50], needed[60], needed[61], needed[99]) == (1, 1, 2, 2)


def days(*counts: int, length: int = 40) -> list[int]:
    return [*counts, *[0] * (length - len(counts))]


def test_works_out_each_day() -> None:
    results = percentiles.work_out([(3, False, days(2, 1, 0, 5)), (0, False, days(0, 1))])
    january, february = results["days"][3], results["days"][-1]
    assert results["end"] == "2026-02-09"
    assert len(results["days"]) == 40

    # only one person had done anything by January 1
    assert results["days"][0]["people"] == 1
    assert january["people"] == 2
    # beating half of them means beating the quieter one
    assert (january["contributions"][0], january["contributions"][-1]) == (2, 9)
    assert (january["active_days"][0], january["active_days"][-1]) == (2, 4)
    # days 1 and 2 in a row, and day 4 does not add to it
    assert (january["longest_streak"][0], january["longest_streak"][-1]) == (2, 3)

    # one contribution is not enough by February
    assert february["people"] == 1
    assert february["contributions"][0] == 9
    assert results["pull_requests"][0] == 4


def test_joining_github_does_not_make_someone_active() -> None:
    results = percentiles.work_out([(0, False, days(1, length=5)), (0, True, days(1, length=5))])
    assert results["days"][-1]["people"] == 1


def test_uses_the_shortest_year() -> None:
    results = percentiles.work_out([(0, False, days(1, length=5)), (0, False, days(1, length=7))])
    assert results["end"] == "2026-01-05"


def test_stops_when_nobody_is_active() -> None:
    with pytest.raises(SystemExit):
        percentiles.work_out([(0, False, days(0))])


def test_reads_only_people_with_numbers() -> None:
    database = find.open_database(":memory:")
    pipeline.create_table(database)
    person = {"id": 1, "status": "OK", "pull_requests": 2, "joined": "2026-01-01", "days": [1, 0]}
    pipeline.save(database, [person, {"id": 2, "status": "Failed"}, {"id": 3, "status": "Missing"}])
    assert percentiles.read_people(database) == [(2, True, [1, 0])]
    assert json.dumps([1, 0]) == database.execute("SELECT days FROM years WHERE id = 1").fetchone()[0]


def test_the_api_reads_what_we_save(monkeypatch: pytest.MonkeyPatch) -> None:
    chance = random.Random(3)
    people = [(0, False, [chance.choice([0, 0, person % 9]) for _ in range(60)]) for person in range(300)]
    saved = json.loads(json.dumps(percentiles.work_out(people)))
    monkeypatch.setattr(rankings, "load", lambda: saved)

    # check every claim by counting. February 14 is day 45
    totals = [total for *_, counts in people if (total := sum(counts[:45])) >= 2]
    for mine in range(2, max(totals) + 10):
        numbers = {"contributions": mine, "active_days": 0, "longest_streak": 0}
        percent = rankings.get_rankings(numbers, False, date(2027, 2, 14), False).get("contributions")
        beaten = 100 * sum(total < mine for total in totals) / len(totals)
        assert percent == (min(int(beaten), 99) if beaten >= 50 else None)
