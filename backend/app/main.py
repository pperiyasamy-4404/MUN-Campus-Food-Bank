import logging
import re
import traceback
from contextlib import asynccontextmanager
from typing import get_args
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic_core.core_schema import ErrorType

from app.config import config
from app.door import WaitAtTheDoor
from app.logfiles import ErrorLogFile
from app.problems import Problem
from app.routes import (
    accounts,
    booking,
    counter,
    days,
    fixes,
    food,
    health,
    login,
    packing,
    photos,
    pickup_days,
    pretend_inbox,
    settings,
    stock,
    totals,
)
from app.routes.photos import KEEP_A_YEAR
from app.services.accounts import TooManyTries
from app.services.photos import memory as photo_memory

errors = logging.getLogger("app.errors")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """When the server starts: write server errors to a file as well (config.error_log).

    Only for a real server (uvicorn, the demo, the load test). The tests' client
    doesn't start this, so running the tests never writes the file.
    """
    handler = None
    if config.error_log:
        # 1 MB a file, the last 5 kept, so the log can never fill the disk.
        handler = ErrorLogFile(config.error_log, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        errors.addHandler(handler)
    errors.setLevel(logging.ERROR)
    yield
    if handler is not None:
        errors.removeHandler(handler)
        handler.close()


app = FastAPI(title="Campus Food Bank", lifespan=lifespan)

# Every server address starts with /api, so the React dev server can pass
# these on to FastAPI and keep everything else for itself.
app.include_router(pickup_days.router)
app.include_router(food.router)
app.include_router(login.router)
app.include_router(accounts.router)
app.include_router(stock.router)
app.include_router(booking.router)
app.include_router(packing.router)
app.include_router(counter.router)
app.include_router(fixes.router)
app.include_router(photos.router)
app.include_router(days.router)
app.include_router(settings.router)
app.include_router(totals.router)
app.include_router(health.router)
# Until there's a real email service (app/mail.py).
app.include_router(pretend_inbox.router)


@app.exception_handler(Problem)
def person_can_fix(request: Request, problem: Problem) -> JSONResponse:
    """Something the person can fix, like a wrong password, in words they can read."""
    headers = {}
    if isinstance(problem, TooManyTries):
        # The standard way to say "wait this many seconds", for the page to count down.
        headers["Retry-After"] = str(problem.retry_after_seconds)
    return JSONResponse({"detail": problem.message}, status_code=problem.status_code, headers=headers)


@app.exception_handler(RequestValidationError)
def form_problem(request: Request, problem: RequestValidationError) -> JSONResponse:
    """What was wrong with a form, like "Enter the 9 digits on your MUN card."

    FastAPI's own answer repeats what was typed ("input"), so a mistyped ID
    number or password would come straight back in the error. This one keeps
    only where the problem is and what it is (P10).
    """
    errors = [{"loc": list(error["loc"]), "msg": plain_words(error), "type": error["type"]} for error in problem.errors()]
    return JSONResponse({"detail": errors}, status_code=422)


# Pydantic's own checks, as opposed to the messages written for each box in the routes.
PYDANTIC_CHECKS = frozenset(get_args(ErrorType))


def plain_words(error: dict) -> str:
    """The message for one box, in words a volunteer can act on (UX review B4, 15 Nov).

    Messages written for a box (like "Type a number from 0 to 999.") are kept. Pydantic's
    own, like "Input should be a valid integer, got a number with a fractional part",
    were written for developers, and reached the page as they were.
    """
    kind, limits = error["type"], error.get("ctx") or {}
    if kind not in PYDANTIC_CHECKS:
        return error["msg"]
    if kind == "missing":
        return "This field is required."
    if kind.startswith(("int_", "float_", "decimal_")):
        return "Enter a whole number." if kind.startswith("int_") else "Enter a number."
    if kind in ("greater_than_equal", "greater_than"):
        return f"Enter a number of {limits.get('ge', limits.get('gt'))} or more."
    if kind in ("less_than_equal", "less_than"):
        return f"Enter a number of {limits.get('le', limits.get('lt'))} or less."
    if kind == "string_too_short":
        return "This field is required." if limits.get("min_length") == 1 else f"Use at least {limits.get('min_length')} characters."
    if kind == "string_too_long":
        return f"Use at most {limits.get('max_length')} characters."
    if kind.startswith(("date_", "datetime_")):
        return "Enter a date."
    if kind.startswith("time_"):
        return "Enter a time, like 3:30 PM."
    if kind.startswith("bool_"):
        return "Choose yes or no."
    return "Please check this field."


@app.exception_handler(Exception)
def server_fault(request: Request, error: Exception) -> JSONResponse:
    """A bug or an outage on our side: a 500, in words, and a line in the error log.

    The log gets the address and the error, never the request's body or query,
    so never an ID number or a password (P10). Addresses never hold an ID number.
    The database's error messages leave out the values sent (db.py, hide_parameters),
    and said_safely() leaves out the database's own DETAIL lines too (review X2).

    This answer is made outside the middleware below, so it gets the safety
    headers here (review 21.1, 14 Nov).
    """
    errors.error("%s %s failed\n%s", request.method, request.url.path, said_safely(error))
    return JSONResponse(
        {"detail": "Something went wrong on our side. Please try again in a minute."},
        status_code=500,
        headers=safety_headers_for(request.url.path) | {"Cache-Control": "no-store"},
    )


def said_safely(error: BaseException) -> str:
    """The traceback, with only the first line of each error's message.

    A database error's message goes on with lines like
    'DETAIL:  Key (id_hash)=(3f9a...) already exists.' and the SQL. Those can
    name a student's ID hash, so they never reach errors.log (review X2, 14 Nov).
    What went wrong (the first line) and where (the stack) are enough to fix it.
    The stack shows lines of our code, never the values in them.
    """
    chain: list[BaseException] = []
    while error is not None and error not in chain:
        chain.append(error)
        error = error.__cause__ or (None if error.__suppress_context__ else error.__context__)
    parts = []
    for one in reversed(chain):
        frames = "".join(traceback.format_list(traceback.extract_tb(one.__traceback__)))
        first_line = (str(one).splitlines() or [""])[0]
        parts.append(f"Traceback (most recent call last):\n{frames}{type(one).__name__}: {first_line}")
    return "\n\nThe above caused:\n\n".join(parts)


# FastAPI's own pages about the addresses. Off unless config.api_docs says so.
API_DOCS = {"/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"}

# Sent with every answer. Each tells the browser to refuse a kind of attack.
SAFETY_HEADERS = {
    # Read a file as the type the server says, never guess (a photo can't turn into a script).
    "X-Content-Type-Options": "nosniff",
    # No other site may show ours inside a frame, so it can't trick someone into clicking.
    "X-Frame-Options": "DENY",
    # Links to other sites don't tell them which of our pages someone came from.
    "Referrer-Policy": "same-origin",
    # The site never uses the camera, microphone, location or payments.
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    # Scripts, styles, photos and requests only from this site; no plugins; no framing.
    # So even if someone got text onto a page, the browser wouldn't run it as a script.
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    ),
    "Cross-Origin-Opener-Policy": "same-origin",
}


CHANGES = {"POST", "PUT", "PATCH", "DELETE"}


@app.middleware("http")
async def only_from_this_site(request: Request, call_next):
    """Refuse a change (POST, PUT, PATCH, DELETE) that another website sent (review X1, 14 Nov).

    SameSite=Strict cookies stop most of these (CSRF), but "same site" means the
    same main domain: if this ever lives at foodbank.mun.ca, every other mun.ca
    page counts as the same site and the browser sends the cookie. And some
    buttons send no body at all, like cancelling a booking or switching off a
    volunteer, so "only JSON" doesn't protect them.

    Every current browser says where a request came from: Sec-Fetch-Site, or at
    least Origin on a change. Something that sends neither isn't a browser (the
    load test, a script on the server), so there's no cookie to steal a ride on.
    """
    if request.method in CHANGES and request.url.path.startswith("/api"):
        fetch_site = request.headers.get("sec-fetch-site")
        origin = request.headers.get("origin")
        this_site = f"{request.url.scheme}://{request.url.netloc}"
        if (fetch_site is not None and fetch_site != "same-origin") or (
            fetch_site is None and origin is not None and origin != this_site
        ):
            return JSONResponse({"detail": "This request was blocked for security reasons."}, status_code=403)
    return await call_next(request)


def safety_headers_for(path: str) -> dict[str, str]:
    headers = dict(SAFETY_HEADERS)
    # The docs page loads its scripts from a CDN, so it keeps FastAPI's own rules.
    if path in API_DOCS:
        del headers["Content-Security-Policy"]
    if config.cookie_secure:
        # Over https: the browser uses https for this site for a year, even if someone types http.
        headers["Strict-Transport-Security"] = "max-age=31536000"
    return headers


@app.middleware("http")
async def safety_headers(request: Request, call_next):
    if request.url.path in API_DOCS and not config.api_docs:
        return Response(status_code=404)
    response = await call_next(request)
    for name, value in safety_headers_for(request.url.path).items():
        response.headers.setdefault(name, value)
    return response


@app.middleware("http")
async def never_keep_a_copy(request: Request, call_next):
    """Answers can hold setup codes and who is logged in, so no browser or proxy
    may store a copy. Pressing Back after logging out then shows nothing private."""
    response = await call_next(request)
    # Unless the address chose its own, like a photo, which holds nothing private.
    if request.url.path.startswith("/api") and "cache-control" not in response.headers:
        response.headers["Cache-Control"] = "no-store"
    return response


PHOTO_ADDRESS = re.compile(r"/api/items/(\d+)/photo")


def photo_from_memory(scope) -> Response | None:
    """A photo this process has sent before, under the same address: ready without the
    database or a worker thread (review H1, 15 Nov). It still waits its turn at the
    door, so a burst of photos can't keep Book waiting (app/door.py says why).

    The door is the outermost layer, so the headers the middlewares inside it would
    add are added here: the same safety headers, and "keep it a year" like the route.
    """
    if scope.get("method") != "GET":
        return None
    address = PHOTO_ADDRESS.fullmatch(scope["path"])
    if address is None:
        return None
    version = parse_qs(scope["query_string"].decode("latin-1")).get("v", [None])[0]
    kept = photo_memory.get(int(address[1]), version) if version else None
    if kept is None:
        return None
    content_type, data = kept
    return Response(data, media_type=content_type, headers=safety_headers_for(scope["path"]) | KEEP_A_YEAR)


# Added last, so it's the outermost layer: a request waits here before anything else runs.
app.add_middleware(WaitAtTheDoor, places=config.db_connections, ready_answer=photo_from_memory)
