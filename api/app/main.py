from datetime import UTC, date, datetime
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Path, Request
from fastapi.responses import JSONResponse

from app import github
from app.activity import build_activity
from app.recap import Period, build_recap, get_period

app = FastAPI(title="GitHub Wrapped")

Username = Annotated[str, Path(pattern=r"^[A-Za-z0-9-]{1,39}$")]


def get_today() -> date:
    return datetime.now(UTC).date()


def requested_period(
    today: Annotated[date, Depends(get_today)], year: int | None = None, month: int | None = None
) -> Period:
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


@app.get("/users/{username}/recap")
def recap(username: Username, period: RequestedPeriod, month: int | None = None) -> dict[str, Any]:
    user = github.fetch_recap(username, period)
    # every year since they joined, plus any with older commits
    years = sorted(user["current"]["contributionYears"], reverse=True)
    result = build_recap(user["current"], user["previous"], period)

    nearest = None
    if month is None and result["totals"]["contributions"] == 0:
        nearest = github.fetch_nearest_active_year(username, period.start.year, years)
    return {
        "user": {"id": user["databaseId"], "login": user["login"], "avatar": user["avatarUrl"]},
        "years": years,
        "nearest_active_year": nearest,
        **result,
    }


# separate from the recap because these are slower
@app.get("/users/{username}/activity")
def activity(username: Username, period: RequestedPeriod) -> dict[str, Any]:
    return build_activity(github.fetch_activity(username, period), period)
