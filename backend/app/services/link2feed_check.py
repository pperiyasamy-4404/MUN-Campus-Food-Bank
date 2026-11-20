"""Checking a student with Link2Feed before they choose a time (rules L10, L11).

On the booking page, before the times:
1. The student types their MCP.
2. Link2Feed says who has it. The MUN number on that record must be the one this
   student logged in with (L10). If it isn't, or nobody has that MCP, the words
   are the same, and it counts as a wrong try: 5 per 15 minutes, like passwords.
   So nobody can type someone else's MCP to find out whether they use a food bank.
3. Link2Feed says their last visit, at any food bank in St. John's. With the
   pickup gap, that's the first date they can book (L11).
4. The route gives the page a pass for 2 hours (security/link2feed_pass.py).
   Holding a time needs it.

The MCP is used here and forgotten: never saved, never logged, never sent back (L2).
"""

import hmac
import re
from datetime import date, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.link2feed import Link2Feed
from app.models import Booking, PickupDay, Student
from app.problems import Problem
from app.security.keyed_hash import id_hash, keyed_hash
from app.security.wrong_tries import count_wrong_try, forget_wrong_tries, wait_until
from app.services.accounts import TooManyTries
from app.services.settings import food_bank_settings

NO_MATCH = (
    "This MCP number doesn't match our records. Please check the number on your MCP card and try again. "
    "If it's correct, please visit the food bank counter."
)


class NoMatch(Problem):
    """The same words whether nobody has that MCP or someone else does (L10)."""


def check(db: Session, student: Student, mcp: str, link2feed: Link2Feed, now: datetime) -> date | None:
    """Check the student with Link2Feed. Returns the first date their visits allow, or None if any date.

    NoMatch if the MCP isn't theirs, TooManyTries after 5 wrong ones in 15 minutes.
    The caller commits: a right MCP clears earlier slips.
    """
    settings = food_bank_settings(db)
    # Counted per student, not per MCP: it's the logged-in student who's trying numbers.
    counted_under = keyed_hash("mcp-tries", str(student.id))
    next_try_at = wait_until(db, counted_under, settings, now)
    if next_try_at is not None:
        raise TooManyTries(next_try_at, now)

    client = link2feed.find_by_mcp(mcp)
    if client is None or not _same_mun_number(client.mun_number, student):
        count_wrong_try(db, counted_under, now)
        raise NoMatch(NO_MATCH)
    forget_wrong_tries(db, counted_under)
    save_waiting_visits(db, link2feed, student.id, client.client_id)
    return visits_allow(db, link2feed, client.client_id)


def save_waiting_visits(db: Session, link2feed: Link2Feed, student_id: int, client_id: str) -> int:
    """Pickups fixed after the day, waiting for the student's MCP (L14), saved in Link2Feed
    now, with their real dates. Called whenever the student's MCP is typed and matches:
    booking, a hand-over, a walk-in. Returns how many.

    Marked saved first, then sent: a fix back to a no-show at the same moment either
    waits for this, then can't undo it, or went first, and this doesn't send it. If
    Link2Feed refuses, the caller's transaction is undone, and they stay waiting.
    """
    marked = db.execute(
        update(Booking)
        .where(Booking.student_id == student_id, Booking.link2feed_visit == "waiting")
        .values(link2feed_visit="saved")
        .returning(Booking.pickup_day_id)
    ).scalars().all()
    for pickup_date in db.scalars(select(PickupDay.pickup_date).where(PickupDay.id.in_(marked)).order_by(PickupDay.pickup_date)):
        link2feed.save_visit(client_id, pickup_date)
    return len(marked)


def visits_allow(db: Session, link2feed: Link2Feed, client_id: str) -> date | None:
    """The first date their last visit at any food bank allows, with the pickup gap (L11). None if any date."""
    last_visit = link2feed.last_visit(client_id)
    return None if last_visit is None else last_visit + timedelta(days=food_bank_settings(db).pickup_gap_days)


def _same_mun_number(on_record: str | None, student: Student) -> bool:
    """Our database only has the student's ID number as a keyed hash (P2), so the
    number on the Link2Feed record is hashed the same way and the two compared.

    A record with no MUN number never matches (question P1): the student comes to
    the counter, and a volunteer adds it in Link2Feed (L9).
    """
    digits = _digits(on_record)
    if len(digits) != 9:
        return False
    return hmac.compare_digest(id_hash(digits), student.id_hash)


def _digits(on_record: str | None) -> str:
    """The MUN number on a Link2Feed record, digits only: '2023 12345' is 202312345."""
    return re.sub(r"\D", "", on_record or "")


# ---------- at the counter (L12, L15) ----------

# At a hand-over the student was checked when they booked, so it's most likely a typo (20 Nov).
HAND_OVER_NO_MATCH = "The MCP number doesn't match this student's record. Check both cards and try again."
# A walk-in may be a first-timer who isn't registered yet (L4).
COUNTER_NO_MATCH = f"{HAND_OVER_NO_MATCH} If they aren't registered yet, register them first."


def match_at_counter(link2feed: Link2Feed, id_number: str, mcp: str, no_match: str = COUNTER_NO_MATCH) -> str:
    """The student is at the counter with both cards: the MCP's Link2Feed record must
    have the number on their MUN card (L12, L15). Returns Link2Feed's number for them,
    to save the visit with (L13). Like the MCP, it's used and forgotten (L2).

    Not counted as wrong tries, unlike the booking page: the volunteer is logged in,
    has both cards in their hand, and already looks people up in Link2Feed every day.
    """
    client = link2feed.find_by_mcp(mcp)
    if client is None or not hmac.compare_digest(_digits(client.mun_number), id_number):
        raise Problem(no_match)
    return client.client_id
