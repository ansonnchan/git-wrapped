import os
import time
from typing import Any

import httpx

from app import quota

RESERVE = 2500  # leave half of the 5,000 points an hour for visitors
MAX_REFUSALS = 5  # github can ban tokens that keep asking while limited


class QueryFailed(Exception):
    """Usually too much to work out at once, so try again with fewer people."""


class CrawlStopped(Exception):
    pass


def query(text: str, **variables: Any) -> dict[str, Any]:
    """Ask GitHub slowly, and wait out rate limits and lost connections."""
    refusals = 0
    while True:
        start = time.monotonic()
        try:
            response = httpx.post(
                "https://api.github.com/graphql",
                json={"query": text, "variables": variables},
                headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
                timeout=30,
            )
        except httpx.ReadTimeout as error:
            raise QueryFailed("timed out") from error
        except httpx.TransportError as error:
            print(f"no connection ({type(error).__name__}), trying again in a minute")
            time.sleep(60)
            continue
        # back-to-back requests get blocked after 30 seconds, so rest as long as each one took
        time.sleep(max(1, time.monotonic() - start))

        if response.status_code == 401:
            raise CrawlStopped("GitHub did not accept the token")
        try:
            body = response.json()
        except ValueError:
            body = {}
        errors = body.get("errors") or []
        refused = quota.is_refused(response.status_code, errors)
        wait = quota.seconds_to_pause(refused, response.headers, RESERVE)
        if refused:
            refusals += 1
            if refusals == MAX_REFUSALS:
                raise CrawlStopped("GitHub keeps refusing, so try again later")
            wait = max(wait, 60 * 2 ** (refusals - 1))
        if wait > 0:
            print(f"waiting {wait} seconds for GitHub's limits")
            time.sleep(wait)
        if refused:
            continue

        # accounts that do not exist are expected
        problems = {error.get("type") for error in errors} - {"NOT_FOUND"}
        if response.status_code != 200 or problems or not body.get("data"):
            raise QueryFailed(f"status {response.status_code}, errors {problems}")
        return body["data"]
