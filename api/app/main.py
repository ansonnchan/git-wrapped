import hmac
import json
import os
import time
from collections.abc import Awaitable, Callable
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from datetime import UTC, date, datetime
from typing import Annotated, Any

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends, FastAPI, Header, HTTPException, Path, Request, Response
from fastapi.responses import JSONResponse
from mangum import Mangum

from app import cache, github, limits, log
from app.activity import build_activity
from app.recap import Period, build_recap, get_period

app = FastAPI(title="Git Wrapped")
handler = Mangum(app, lifespan="off")  # what lambda calls

Username = Annotated[str, Path(pattern=r"^[A-Za-z0-9-]{1,39}$")]


@app.middleware("http")
async def handle_request(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    # only our website may call the api, which also means its x-visitor-ip can be trusted
    secret = os.environ["API_SECRET"]  # empty when running locally
    if secret and not hmac.compare_digest(request.headers.get("x-api-secret", "").encode(), secret.encode()):
        return JSONResponse({"detail": "forbidden"}, 403)

    address = request.headers.get("x-visitor-ip") or (request.client.host if request.client else "")
    limits.visitor.set(limits.visitor_key(address))
    counts: dict[str, int] = {}
    log.counts.set(counts)

    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        # the route instead of the full path, so usernames are not logged
        route = getattr(request.scope.get("route"), "path", "unknown")
        ms = round((time.perf_counter() - start) * 1000)
        print(json.dumps({"route": route, "status": status, "ms": ms, **counts}), flush=True)


def get_today() -> date:
    return datetime.now(UTC).date()


Today = Annotated[date, Depends(get_today)]


def requested_period(today: Today, year: int | None = None, month: int | None = None) -> Period:
    # a recap comes out in december, so open on last year until then
    default_year = today.year if today.month == 12 else today.year - 1
    try:
        return get_period(default_year if year is None else year, month, today)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


RequestedPeriod = Annotated[Period, Depends(requested_period)]


@app.exception_handler(github.UserNotFound)
def user_not_found(request: Request, error: github.UserNotFound) -> JSONResponse:
    return JSONResponse({"detail": "user not found"}, 404)


@app.exception_handler(github.SignInExpired)
def sign_in_expired(request: Request, error: github.SignInExpired) -> JSONResponse:
    return JSONResponse({"detail": "sign in again"}, 401)


@app.exception_handler(github.GitHubError)
def github_failed(request: Request, error: github.GitHubError) -> JSONResponse:
    print(f"GitHub failed: {error}")
    return JSONResponse({"detail": "could not get data from GitHub"}, 502)


@app.exception_handler(github.GitHubPaused)
def github_paused(request: Request, error: github.GitHubPaused) -> JSONResponse:
    return JSONResponse({"detail": "too busy for new recaps right now, try again later"}, 503, {"Retry-After": "60"})


@app.exception_handler(limits.TooManyRequests)
def too_many_requests(request: Request, error: limits.TooManyRequests) -> JSONResponse:
    detail = "you've opened a lot of new recaps, try again in a minute"
    return JSONResponse({"detail": detail}, 429, {"Retry-After": str(limits.SECONDS_PER_TOKEN)})


@app.exception_handler(cache.StillFetching)
def still_fetching(request: Request, error: cache.StillFetching) -> JSONResponse:
    return JSONResponse({"detail": "still getting this recap, try again soon"}, 503, {"Retry-After": "5"})


# without the database there is no lock or cache, so do not fall back to calling github directly
@app.exception_handler(BotoCoreError)
@app.exception_handler(ClientError)
def database_failed(request: Request, error: Exception) -> JSONResponse:
    print(f"DynamoDB failed: {type(error).__name__}")
    return JSONResponse({"detail": "something went wrong, try again soon"}, 503, {"Retry-After": "5"})


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def get_user(username: str) -> dict[str, Any]:
    return cache.get_or_fetch(f"user#{username.lower()}", cache.DAY, lambda: github.fetch_user(username))


@app.get("/users/{username}/recap")
def recap(
    username: Username, period: RequestedPeriod, today: Today, x_github_token: Annotated[str | None, Header()] = None
) -> dict[str, Any]:
    user = get_user(username)

    def fetch() -> dict[str, Any]:
        data = github.fetch_recap(user["id"], period)
        result = build_recap(user["id"], data["current"], data["previous"], period)
        result["updated_at"] = now()
        result["nearest_active_year"] = None
        if period.month is None and result["totals"]["contributions"] == 0:
            result["nearest_active_year"] = github.fetch_nearest_active_year(
                user["id"], period.start.year, user["years"]
            )
        return result

    key = f"recap#{user['id']}#{period.name}"

    def get_public() -> dict[str, Any]:
        return cache.get_or_fetch(key, cache.lifetime(period, today), fetch)

    if not x_github_token:
        return {"user": user, "includes_private": False, "private_failed": False, **get_public()}

    def fetch_private() -> dict[str, Any]:
        limits.spend_token()
        return github.fetch_recap(user["id"], period, x_github_token)

    # ask for both at once, since each can take seconds. never save the private one
    with ThreadPoolExecutor(1) as pool:
        waiting = pool.submit(copy_context().run, fetch_private)
        public = get_public()
    try:
        data = waiting.result()
    except (github.GitHubError, github.UserNotFound, limits.TooManyRequests) as error:
        # the public recap is still fine, so show that
        print(f"private recap failed: {type(error).__name__}")
        return {"user": user, "includes_private": False, "private_failed": True, **public}
    if not data["isViewer"]:  # the token is someone else's
        return {"user": user, "includes_private": False, "private_failed": False, **public}
    private = build_recap(user["id"], data["current"], data["previous"], period, public["totals"])
    private |= {"updated_at": now(), "nearest_active_year": public["nearest_active_year"]}
    # everyone they are ranked against only has public numbers
    private["rankings"] = public["rankings"]
    return {"user": user, "includes_private": True, "private_failed": False, **private}


# separate from the recap because it is slower
@app.get("/users/{username}/activity")
def activity(username: Username, period: RequestedPeriod, today: Today) -> dict[str, Any]:
    user = get_user(username)
    return cache.get_or_fetch(
        f"activity#{user['id']}#{period.name}",
        cache.lifetime(period, today),
        lambda: {**build_activity(github.fetch_activity(user["id"], period), period), "updated_at": now()},
    )
