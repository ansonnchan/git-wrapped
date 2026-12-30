"""Load test the API on this computer. GitHub and Redis are both fake, so it costs nothing."""

import contextlib
import io
import json
import os
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from statistics import quantiles
from typing import Any

import httpx
import uvicorn
from redis import Redis

from app import db, github
from app.main import app
from local import start_redis
from tests.test_recap import make_collection, make_days

GITHUB_SECONDS = 1.5  # real recaps took 0.5 to 4.5
YEAR = make_collection(make_days(date(2026, 1, 1), *[3] * 360))


class FakeGitHub:
    HTTPError = httpx.HTTPError

    @staticmethod
    def post(url: str, json: dict[str, Any], **kwargs: Any) -> httpx.Response:
        if login := json["variables"].get("login"):
            time.sleep(0.3)
            years = {"contributionYears": [2025, 2026]}
            user = {"id": login, "login": login, "avatarUrl": "", "contributionsCollection": years}
        else:
            time.sleep(GITHUB_SECONDS)
            user = {"isViewer": True, "current": YEAR, "previous": YEAR}
        return httpx.Response(200, json={"data": {"user": user}})


redis_commands = 0


class CountedRedis(Redis):
    """Upstash's free plan allows 500,000 commands a month."""

    def execute_command(self, *args: Any, **options: Any) -> Any:
        global redis_commands
        with counting:
            redis_commands += 1
        return super().execute_command(*args, **options)


counting = threading.Lock()


def run(name: str, paths: list[str], at_once: int, one_visitor: bool = False, signed_in: bool = False) -> None:
    commands_before = redis_commands

    def visit(numbered: tuple[int, str]) -> tuple[int, float]:
        number, path = numbered
        ip = "10.0.0.1" if one_visitor else f"10.1.{number // 250}.{number % 250}"
        start = time.perf_counter()
        headers = {"X-Visitor-IP": ip} | ({"X-GitHub-Token": "fake visitor"} if signed_in else {})
        response = client.get(path, headers=headers)
        return response.status_code, (time.perf_counter() - start) * 1000

    output = io.StringIO()
    with httpx.Client(base_url="http://127.0.0.1:8001", timeout=60) as client, contextlib.redirect_stdout(output):
        start = time.perf_counter()
        with ThreadPoolExecutor(at_once) as pool:
            results = list(pool.map(visit, enumerate(paths)))
        seconds = time.perf_counter() - start

    logs = [json.loads(line) for line in output.getvalue().splitlines() if line.startswith("{")]
    times = quantiles([ms for _, ms in results], n=20)
    print(f"\n{name}: {len(paths)} requests, {at_once} at once, {seconds:.1f}s")
    print(f"  p50 {times[9]:.0f} ms, p95 {times[18]:.0f} ms, statuses {dict(Counter(status for status, _ in results))}")
    print(f"  GitHub calls {sum(line.get('github_calls', 0) for line in logs)}, Redis commands {redis_commands - commands_before}")


if __name__ == "__main__":
    start_redis(5002)
    os.environ["GITHUB_TOKEN"] = "fake"
    db.Redis = CountedRedis  # type: ignore[misc]
    github.httpx = FakeGitHub  # type: ignore[assignment]

    server = uvicorn.Server(uvicorn.Config(app, port=8001, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)

    run("One new recap, many visitors", ["/users/popular/recap"] * 100, at_once=40)
    run("Saved recap", ["/users/popular/recap"] * 1000, at_once=20)
    run("Saved recap, signed in", ["/users/popular/recap"] * 100, at_once=20, signed_in=True)
    run("Many new recaps, many visitors", [f"/users/new-{i}/recap" for i in range(60)], at_once=20)
    run("One greedy visitor", [f"/users/greedy-{i}/recap" for i in range(200)], at_once=20, one_visitor=True)
