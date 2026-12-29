"""Collect numbers for everyone find.py found. Each command only covers people we don't have yet.

python -m benchmark.pipeline send QUEUE_URL    # hand out the work to AWS
python -m benchmark.pipeline download BUCKET   # save the results from AWS on this computer
python -m benchmark.pipeline here              # or collect from this computer instead
"""

import json
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from typing import Any

import boto3

from benchmark.collect import collect
from benchmark.find import DATABASE, YEAR, open_database
from benchmark.github import CrawlStopped

BATCH = 20  # 30 often failed
REGION = "us-east-1"
FIELDS = ("id", "status", "commits", "pull_requests", "issues", "reviews", "private", "joined", "days")


def create_table(database: sqlite3.Connection) -> None:
    database.execute(
        "CREATE TABLE IF NOT EXISTS years (id INTEGER PRIMARY KEY, status TEXT, commits INTEGER,"
        " pull_requests INTEGER, issues INTEGER, reviews INTEGER, private INTEGER, joined TEXT, days TEXT)"
    )


def save(database: sqlite3.Connection, people: list[dict[str, Any]]) -> None:
    rows = [{**dict.fromkeys(FIELDS), **person, "days": json.dumps(person.get("days"))} for person in people]
    with database:
        database.executemany(f"INSERT OR REPLACE INTO years VALUES ({', '.join(f':{name}' for name in FIELDS)})", rows)


def last_full_day(today: date) -> str:
    """The same end date for everyone, since a crawl can run past midnight."""
    return min(today - timedelta(days=1), date(YEAR, 12, 31)).isoformat()


def batches(database: sqlite3.Connection) -> list[list[int]]:
    rows = database.execute(
        "SELECT id FROM accounts WHERE contributions > 0 AND id NOT IN (SELECT id FROM years) ORDER BY id"
    ).fetchall()
    numbers = [number for (number,) in rows]
    return [numbers[i : i + BATCH] for i in range(0, len(numbers), BATCH)]


def send(database: sqlite3.Connection, queue: str, end: str) -> None:
    sqs = boto3.client("sqs", region_name=REGION)
    waiting = batches(database)
    for i in range(0, len(waiting), 10):  # sqs takes 10 at a time
        entries = [
            {
                "Id": str(ids[0]),
                "MessageBody": json.dumps({"ids": ids, "end": end}),
                "MessageDeduplicationId": str(ids[0]),
                "MessageGroupId": "crawl",  # one group, so they run one at a time
            }
            for ids in waiting[i : i + 10]
        ]
        if failed := sqs.send_message_batch(QueueUrl=queue, Entries=entries).get("Failed"):
            sys.exit(f"stopped: {len(failed)} batches could not be sent")
    print(f"sent {len(waiting):,} batches, up to {end}")


def download(database: sqlite3.Connection, bucket: str) -> None:
    s3 = boto3.client("s3", region_name=REGION)
    pages = s3.get_paginator("list_objects_v2").paginate(Bucket=bucket)
    keys = [item["Key"] for page in pages for item in page.get("Contents", [])]
    with ThreadPoolExecutor(10) as pool:
        for people in pool.map(lambda key: json.load(s3.get_object(Bucket=bucket, Key=key)["Body"]), keys):
            save(database, people)


def collect_here(database: sqlite3.Connection, end: str) -> None:
    waiting = batches(database)
    for number, ids in enumerate(waiting, 1):
        save(database, collect(ids, end))
        print(f"{datetime.now():%H:%M:%S} collected {number:,} of {len(waiting):,} batches")


def summary(database: sqlite3.Connection) -> str:
    statuses = database.execute("SELECT status, COUNT(*) FROM years GROUP BY status ORDER BY 2 DESC").fetchall()
    left = sum(len(ids) for ids in batches(database))
    return ", ".join(f"{n:,} {name}" for name, n in [*statuses, ("still to collect", left)])


def main(arguments: list[str]) -> None:
    database = open_database(DATABASE)
    create_table(database)
    end = last_full_day(datetime.now(UTC).date())
    match arguments:
        case ["send", queue]:
            send(database, queue, end)
        case ["download", bucket]:
            download(database, bucket)
        case ["here"]:
            try:
                collect_here(database, end)
            except KeyboardInterrupt:
                print("\nstopped. run it again to carry on")
            except CrawlStopped as problem:
                print(f"stopped: {problem}")
        case _:
            sys.exit(__doc__)
    print(summary(database))


if __name__ == "__main__":
    main(sys.argv[1:])
