"""Every row lock the services take, in one place, in one order (review M1, 15 Nov).

The order, everywhere:

    0. a staff account, or the settings row (they never mix with the rest)
    1. the student
    2. the pickup day
    3. slots, lowest id first
    4. the student's hold, or a booking
    5. food (varieties), lowest id first

Two transactions that lock rows in the same order can't each end up waiting for
a row the other holds (a deadlock). Before this file, each service wrote its own
SELECT ... FOR UPDATE, and the order was only a comment. The load test found the
one place it was broken (a booking's substitutes locked after its food, 13 Nov).

Now each lock goes through a function here, and each says its level. With
`check_order` on (the tests turn it on), taking a lower level after a higher one
in the same transaction raises LockOrderBroken, and so do slots or food out of id
order. Locking a row again that this transaction already holds is always fine:
PostgreSQL already holds it, so nothing new can wait. Off in the live app: the
order is the same, only the checking costs nothing.

Every function reads the row again from the database (populate_existing), so
what's checked after the lock is what's really there now.
"""

from collections.abc import Iterable

from sqlalchemy import event, select
from sqlalchemy.orm import Session, SessionTransaction

from app.models import Booking, Hold, PickupDay, Settings, Slot, Staff, Student, Variety

STAFF_OR_SETTINGS, STUDENT, DAY, SLOT, HOLD_OR_BOOKING, FOOD = range(6)
_NAMES = {0: "a staff account or the settings", 1: "the student", 2: "the day", 3: "a slot", 4: "a hold or booking", 5: "food"}
# Within these levels, several rows are locked lowest id first.
_LOWEST_ID_FIRST = {STAFF_OR_SETTINGS, SLOT, FOOD}

# The tests turn this on (tests/conftest.py).
check_order = False


class LockOrderBroken(AssertionError):
    """A lock taken out of order: two transactions doing this could deadlock."""


def _taking(db: Session, level: int, table: str, ids: Iterable[int]) -> None:
    # A test that plays several people in one transaction turns it off for that session.
    if not check_order or not db.info.get("check_locks", True):
        return
    held: set[tuple[str, int]] = db.info.setdefault("locks_held", set())
    new = sorted(row_id for row_id in ids if (table, row_id) not in held)
    if not new:
        return
    highest = db.info.get("lock_level", -1)
    if level < highest:
        raise LockOrderBroken(f"Locked {_NAMES[level]} after {_NAMES[highest]}: {table} {new}")
    last = db.info.get("lock_last_id", {}).get((level, table))
    if level in _LOWEST_ID_FIRST and level == highest and last is not None and new[0] < last:
        raise LockOrderBroken(f"Locked {table} {new[0]} after {table} {last}: lowest id first")
    db.info["lock_level"] = level
    db.info.setdefault("lock_last_id", {})[(level, table)] = new[-1]
    held.update((table, row_id) for row_id in new)


def forget(db: Session) -> None:
    """Start the checking again, as at the start of a transaction."""
    for key in ("locks_held", "lock_level", "lock_last_id"):
        db.info.pop(key, None)


@event.listens_for(Session, "after_transaction_end")
def _forget_locks(db: Session, transaction: SessionTransaction) -> None:
    """A transaction's locks end with it, so the checking starts again."""
    if transaction.parent is None:
        forget(db)


# ---------- 0. staff accounts and the settings ----------


def staff(db: Session, staff_ids: Iterable[int]) -> list[Staff]:
    ids = sorted(set(staff_ids))
    _taking(db, STAFF_OR_SETTINGS, "staff", ids)
    return list(
        db.scalars(
            select(Staff).where(Staff.id.in_(ids)).order_by(Staff.id).with_for_update().execution_options(populate_existing=True)
        )
    )


def settings(db: Session) -> Settings | None:
    _taking(db, STAFF_OR_SETTINGS, "settings", [1])
    return db.scalar(select(Settings).where(Settings.id == 1).with_for_update().execution_options(populate_existing=True))


# ---------- 1. the student ----------


def student(db: Session, student_id: int) -> Student | None:
    _taking(db, STUDENT, "students", [student_id])
    return db.scalar(
        select(Student).where(Student.id == student_id).with_for_update().execution_options(populate_existing=True)
    )


# ---------- 2. the pickup day ----------


def day(db: Session, day_id: int) -> PickupDay | None:
    _taking(db, DAY, "pickup_days", [day_id])
    return db.scalar(
        select(PickupDay).where(PickupDay.id == day_id).with_for_update().execution_options(populate_existing=True)
    )


def day_on(db: Session, pickup_date) -> PickupDay | None:
    """The day with this date, locked. Its id isn't known until it's found, so it's found first."""
    found = db.scalar(select(PickupDay.id).where(PickupDay.pickup_date == pickup_date))
    return None if found is None else day(db, found)


# ---------- 3. slots ----------


def slot(db: Session, slot_id: int) -> Slot | None:
    _taking(db, SLOT, "slots", [slot_id])
    return db.scalar(select(Slot).where(Slot.id == slot_id).with_for_update().execution_options(populate_existing=True))


def slots_of_day(db: Session, day_id: int) -> list[Slot]:
    ids = list(db.scalars(select(Slot.id).where(Slot.pickup_day_id == day_id).order_by(Slot.id)))
    _taking(db, SLOT, "slots", ids)
    return list(
        db.scalars(
            select(Slot)
            .where(Slot.pickup_day_id == day_id)
            .order_by(Slot.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )


# ---------- 4. the student's hold, or a booking ----------


def hold(db: Session, student_id: int) -> Hold | None:
    _taking(db, HOLD_OR_BOOKING, "holds", [student_id])
    return db.scalar(
        select(Hold).where(Hold.student_id == student_id).with_for_update().execution_options(populate_existing=True)
    )


def booking(db: Session, booking_id: int) -> Booking | None:
    _taking(db, HOLD_OR_BOOKING, "bookings", [booking_id])
    return db.scalar(
        select(Booking).where(Booking.id == booking_id).with_for_update().execution_options(populate_existing=True)
    )


def upcoming_bookings_of_day(db: Session, day_id: int, statuses: Iterable[str]) -> list[Booking]:
    wanted = list(statuses)
    ids = list(
        db.scalars(select(Booking.id).where(Booking.pickup_day_id == day_id, Booking.status.in_(wanted)).order_by(Booking.id))
    )
    _taking(db, HOLD_OR_BOOKING, "bookings", ids)
    return list(
        db.scalars(
            select(Booking)
            .where(Booking.id.in_(ids), Booking.status.in_(wanted))
            .order_by(Booking.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )


# ---------- 5. food ----------


def food(db: Session, variety_ids: Iterable[int], only_kept: Iterable[int] = ()) -> dict[int, Variety]:
    """Lock food, lowest id first, and read its stock again. Returns the varieties by id.

    only_kept: varieties that are only kept from being deleted, not changed, like a
    booking's substitutes (U3: they aren't reserved, so other students can still
    book them). A light lock (FOR KEY SHARE), taken in the same lowest-id-first
    walk as the others, which is what stopped the substitute deadlock (13 Nov).
    """
    changing = set(variety_ids)
    light = set(only_kept) - changing
    found: dict[int, Variety] = {}
    for variety_id in sorted(changing | light):
        _taking(db, FOOD, "varieties", [variety_id])
        if variety_id in light:
            db.scalar(select(Variety.id).where(Variety.id == variety_id).with_for_update(read=True, key_share=True))
            continue
        variety = db.scalar(
            select(Variety).where(Variety.id == variety_id).with_for_update().execution_options(populate_existing=True)
        )
        if variety is not None:
            found[variety_id] = variety
    return found
