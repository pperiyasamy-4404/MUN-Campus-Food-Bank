"""The counter: handing over a packed bag, walk-ins, extras, and choices for gaps
(P5, B2, B3, E3, E4, F1, U6, W1, W3, W4).

Plain Python with a database session, like the other services. The routes in
app/routes/counter.py commit.

The counter is open on a pickup day from when booking closes (the bags are
being packed) until the no-show time. Two lines run side by side (W3): booked
bags are handed over by their code, and walk-ins choose from the shelf in
person: only that they came is recorded, not what they took (19 Nov).
Walk-ins only during pickup hours, like 3:30 to 5:30 pm (the user's answer, 9 Nov).

Locks, in the same order everywhere: the student, then the slot, then the hold
or booking, then the food from the lowest id up. Online booking takes the
student's lock too (services/booking.py). So a walk-in and an online booking
for the same student, at the same moment, can't both get past the pickup gap.
"""

import hmac
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    Booking,
    CounterItem,
    Item,
    PickupDay,
    Settings,
    Slot,
    Staff,
    Student,
    Variety,
    WalkIn,
)
from app.problems import NotFound, Problem
from app.security.keyed_hash import id_hash
from app.services import accounts, locks, missed_pickups, packing
from app.services import booking as booking_rules
from app.services.booking import Choice, TimeTaken
from app.services.pickup_days import NEWFOUNDLAND, say_clock, say_day
from app.services.settings import food_bank_settings


class NotPackedYet(Problem):
    """Only a packed bag can be picked up (B2). The page links to the bag's packing page."""

    status_code = 409


class AlreadyPickedUp(Problem):
    status_code = 409


class BookingToCancel(Problem):
    """W4: serving this walk-in cancels their booking for a later day. The page asks first."""

    status_code = 409


# ---------- which day, and when ----------


def counter_day(db: Session, now: datetime) -> PickupDay | None:
    """Today's pickup day, in Newfoundland, if today is one."""
    today = now.astimezone(NEWFOUNDLAND).date()
    return db.scalar(select(PickupDay).where(PickupDay.pickup_date == today))


def why_counter_closed(db: Session, day: PickupDay | None, now: datetime) -> str | None:
    """Why nobody can be served right now, in words. None if the counter is open."""
    if day is None:
        today = now.astimezone(NEWFOUNDLAND).date()
        upcoming = db.scalar(
            select(PickupDay.pickup_date)
            .where(PickupDay.pickup_date > today, PickupDay.closed_at.is_(None))
            .order_by(PickupDay.pickup_date)
            .limit(1)
        )
        return "Today isn't a pickup day." + (f" The next one is {say_day(upcoming)}." if upcoming else "")
    if day.closed_at is not None:
        return f"{say_day(day.pickup_date)} is closed: {day.closed_reason}"
    if now < day.booking_closes_at:
        # No full stop: the time ends in "p.m." already.
        return f"The counter opens when booking closes, at {say_clock(day.booking_closes_at)}"
    if now >= day.no_show_at:
        return f"Pickup for {say_day(day.pickup_date)} is over."
    return None


def why_walk_ins_closed(db: Session, day: PickupDay | None, now: datetime) -> str | None:
    """Why walk-ins can't be served right now, in words. None if they can.

    Only during the day's pickup hours (W3): from the moment pickup starts,
    and over the moment it ends, like booking (S5).
    """
    reason = why_counter_closed(db, day, now)
    if reason is not None:
        return reason
    hours = f"from {say_clock(day.pickup_starts_at)} to {say_clock(day.pickup_ends_at)}, during pickup hours."
    if now < day.pickup_starts_at:
        return f"Walk-ins are served {hours}"
    if now >= day.pickup_ends_at:
        return f"Walk-ins are over for today. They're served {hours}"
    return None


def _open_day(db: Session, now: datetime) -> PickupDay:
    day = counter_day(db, now)
    reason = why_counter_closed(db, day, now)
    if reason is not None:
        raise Problem(reason)
    return day


def _open_for_walk_ins(db: Session, now: datetime) -> PickupDay:
    day = counter_day(db, now)
    reason = why_walk_ins_closed(db, day, now)
    if reason is not None:
        raise Problem(reason)
    return day


# ---------- food from the shelf, within the same limits as booking (I3, I4, E3, U6) ----------


def _look_up(db: Session, variety_ids: list[int]) -> dict[int, tuple[Variety, Item]]:
    rows = db.execute(select(Variety, Item).join(Item, Item.id == Variety.item_id).where(Variety.id.in_(variety_ids)))
    return {variety.id: (variety, item) for variety, item in rows}


def _check_shelf_food(
    db: Session,
    choices: list[Choice],
    extras: list[int],
    in_bag: Counter[int],
    room: int,
    too_many: str,
    settings: Settings,
) -> dict[int, tuple[Variety, Item]]:
    """Food taken from the shelf at the counter: the limits that don't need the stock.

    in_bag counts what the student already has of each item, by item id.
    room is how many more things they can take, and too_many says why not.
    The stock is checked later, with the food locked.
    """
    chosen_ids = [choice.variety_id for choice in choices]
    if len(set(chosen_ids)) != len(chosen_ids) or len(set(extras)) != len(extras):
        raise Problem("Each kind of food can be listed once.")
    if any(choice.quantity < 1 for choice in choices):
        raise Problem("Choose at least 1 of each thing on the list.")
    found = _look_up(db, chosen_ids + extras)
    if any(variety_id not in found for variety_id in chosen_ids + extras):
        raise NotFound("Some of that food isn't on the list any more. Please reload the page.")

    for variety_id in chosen_ids + extras:
        variety, item = found[variety_id]
        if not variety.active:
            raise Problem(f"{variety.name} isn't on the list any more.")
    if sum(choice.quantity for choice in choices) > room:
        raise Problem(too_many)
    counts = Counter(in_bag)
    for choice in choices:
        variety, item = found[choice.variety_id]
        if item.is_extra:
            raise Problem(f"{item.name} is an extra: add it under Extras.")
        counts[item.id] += choice.quantity
        if counts[item.id] > settings.max_per_item:
            limit = settings.max_per_item
            raise Problem(f"{item.name}: {limit} at most, counting all its kinds together.")

    # E3: one variety of each extra item, like one bread. The database keeps this too.
    extra_items: set[int] = set()
    for variety_id in extras:
        variety, item = found[variety_id]
        if not item.is_extra:
            raise Problem(f"{variety.name} isn't an extra.")
        # A bread booked with the bag counts too (extras are booked since 15 Nov).
        if item.id in extra_items or in_bag[item.id] > 0:
            raise Problem(f"One {item.name} only: extras are one of each.")
        extra_items.add(item.id)
    return found


def _lock_food(db: Session, variety_ids: set[int]) -> None:
    """Lock the food, lowest id first, and read the stock again."""
    locks.food(db, variety_ids)


def _take_from_shelf(
    db: Session,
    found: dict[int, tuple[Variety, Item]],
    choices: list[Choice],
    extras: list[int],
    booking: Booking,
) -> None:
    """Take the food off stock (I4) and record it with the booking. The food must be locked.

    Walk-ins' food isn't recorded since 19 Nov: they choose in person (W1).
    """
    for variety_id, quantity in [(c.variety_id, c.quantity) for c in choices] + [(e, 1) for e in extras]:
        variety, item = found[variety_id]
        if not variety.has(quantity):
            raise TimeTaken(f"There's no {variety.name} left. Choose something else.")
        variety.take(quantity)
        db.add(
            CounterItem(
                booking_id=booking.id,
                variety_id=variety.id,
                item_id=item.id,
                is_extra=item.is_extra,
                quantity=quantity,
            )
        )


def _lock_student(db: Session, student_id: int) -> Student:
    return locks.student(db, student_id)


def count_pickup(student: Student, day: PickupDay) -> None:
    """The date the pickup gap counts from (F1). Kept on the account, so it covers
    walk-ins and outlives booking details deleted after the retention period (P7)."""
    if student.last_pickup_on is None or student.last_pickup_on < day.pickup_date:
        student.last_pickup_on = day.pickup_date


# ---------- handing over a booked bag (P5, B2, B3, U6) ----------


def find_bag(db: Session, code: str, now: datetime) -> Booking:
    """Today's bag with this code. The student says the code at the counter (P4)."""
    return _bag_by_code(db, _open_day(db, now), code)


def find_bag_by_card(db: Session, id_number: str, now: datetime) -> Booking:
    """Today's bag for the student with this MUN card, when they don't have their code:
    a dead phone, say (what-could-go-wrong problem 9, decided 12 Nov).

    The volunteer has the card in their hand, and handing over checks it
    anyway (P5), so this shows them nothing the code wouldn't. A student has
    at most one booking a day (uq_bookings_student_id_pickup_day_id).
    """
    day = _open_day(db, now)
    booking = db.scalar(
        select(Booking)
        .join(Student, Student.id == Booking.student_id)
        .where(Booking.pickup_day_id == day.id, Student.id_hash == id_hash(id_number))
    )
    if booking is None:
        raise NotFound(
            "There's no booking today for that card. Check the number, or serve them as a walk-in."
        )
    return booking


def _bag_by_code(db: Session, day: PickupDay, code: str) -> Booking:
    code = code.strip().upper()
    booking = db.scalar(select(Booking).where(Booking.pickup_day_id == day.id, Booking.code == code))
    if booking is None:
        raise NotFound(f"There's no bag {code} today. Check the code with the student.")
    return booking


def why_not_hand_over(booking: Booking) -> Problem | None:
    """Only a packed bag can be picked up (B2)."""
    if booking.status == "picked_up":
        # No full stop: the time ends in "p.m." already.
        return AlreadyPickedUp(f"Bag {booking.code} was picked up already, at {say_clock(booking.picked_up_at)}")
    if booking.status == "booked":
        return NotPackedYet(f"Bag {booking.code} isn't packed yet. Pack it on the Packing page, then hand it over.")
    if booking.status == "cancelled":
        return Problem(f"Booking {booking.code} was cancelled, so there's no bag to hand over.")
    if booking.status == "no_show":
        return Problem(f"Booking {booking.code} is a no-show.")
    return None


def hand_over(
    db: Session,
    code: str,
    id_number: str,
    choices: list[Choice],
    extras: list[int],
    staff: Staff,
    now: datetime,
) -> Booking:
    """The volunteer hands over a packed bag, in one transaction (P5, B3).

    1. Find today's bag by its code, then lock the student and the booking.
    2. It must be packed (B2), and the card must match the booking (P5).
    3. If the bag is short, the student fills the gaps from the shelf, within
       the same limits (U6). Extras are one of each (E3).
    4. Lock that food, lowest id first, and take it off stock.
    5. Picked up, by this volunteer (B3). The pickup gap counts from today (F1).
    """
    settings = food_bank_settings(db)
    day = _open_day(db, now)
    found_bag = _bag_by_code(db, day, code)

    # 1. The student first, then the booking.
    student = _lock_student(db, found_bag.student_id)
    booking = locks.booking(db, found_bag.id)

    # 2.
    problem = why_not_hand_over(booking)
    if problem is not None:
        raise problem
    # P5: booking online doesn't prove anything. The card does.
    if not hmac.compare_digest(student.id_hash, id_hash(id_number)):
        raise Problem(
            f"That card doesn't match bag {booking.code}. Check the code and the card. "
            "Don't hand over the bag until they match."
        )

    # 3.
    food, substitutes = packing.food_in(db, booking), packing.substitutes_of(db, booking)
    in_bag: Counter[int] = Counter()
    for thing in packing.bag_contents(food, substitutes):
        in_bag[thing.item.id] += thing.quantity
    short = len(packing.gaps(food, substitutes))
    too_many = (
        "The bag isn't short, so there's nothing to choose from the shelf. Extras go under Extras."
        if short == 0
        else f"The bag is {short} short, so they can choose {short} thing{'s' if short > 1 else ''} from the shelf."
    )
    found = _check_shelf_food(db, choices, extras, in_bag, short, too_many, settings)

    # 4.
    _lock_food(db, set(found))
    _take_from_shelf(db, found, choices, extras, booking=booking)

    # 5.
    booking.status = "picked_up"
    booking.picked_up_at = now
    booking.picked_up_by_staff_id = staff.id
    count_pickup(student, day)
    db.add(AuditLog(at=now, staff_id=staff.id, action="marked_picked_up", student_id=student.id, booking_id=booking.id))
    db.flush()
    return booking


# ---------- walk-ins (W1, W3, W4) ----------


@dataclass
class WalkInCheck:
    can_serve: bool
    # Why not, in words, like "Not yet. Their next pickup can be on Tuesday, November 10 or later."
    why_not: str | None
    # No account for this card yet: recording the walk-in makes one.
    new_account: bool
    # W4: their booking for a later day, which serving them now cancels.
    cancels: Booking | None = None
    cancels_on: date | None = None
    # Online booking paused by missed pickups (18 Nov): a volunteer can turn it back on here.
    paused: missed_pickups.Standing | None = None
    # If they're served today, their next pickup day. The "Record this walk-in?" box says it (19 Nov).
    next_pickup_on: date | None = None


def _why_not_walk_in(
    db: Session,
    student: Student,
    day: PickupDay,
    settings: Settings,
    old_system_pickup_on: date | None = None,
    link2feed_allows: date | None = None,
) -> tuple[str | None, Booking | None]:
    """Why this student can't be served as a walk-in today, and any booking it would cancel.

    The pickup gap has no exception (decided 7 Nov): one pickup every 30 days, however they come.
    A pickup in the old system, typed by the volunteer, counts too (decided 12 Nov). So does
    their last visit at any food bank, from Link2Feed (L11, L15).
    """
    allowed_on = _latest(
        booking_rules.next_pickup_allowed_on(db, student, settings),
        _after_old_system(old_system_pickup_on, settings),
        link2feed_allows,
    )
    if allowed_on is not None and day.pickup_date < allowed_on:
        return f"Not yet. Their next pickup can be on {say_day(booking_rules.first_pickup_day_from(db, allowed_on))}.", None
    upcoming = booking_rules.upcoming_booking(db, student)
    if upcoming is not None and upcoming.pickup_day_id == day.id:
        slot = db.get(Slot, upcoming.slot_id)
        # No full stop after the time: it ends in "p.m." already.
        return (
            f"They booked for today: bag {upcoming.code}, at {say_clock(slot.starts_at)} Hand over that bag instead.",
            None,
        )
    return None, upcoming


def _after_old_system(old_system_pickup_on: date | None, settings: Settings) -> date | None:
    """The first day a pickup in the old system allows, if one was typed."""
    if old_system_pickup_on is None:
        return None
    return old_system_pickup_on + timedelta(days=settings.pickup_gap_days)


def _latest(*dates: date | None) -> date | None:
    return max((d for d in dates if d is not None), default=None)


def _next_pickup_if_served(db: Session, day: PickupDay, settings: Settings) -> date:
    """Their next pickup day if they're served today: the gap counts from today (F1)."""
    return booking_rules.first_pickup_day_from(db, day.pickup_date + timedelta(days=settings.pickup_gap_days))


NEW_CARD_QUESTION = 'This card is new here. Choose their last pickup in the old system, or tick "No pickup in the old system".'


def check_walk_in(
    db: Session,
    id_number: str,
    now: datetime,
    old_system_pickup_on: date | None = None,
    old_system_answered: bool = True,
    link2feed_allows: date | None = None,
) -> WalkInCheck:
    """Can this card be served as a walk-in now? Saves nothing.

    old_system_pickup_on: their last pickup in the food bank's old system, from
    the old records (decided 12 Nov). Example: food the old way on 12 November,
    a walk-in on 19 November is refused, even with no account here yet.

    link2feed_allows: the first date their visits at every food bank allow (L15).
    With Link2Feed, the counter no longer asks about the old system: Link2Feed is it.
    """
    settings = food_bank_settings(db)
    day = _open_for_walk_ins(db, now)
    accounts.check_old_system_pickup(old_system_pickup_on, now)
    student = db.scalar(select(Student).where(Student.id_hash == id_hash(id_number)))
    if student is None and not old_system_answered:
        # A card new here: the old records are the only way to know its last pickup.
        # A card with an account isn't asked: its pickups here count (15 Nov, Prakash).
        raise accounts.OldSystemQuestion(NEW_CARD_QUESTION)
    if student is None:
        allowed_on = _latest(_after_old_system(old_system_pickup_on, settings), link2feed_allows)
        if allowed_on is not None and day.pickup_date < allowed_on:
            why_not = f"Not yet. Their next pickup can be on {say_day(booking_rules.first_pickup_day_from(db, allowed_on))}."
            return WalkInCheck(can_serve=False, why_not=why_not, new_account=True)
        return WalkInCheck(
            can_serve=True, why_not=None, new_account=True, next_pickup_on=_next_pickup_if_served(db, day, settings)
        )
    standing = missed_pickups.standing(db, student.id, settings, now)
    paused = standing if standing.paused else None
    reason, upcoming = _why_not_walk_in(db, student, day, settings, old_system_pickup_on, link2feed_allows)
    if reason is not None:
        return WalkInCheck(can_serve=False, why_not=reason, new_account=False, paused=paused)
    cancels_on = db.get(PickupDay, upcoming.pickup_day_id).pickup_date if upcoming else None
    return WalkInCheck(
        can_serve=True,
        why_not=None,
        new_account=False,
        cancels=upcoming,
        cancels_on=cancels_on,
        paused=paused,
        next_pickup_on=_next_pickup_if_served(db, day, settings),
    )


@dataclass
class RecordedWalkIn:
    walk_in: WalkIn
    new_account: bool
    cancelled: Booking | None
    next_pickup_on: date


def record_walk_in(
    db: Session,
    id_number: str,
    cancel_booking: bool,
    staff: Staff,
    now: datetime,
    old_system_pickup_on: date | None = None,
    old_system_answered: bool = True,
    link2feed_allows: date | None = None,
) -> RecordedWalkIn:
    """A walk-in was served, in one transaction (W1, W4).

    link2feed_allows: the first date their visits at every food bank allow (L15).

    They choose their food from the shelf in person, and the volunteer doesn't
    list it here (the user's call, 19 Nov: listing it was slow, busy work at the
    desk). What's recorded is that they came, so the pickup gap is fair.

    1. Find the student by their card, or make their account (a first visit).
       Lock them.
    2. The pickup gap, with no exception. A booking for today means they get
       that bag instead.
    3. A booking for a later day is cancelled, if the volunteer said so (W4).
       Its food goes back, locked lowest id first.
    4. Record the walk-in. The pickup gap counts from today (F1).

    Only during pickup hours (W3).
    """
    settings = food_bank_settings(db)
    day = _open_for_walk_ins(db, now)

    # 1.
    # A card new here can't be recorded without its old-system answer (15 Nov).
    if not old_system_answered and db.scalar(select(Student.id).where(Student.id_hash == id_hash(id_number))) is None:
        raise accounts.OldSystemQuestion(NEW_CARD_QUESTION)
    # Locked. Two counters typing the same new card at once: the second uses the
    # first's new account, then finds today's walk-in and is refused (21.5).
    student, new_account = accounts.find_or_make_student(db, id_hash(id_number), staff, now, lock=True)
    # A pickup in the old system counts toward the gap (decided 12 Nov).
    accounts.record_old_system_pickup(db, student, old_system_pickup_on, staff, now)

    # 2.
    reason, upcoming = _why_not_walk_in(db, student, day, settings, link2feed_allows=link2feed_allows)
    if reason is not None:
        raise Problem(reason)

    # 3. Locks: the student is held, then the slot, then the booking, then its food.
    if upcoming is not None:
        upcoming_day = db.get(PickupDay, upcoming.pickup_day_id)
        if not cancel_booking:
            raise BookingToCancel(
                f"They have a booking for {say_day(upcoming_day.pickup_date)} (bag {upcoming.code}). "
                "Serving them now cancels it."
            )
        slot = locks.slot(db, upcoming.slot_id)
        upcoming = locks.booking(db, upcoming.id)
        if upcoming.status not in booking_rules.UPCOMING:
            # The student cancelled it online while we waited for the lock: nothing to cancel.
            upcoming = None
        else:
            returned = packing.bag_contents(packing.food_in(db, upcoming), packing.substitutes_of(db, upcoming))
            _lock_food(db, {thing.variety.id for thing in returned})
            for thing in returned:
                thing.variety.put_back(thing.quantity)
            slot.booked_count -= 1
            upcoming.status = "cancelled"
            upcoming.cancelled_at = now
            upcoming.cancel_reason = "walk_in"

    # 4.
    walk_in = WalkIn(student_id=student.id, pickup_day_id=day.id, served_at=now, served_by_staff_id=staff.id)
    db.add(walk_in)
    count_pickup(student, day)
    db.add(AuditLog(at=now, staff_id=staff.id, action="recorded_walk_in", student_id=student.id))
    db.flush()
    next_pickup_on = booking_rules.next_pickup_day(db, student, settings)
    return RecordedWalkIn(walk_in=walk_in, new_account=new_account, cancelled=upcoming, next_pickup_on=next_pickup_on)


# ---------- what the counter can hand out today ----------


@dataclass
class ShelfLine:
    variety: Variety
    item: Item


def on_the_shelf(db: Session) -> list[ShelfLine]:
    """Food with some left that nobody booked, or with no number, A to Z, extras too. Hidden food is left out."""
    rows = db.execute(
        select(Variety, Item)
        .join(Item, Item.id == Variety.item_id)
        .where(Variety.active, or_(Variety.stock.is_(None), Variety.stock > 0))
        .order_by(Item.name, Variety.name)
    )
    return [ShelfLine(variety, item) for variety, item in rows]
