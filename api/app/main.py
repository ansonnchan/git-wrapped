from datetime import UTC, date, datetime
from typing import Annotated, Any

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import Depends, FastAPI, HTTPException, Path, Request
from fastapi.responses import JSONResponse

from app import cache, github
from app.activity import build_activity
from app.recap import Period, build_recap, get_period

app = FastAPI(title="GitHub Wrapped")

Username = Annotated[str, Path(pattern=r"^[A-Za-z0-9-]{1,39}$")]


def get_today() -> date:
    return datetime.now(UTC).date()


Today = Annotated[date, Depends(get_today)]


def requested_period(today: Today, year: int | None = None, month: int | None = None) -> Period:
    # the new year is nearly empty in january, so open on last year
    default_year = today.year - 1 if today.month == 1 else today.year
    try:
        return get_period(default_year if year is None else year, month, today)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


RequestedPeriod = Annotated[Period, Depends(requested_period)]


@app.exception_handler(github.UserNotFound)
def user_not_found(request: Request, error: github.UserNotFound) -> JSONResponse:
    return JSONResponse({"detail": "user not found"}, 404)


@app.exception_handler(github.GitHubError)
def github_failed(request: Request, error: github.GitHubError) -> JSONResponse:
    print(f"GitHub failed: {error}")
    return JSONResponse({"detail": "could not get data from GitHub"}, 502)


@app.exception_handler(github.GitHubPaused)
def github_paused(request: Request, error: github.GitHubPaused) -> JSONResponse:
    return JSONResponse({"detail": "too busy for new recaps right now, try again later"}, 503, {"Retry-After": "60"})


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
def recap(username: Username, period: RequestedPeriod, today: Today) -> dict[str, Any]:
    user = get_user(username)

    def fetch() -> dict[str, Any]:
        data = github.fetch_recap(user["id"], period)
        result = build_recap(data["current"], data["previous"], period)
        result["updated_at"] = now()
        result["nearest_active_year"] = None
        if period.month is None and result["totals"]["contributions"] == 0:
            result["nearest_active_year"] = github.fetch_nearest_active_year(
                user["id"], period.start.year, user["years"]
            )
        return result

    key = f"recap#{user['id']}#{period.name}"
    return {"user": user, **cache.get_or_fetch(key, cache.lifetime(period, today), fetch)}


# separate from the recap because it is slower
@app.get("/users/{username}/activity")
def activity(username: Username, period: RequestedPeriod, today: Today) -> dict[str, Any]:
    user = get_user(username)
    return cache.get_or_fetch(
        f"activity#{user['id']}#{period.name}",
        cache.lifetime(period, today),
        lambda: {**build_activity(github.fetch_activity(user["id"], period), period), "updated_at": now()},
    )
