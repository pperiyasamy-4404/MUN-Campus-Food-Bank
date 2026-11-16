"""The upcoming pickup days and their slots. Read only: nothing here changes the database."""

import threading
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import config
from app.deps import DB, Now
from app.models import PickupDay, PickupHours, Slot
from app.services.booking import places_held
from app.services.pickup_days import NEWFOUNDLAND, BookingStatus, booking_status, say_time

router = APIRouter(prefix="/api")


class SlotOut(BaseModel):
    id: int
    starts_at: datetime
    # A place not booked and not held by a student who is choosing food right now.
    # Only free or taken, never how many (review X3c, 14 Nov): anyone can read this
    # list without logging in, and "2 places left" would let them count bookings.
    free: bool


class PickupDayOut(BaseModel):
    pickup_date: date
    booking_opens_at: datetime
    booking_closes_at: datetime
    booking_status: BookingStatus
    # Seconds until booking opens, by the server's clock, for the page's countdown.
    # 0 once it has opened. The page counts down from this, not from the phone's
    # own clock, which may be wrong (13 Nov).
    seconds_until_booking_opens: int
    closed_reason: str | None
    # Pickup hours: walk-ins are served then, even once booking is over (UX review B9, 15 Nov).
    pickup_starts_at: datetime
    pickup_ends_at: datetime
    slots: list[SlotOut]


class WeeklyHours(BaseModel):
    # 1 is Monday.
    weekday: int
    day: str
    starts: str
    ends: str


WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@router.get("/pickup-hours")
def weekly_pickup_hours(db: DB) -> list[WeeklyHours]:
    """The weekly hours from the settings, for the footer on every page (15 Nov).

    From the settings, not written into the page, so the footer changes when the
    coordinator changes the hours. Anyone can read it: the food bank's hours are public.
    """
    return [
        WeeklyHours(
            weekday=hours.weekday,
            day=WEEKDAY_NAMES[hours.weekday - 1],
            starts=say_time(hours.starts_at),
            ends=say_time(hours.ends_at),
        )
        for hours in db.scalars(select(PickupHours).order_by(PickupHours.weekday))
    ]


@router.get("/pickup-days")
def upcoming_pickup_days(db: DB, now: Now) -> list[PickupDayOut]:
    """Today's pickup day, if there is one, and every one after it.

    Times go out in Newfoundland time, like 2026-11-09T15:30:00-03:30 (T1).
    A slot is free unless its bookings and holds that haven't run out fill it (S8).
    """
    read = _as_read(db, now)
    return [
        PickupDayOut(
            pickup_date=day.pickup_date,
            booking_opens_at=day.booking_opens_at.astimezone(NEWFOUNDLAND),
            booking_closes_at=day.booking_closes_at.astimezone(NEWFOUNDLAND),
            # Worked out from this moment, never kept: booking opening at 5:00 pm shows at once.
            booking_status=booking_status(day, now),
            seconds_until_booking_opens=max(0, int((day.booking_opens_at - now).total_seconds())),
            closed_reason=day.closed_reason,
            pickup_starts_at=day.pickup_starts_at.astimezone(NEWFOUNDLAND),
            pickup_ends_at=day.pickup_ends_at.astimezone(NEWFOUNDLAND),
            slots=read.slots_by_day[day.id],
        )
        for day in read.days
    ]


# ---------- what the database said, kept for a second (review H6, 14 Nov) ----------
#
# At 5 pm hundreds of phones ask for the times at the same moment, and every page
# asks again every 20 seconds (review S-2). In the load test this address took 3 to
# 6 seconds at the slowest, waiting at the door for a database connection, not for
# slow SQL. Now the database is read at most once a second in each server process,
# and everyone asking in that second shares the answer. Only what the database said
# is kept. The status and the countdown are worked out for each request.
#
# The catch: "Free" can be up to a second old. Holding a time that was taken in
# that second already gets "Someone else just took that time" (409), as before.


@dataclass(frozen=True)
class _Day:
    """What booking_status() and the answer need from a PickupDay, read once."""

    id: int
    pickup_date: date
    booking_opens_at: datetime
    booking_closes_at: datetime
    closed_at: datetime | None
    closed_reason: str | None
    pickup_starts_at: datetime
    pickup_ends_at: datetime


@dataclass(frozen=True)
class _Read:
    today: date
    read_at: float
    days: list[_Day]
    slots_by_day: dict[int, list[SlotOut]]


_kept: _Read | None = None
_lock = threading.Lock()


def _seconds() -> float:
    """A clock that only goes forward, for "a second ago". The tests set it."""
    return time.monotonic()


def forget_kept() -> None:
    global _kept
    with _lock:
        _kept = None


def _as_read(db: Session, now: datetime) -> _Read:
    """The days and slots from the database, or as read less than a second ago today.

    Locked, so at 5 pm one request reads and the others wait a moment for its answer,
    instead of all asking the database at once.
    """
    global _kept
    today = now.astimezone(NEWFOUNDLAND).date()
    with _lock:
        kept = _kept
        if kept is not None and kept.today == today and _seconds() - kept.read_at < config.pickup_days_kept_seconds:
            return kept
        _kept = _read_now(db, now, today)
        return _kept


def _read_now(db: Session, now: datetime, today: date) -> _Read:
    days = db.scalars(
        select(PickupDay).where(PickupDay.pickup_date >= today).order_by(PickupDay.pickup_date)
    ).all()

    # One query for all the slots, not one per day.
    slots_by_day: dict[int, list[SlotOut]] = defaultdict(list)
    slots = db.scalars(
        select(Slot).where(Slot.pickup_day_id.in_([day.id for day in days])).order_by(Slot.starts_at)
    ).all()
    held = places_held(db, [slot.id for slot in slots], now)
    for slot in slots:
        slots_by_day[slot.pickup_day_id].append(
            SlotOut(
                id=slot.id,
                starts_at=slot.starts_at.astimezone(NEWFOUNDLAND),
                free=slot.capacity - slot.booked_count - held.get(slot.id, 0) > 0,
            )
        )
    return _Read(
        today=today,
        read_at=_seconds(),
        days=[
            _Day(
                day.id,
                day.pickup_date,
                day.booking_opens_at,
                day.booking_closes_at,
                day.closed_at,
                day.closed_reason,
                day.pickup_starts_at,
                day.pickup_ends_at,
            )
            for day in days
        ],
        slots_by_day=slots_by_day,
    )
