"""The pass a student gets when Link2Feed has checked them (rule L10), kept in a cookie.

It looks like "12.1795216800.2026-12-05.<signature>": student 12, good until that
moment (seconds since 1970), may book from 5 December (empty if any day), and a
signature made with our secret key. Holding a time needs a pass that is this
student's and hasn't run out (app/deps.py).

Why a cookie on the student's phone, and not a line in our database saying
"checked": that line would be something learnt from Link2Feed, kept (L2). The pass
says only what it must, lives 2 hours on the student's own phone, and can't be
made or changed without our key. HttpOnly, like the login cookie, so code on the
page can't read it.
"""

import hmac
from datetime import UTC, date, datetime, timedelta

from fastapi import Response

from app.config import config
from app.models import Student
from app.problems import Problem
from app.security.keyed_hash import keyed_hash

PASS_COOKIE = "link2feed_pass"
# Long enough to type the MCP before booking opens at 5 pm, and come back to it.
PASS_LIFETIME = timedelta(hours=2)

TYPE_YOUR_MCP = "Please type your MCP number first."
TYPE_IT_AGAIN = "Please type your MCP number again. The check lasts 2 hours."


class CheckAgain(Problem):
    """No pass, one that ran out, or someone else's: the page asks for the MCP again.

    428 means "do something else first", so the page can tell it from other refusals.
    """

    status_code = 428


def make_pass(student: Student, allowed_on: date | None, good_until: datetime) -> str:
    """allowed_on: the first date Link2Feed's visits allow, or None if any date."""
    body = f"{student.id}.{int(good_until.timestamp())}.{allowed_on.isoformat() if allowed_on else ''}"
    return f"{body}.{_signature(body)}"


def read_pass(link2feed_pass: str | None, student: Student, now: datetime) -> date | None:
    """The first date Link2Feed's visits allow, from this student's own pass. None if any date.

    CheckAgain if there's no pass, or it isn't one we made, or it isn't theirs, or it ran out.
    """
    body, _, signature = (link2feed_pass or "").rpartition(".")
    # compare_digest takes as long whether the first or the last character is wrong.
    if not body or not hmac.compare_digest(signature.encode(), _signature(body).encode()):
        raise CheckAgain(TYPE_YOUR_MCP)
    student_id, good_until, allowed_on = body.split(".")
    if int(student_id) != student.id:
        # Another student logged in on this phone before: their pass isn't this one's.
        raise CheckAgain(TYPE_YOUR_MCP)
    if datetime.fromtimestamp(int(good_until), UTC) <= now:
        raise CheckAgain(TYPE_IT_AGAIN)
    return date.fromisoformat(allowed_on) if allowed_on else None


def good_until_of(link2feed_pass: str | None, student: Student, now: datetime) -> datetime | None:
    """When this student's pass runs out, or None if they have no pass that works now."""
    try:
        read_pass(link2feed_pass, student, now)
    except CheckAgain:
        return None
    return datetime.fromtimestamp(int(link2feed_pass.split(".")[1]), UTC)


def set_pass_cookie(response: Response, link2feed_pass: str) -> None:
    """HttpOnly, Secure and SameSite=Strict, like the login cookie (security/sessions.py)."""
    response.set_cookie(
        PASS_COOKIE,
        link2feed_pass,
        max_age=int(PASS_LIFETIME.total_seconds()),
        httponly=True,
        secure=config.cookie_secure,
        samesite="strict",
    )


def clear_pass_cookie(response: Response) -> None:
    response.delete_cookie(PASS_COOKIE, httponly=True, secure=config.cookie_secure, samesite="strict")


def _signature(body: str) -> str:
    return keyed_hash("link2feed-pass", body)
