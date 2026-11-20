"""Missed pickups pause online booking (the president's ask, decided 18 Nov).

3 missed pickups in the last 12 months pause online booking. Walk-ins still work,
so nobody is refused food: walk-ins only take food nobody booked, so they waste
nothing. The pause ends when a volunteer turns online booking back on at the
counter, after a short chat, or by itself when the oldest miss is a year old.

Rolling 12 months: each miss counts for 365 days after its pickup day, then drops
off. Not counted from when the account was made: two students with the same misses
would get very different pauses depending on that date (docs/explainers/no-shows-plan.html).

Only the date of each miss is kept (models MissedPickup), because booking details
are deleted after 90 days (P7). A miss from before this rule started isn't counted:
nobody was told about it then.

Plain Python with a database session, like the other services. The routes commit.
Locks: the student first, as everywhere (services/locks.py).
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.models import AuditLog, Booking, MissedPickup, PickupDay, Settings, Staff, Student
from app.problems import NotFound, Problem
from app.services import locks
from app.services.pickup_days import NEWFOUNDLAND, say_day


class NotPaused(Problem):
    """Turning online booking back on for a student whose booking isn't paused."""

    status_code = 409


@dataclass
class Standing:
    """Where a student stands with missed pickups, now."""

    # Misses counted now: in the window, not excused or forgiven.
    count: int
    # This many pause online booking. 0: the rule is off.
    limit: int
    last_missed_on: date | None
    # The day online booking comes back by itself, if it's paused.
    back_on: date | None

    @property
    def paused(self) -> bool:
        return self.limit > 0 and self.count >= self.limit


def _today(now: datetime) -> date:
    return now.astimezone(NEWFOUNDLAND).date()


def counted_dates(db: Session, student_id: int, settings: Settings, now: datetime) -> list[date]:
    """The days of the misses that count now, oldest first.

    A miss counts for the window's days after it: with 365, one on 8 February 2027
    counts until 7 February 2028, and drops off on 8 February 2028.
    """
    first_counted = _today(now) - timedelta(days=settings.no_show_window_days - 1)
    return list(
        db.scalars(
            select(MissedPickup.missed_on)
            .where(
                MissedPickup.student_id == student_id,
                MissedPickup.missed_on >= first_counted,
                MissedPickup.excused_at.is_(None),
                MissedPickup.forgiven_at.is_(None),
            )
            .order_by(MissedPickup.missed_on)
        )
    )


def standing(db: Session, student_id: int, settings: Settings, now: datetime) -> Standing:
    dates = counted_dates(db, student_id, settings, now)
    limit = settings.no_show_limit
    paused = limit > 0 and len(dates) >= limit
    # Back on once enough of the oldest have dropped off to be under the limit again.
    # Example: 3 misses, limit 3: when the oldest is a year old.
    back_on = dates[len(dates) - limit] + timedelta(days=settings.no_show_window_days) if paused else None
    return Standing(count=len(dates), limit=limit, last_missed_on=dates[-1] if dates else None, back_on=back_on)


def _pickups(count: int) -> str:
    return "1 pickup" if count == 1 else f"{count} pickups"


def paused_saying(now_standing: Standing) -> str:
    """Why online booking is paused, for the student, in words."""
    return (
        f"Online booking is paused because you've missed {_pickups(now_standing.count)} in the last 12 months. "
        "You can still come as a walk-in during pickup hours. Online booking will be available again on "
        f"{say_day(now_standing.back_on)}. To book online sooner, please visit the counter and speak with a volunteer."
    )


def why_paused(db: Session, student: Student, settings: Settings, now: datetime) -> str | None:
    """Why this student can't book online right now, or None. Checked before holding and at Book."""
    if settings.no_show_limit == 0:
        return None
    now_standing = standing(db, student.id, settings, now)
    return paused_saying(now_standing) if now_standing.paused else None


def student_saying(now_standing: Standing) -> tuple[str, str] | None:
    """What the booking page says about missed pickups, and how strongly: note, warning or paused.

    Told before it happens, so it's fair: the point is fewer wasted bags, not catching people out.
    """
    if now_standing.limit == 0 or now_standing.count == 0:
        return None
    if now_standing.paused:
        return "paused", paused_saying(now_standing)
    if now_standing.count == now_standing.limit - 1:
        return (
            "warning",
            f"You've missed {_pickups(now_standing.count)} in the last 12 months. One more will pause online booking, "
            "but you can still come as a walk-in. If you can't make it, please cancel before booking closes.",
        )
    return (
        "note",
        f"You missed your pickup on {say_day(now_standing.last_missed_on)}. Missed pickups count for 12 months, "
        f"and {now_standing.limit} will pause online booking. If you can't make it, please cancel before booking closes.",
    )


# ---------- noting a miss, and undoing it ----------


def note_missed(db: Session, booking: Booking) -> None:
    """The bag became a no-show (the no-show job, or a fix): the miss is noted, once."""
    if db.scalar(select(MissedPickup.id).where(MissedPickup.booking_id == booking.id)) is not None:
        return
    missed_on = db.scalar(select(PickupDay.pickup_date).where(PickupDay.id == booking.pickup_day_id))
    db.add(MissedPickup(student_id=booking.student_id, booking_id=booking.id, missed_on=missed_on))
    db.flush()


def unnote_missed(db: Session, booking: Booking) -> None:
    """The bag was picked up after all (Fix a pickup): it was never a miss."""
    db.execute(delete(MissedPickup).where(MissedPickup.booking_id == booking.id))


def state_of(db: Session, booking: Booking, settings: Settings) -> str | None:
    """For Fix a pickup: "counts", "excused" or "forgiven", or None (not a miss, or the rule is off)."""
    if booking.status != "no_show" or settings.no_show_limit == 0:
        return None
    row = db.scalar(select(MissedPickup).where(MissedPickup.booking_id == booking.id))
    if row is None:
        return None
    if row.excused_at is not None:
        return "excused"
    return "forgiven" if row.forgiven_at is not None else "counts"


# ---------- staff: excusing one, and turning booking back on ----------


def excuse(db: Session, booking_id: int, excused: bool, staff: Staff, now: datetime) -> None:
    """A coordinator excuses a miss for a good reason (sick, an emergency), or counts it again.

    The bag stays a no-show in the weekly totals: only the pause leaves it out.
    """
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise NotFound("That bag couldn't be found. Please reload the page.")
    locks.student(db, booking.student_id)
    row = db.scalar(select(MissedPickup).where(MissedPickup.booking_id == booking_id))
    if booking.status != "no_show" or row is None:
        raise Problem(f"Bag {booking.code} isn't a missed pickup that counts, so there's nothing to excuse.")
    if row.forgiven_at is not None:
        raise Problem(f"Bag {booking.code} no longer counts, because online booking was turned back on at the counter.")
    if (row.excused_at is not None) == excused:
        return
    row.excused_at = now if excused else None
    action = "excused_no_show" if excused else "counted_no_show_again"
    db.add(AuditLog(at=now, staff_id=staff.id, action=action, student_id=booking.student_id, booking_id=booking.id))
    db.flush()


def turn_booking_back_on(db: Session, student: Student, settings: Settings, staff: Staff, now: datetime) -> int:
    """A volunteer turns online booking back on at the counter, after a short chat.

    Every miss so far stops counting, so the student starts from 0. Logged with
    who did it. Returns how many misses stopped counting.
    """
    locks.student(db, student.id)
    if not standing(db, student.id, settings, now).paused:
        raise NotPaused("Online booking isn't paused for this student.")
    forgiven = db.execute(
        update(MissedPickup)
        .where(
            MissedPickup.student_id == student.id,
            MissedPickup.excused_at.is_(None),
            MissedPickup.forgiven_at.is_(None),
        )
        .values(forgiven_at=now)
        .execution_options(synchronize_session=False)
    ).rowcount
    db.add(AuditLog(at=now, staff_id=staff.id, action="turned_booking_back_on", student_id=student.id))
    db.flush()
    return forgiven


# ---------- tidying up ----------


def tidy(db: Session, settings: Settings, now: datetime) -> int:
    """Delete the misses that stopped counting a while ago: older than the window. Returns how many."""
    first_counted = _today(now) - timedelta(days=settings.no_show_window_days - 1)
    return db.execute(delete(MissedPickup).where(MissedPickup.missed_on < first_counted)).rowcount
