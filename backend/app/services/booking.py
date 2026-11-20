"""Holding a slot, booking, and cancelling: the heart of the system (F1-F3, S2, S5-S8, I3-I7, U2, B4).

Plain Python with a database session, like the other services. The routes in
app/routes/booking.py commit. If any check here refuses, the route never
commits, so everything done so far in that request is undone.

The order locks are taken in, everywhere: the student, then the slot, then the
student's hold or booking, then varieties from the lowest id up. Two
transactions that take locks in the same order can't end up waiting for each
other forever (a deadlock). Only Book and the counter (services/counter.py)
need the student's lock: it makes a walk-in and an online booking for the same
student, at the same moment, take turns at the pickup gap.
"""

import secrets
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import refused_by
from app.models import (
    Booking,
    BookingItem,
    BookingSubstitute,
    Hold,
    Item,
    PickupDay,
    PickupHours,
    Settings,
    Slot,
    Student,
    Variety,
)
from app.problems import NotFound, Problem
from app.services import locks, missed_pickups
from app.services.pickup_days import booking_status, say_day, say_moment
from app.services.settings import food_bank_settings

UPCOMING = ("booked", "packed")

# Booking codes look like K3P: letter, digit, letter. Easy to say out loud, and
# the pattern can't spell a word. No I, L or O, and no 0 or 1, to avoid mix-ups.
CODE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ"
CODE_DIGITS = "23456789"
# How many times to draw again when another booking took the same code at the
# same moment (review C8, 14 Nov). Drawing twice in a row is already rare.
CODE_TRIES = 20

# A hold stays someone's for a few seconds after it runs out (review C1, 14 Nov).
# A student who pressed Book just before their 10 minutes ended may wait a
# moment for the slot's lock. In those seconds nobody else can take the time.
HOLD_GRACE = timedelta(seconds=5)


class TimeTaken(Problem):
    """The slot or the food went to someone else first."""

    status_code = 409


class AlreadyBooked(Problem):
    """Pressing Book twice: the second press finds the first booking (B4)."""

    status_code = 409


class HoldRanOut(Problem):
    """The held time ran out, was let go, or can't be booked any more: the student
    starts again from choosing a time (S8). "Can't be booked any more" is, for example,
    booking closed early or the day closed while they chose food (review S-5b, 14 Nov).

    410 means "gone", so the page can tell this apart from other refusals
    without reading the words.
    """

    status_code = 410


# ---------- who may book which day (F1, F2, S5, S6, S7) ----------


def next_pickup_allowed_on(db: Session, student: Student, settings: Settings) -> date | None:
    """The first date the pickup gap allows, or None if there's been no pickup (F1).

    Counted in Newfoundland calendar days: a pickup on Thursday 1 October allows
    Saturday 31 October with a 30-day gap, so the first pickup day is Monday 2 November. Cancellations never count (F3), and
    no-shows count only if the setting says so.
    """
    counted = ["picked_up", "no_show"] if settings.no_shows_count else ["picked_up"]
    last_booked = db.scalar(
        select(func.max(PickupDay.pickup_date))
        .join(Booking, Booking.pickup_day_id == PickupDay.id)
        .where(Booking.student_id == student.id, Booking.status.in_(counted))
    )
    # last_pickup_on also covers walk-ins, and outlives booking details (P7).
    # old_system_pickup_on: a pickup in the old system, typed at the counter before Link2Feed
    # (12 to 19 Nov). Nothing types it now, but a date already saved still counts.
    dates = [student.last_pickup_on, last_booked, student.old_system_pickup_on]
    last = max((d for d in dates if d is not None), default=None)
    return None if last is None else last + timedelta(days=settings.pickup_gap_days)


def first_pickup_day_from(db: Session, on: date) -> date:
    """The first date on or after `on` that has pickups, for the words students and volunteers read.

    UX review B2 (15 Nov): "Your next pickup can be on Wednesday, December 16" named a
    day with no pickups, and a student might come in on a Wednesday. A day already made
    counts if it isn't closed. A date not made yet counts if its weekday has pickup hours.
    Only the words change: the rule still compares with next_pickup_allowed_on (F1).
    """
    made = {
        day.pickup_date: day.closed_at is None
        for day in db.scalars(select(PickupDay).where(PickupDay.pickup_date >= on, PickupDay.pickup_date < on + LOOK_AHEAD))
    }
    weekdays = set(db.scalars(select(PickupHours.weekday)))
    for ahead in range(LOOK_AHEAD.days):
        day = on + timedelta(days=ahead)
        if made.get(day, day not in made and day.isoweekday() in weekdays):
            return day
    return on


# Far enough to pass a few weeks of closed days (like the winter break).
LOOK_AHEAD = timedelta(days=60)


def next_pickup_day(db: Session, student: Student, settings: Settings, link2feed_allows: date | None = None) -> date | None:
    """The first real pickup day the gap allows, or None if there's been no pickup.

    With link2feed_allows, from the MCP check, their visits at every food bank count too (L11).
    """
    dates = [one for one in (next_pickup_allowed_on(db, student, settings), link2feed_allows) if one is not None]
    return first_pickup_day_from(db, max(dates)) if dates else None


def upcoming_booking(db: Session, student: Student) -> Booking | None:
    return db.scalar(select(Booking).where(Booking.student_id == student.id, Booking.status.in_(UPCOMING)))


def why_not(
    db: Session,
    student: Student,
    day: PickupDay,
    settings: Settings,
    now: datetime,
    link2feed_allows: date | None = None,
) -> str | None:
    """Why this student can't book this day right now, in words. None if they can.

    Checked before a hold, and again when they press Book (S8).

    link2feed_allows: the first date their visits at every food bank allow, from the
    MCP check (L11). Given when they hold a time. Book doesn't need it again: the
    hold it turns into was only given after that check.
    """
    status = booking_status(day, now)
    if status == "day_closed":
        return f"The food bank is closed on {say_day(day.pickup_date)}. Reason: {day.closed_reason}"
    if status == "not_open_yet":
        # No full stop: the time ends in "p.m." already.
        return f"Booking for {say_day(day.pickup_date)} opens {say_moment(day.booking_opens_at)}"
    if status == "booking_over":
        return f"Booking for {say_day(day.pickup_date)} has closed."

    that_day = db.scalar(select(Booking).where(Booking.student_id == student.id, Booking.pickup_day_id == day.id))
    if that_day is not None:
        # S6: otherwise cancelling and booking again would be a way to change the items (I7).
        if that_day.status == "cancelled" and that_day.cancel_reason == "student":
            return f"You cancelled your booking for {say_day(day.pickup_date)}, so that day can't be booked again. Please choose a later day."
        if that_day.status == "cancelled":
            return f"Your booking for {say_day(day.pickup_date)} was cancelled, so that day can't be booked again. Please choose a later day."
        return f"You already have a booking for {say_day(day.pickup_date)}."

    upcoming = upcoming_booking(db, student)
    if upcoming is not None:  # F2
        upcoming_day = db.get(PickupDay, upcoming.pickup_day_id)
        return f"You already have a booking for {say_day(upcoming_day.pickup_date)}. You can book again after that pickup."

    # 3 missed pickups in a year pause online booking (18 Nov). Walk-ins still work.
    paused = missed_pickups.why_paused(db, student, settings, now)
    if paused is not None:
        return paused

    allowed_on = next_pickup_allowed_on(db, student, settings)
    # Our own pickups and their visits anywhere (L11): whichever allows the later date.
    if link2feed_allows is not None:
        allowed_on = max(allowed_on or link2feed_allows, link2feed_allows)
    if allowed_on is not None and day.pickup_date < allowed_on:  # F1
        return f"You can book your next pickup from {say_day(first_pickup_day_from(db, allowed_on))}."
    return None


# ---------- holding a slot (S8) ----------


def hold_slot(db: Session, student: Student, slot_id: int, now: datetime, link2feed_allows: date | None = None) -> Hold:
    """Keep a slot for the student while they choose food, for the hold time.

    link2feed_allows: the first date their visits at every food bank allow (L11),
    from the MCP check the route asked for first (L10).

    One hold per student (the table's primary key): holding a new slot lets go
    of the old one. Holding the same slot again doesn't add time, or a student
    could keep a slot forever. Once it has run out they can hold it again, if
    nobody else took it.

    It's let go sooner if they stop using the page: at first for the idle minutes,
    and still_here() moves that on while they're there (idle release, 18 Nov).
    """
    settings = food_bank_settings(db)
    # The student first, like book(): the same student on two phones, holding two
    # different times at once, would otherwise lock different slots, both find no
    # hold, and both save one. The second broke "one hold per student" with a 500
    # (load test, 13 Nov). Now the second waits, finds the first's hold, and moves it.
    locks.student(db, student.id)
    # The slot's row is locked, so two students can't both take the last place's hold.
    slot = locks.slot(db, slot_id)
    if slot is None:
        raise NotFound("That pickup time couldn't be found. Please reload the page.")
    day = _day_as_it_is_now(db, slot)
    reason = why_not(db, student, day, settings, now, link2feed_allows)
    if reason is not None:
        raise Problem(reason)

    mine = db.get(Hold, student.id)
    if mine is not None and mine.slot_id == slot.id and mine.held_until > now:
        return mine

    others_holding = db.scalar(
        select(func.count())
        .select_from(Hold)
        .where(Hold.slot_id == slot.id, Hold.held_until > now - HOLD_GRACE, Hold.student_id != student.id)
    )
    if slot.booked_count + others_holding >= slot.capacity:
        raise TimeTaken("Sorry, that time was just taken. Please choose another one.")

    held_at_most_until = now + timedelta(minutes=settings.hold_minutes)
    held_until = min(held_at_most_until, now + timedelta(minutes=settings.idle_minutes))
    if mine is None:
        mine = Hold(student_id=student.id, slot_id=slot.id, held_until=held_until, held_at_most_until=held_at_most_until)
        db.add(mine)
    else:
        mine.slot_id, mine.held_until, mine.held_at_most_until = slot.id, held_until, held_at_most_until
    db.flush()
    return mine


# The longest "seconds since they last did something" the page may send. It says
# so at least once a minute while the student uses it (pages/idleRelease.ts).
MOST_SECONDS_SINCE_ACTIVE = 300


def still_here(db: Session, student: Student, seconds_since_active: int, now: datetime) -> Hold:
    """The student is still using the page (idle release, 18 Nov, Prakash: like bank apps).

    Their time is kept until the idle minutes after they last did something, but
    never past the end of the 10 minutes, and never shorter than it already was.
    The page says how long ago that was: it may wait up to a minute to say so,
    to keep the requests few. Trusting it costs nothing: a student can only keep
    their own time, and only within their 10 minutes.

    A hold already let go can't come back here: the student holds a time again.
    Only the hold is locked, and nothing after it, so this can't deadlock with
    Book, which takes the hold's lock last (see the top of this file).
    """
    if not 0 <= seconds_since_active <= MOST_SECONDS_SINCE_ACTIVE:
        raise ValueError("seconds_since_active out of range")
    settings = food_bank_settings(db)
    hold = locks.hold(db, student.id)
    if hold is None:
        raise _no_hold(db, student)
    if hold.held_until <= now:
        raise HoldRanOut(ran_out_saying(hold, settings))
    active_at = now - timedelta(seconds=seconds_since_active)
    hold.held_until = max(
        hold.held_until,
        min(hold.held_at_most_until, active_at + timedelta(minutes=settings.idle_minutes)),
    )
    db.flush()
    return hold


def ran_out_saying(hold: Hold, settings: Settings) -> str:
    """Why a hold that ran out was let go, in words: the 10 minutes ended, or the student was away."""
    if hold.held_until < hold.held_at_most_until:
        minutes = "1 minute" if settings.idle_minutes == 1 else f"{settings.idle_minutes} minutes"
        return f"You were inactive for {minutes}, so your time was released. Please choose a time again."
    return f"Your {settings.hold_minutes} minutes are up, so your time was released. Please choose a time again."


def let_go(db: Session, student: Student) -> None:
    """The student chose to start over: their slot is free for others straight away."""
    db.execute(delete(Hold).where(Hold.student_id == student.id))


def places_held(db: Session, slot_ids: list[int], now: datetime) -> dict[int, int]:
    """For each slot, how many students are holding it right now, the few seconds' grace included."""
    rows = db.execute(
        select(Hold.slot_id, func.count())
        .where(Hold.slot_id.in_(slot_ids), Hold.held_until > now - HOLD_GRACE)
        .group_by(Hold.slot_id)
    )
    return {slot_id: count for slot_id, count in rows}


# ---------- pressing Book ----------


@dataclass
class Choice:
    variety_id: int
    quantity: int = 1


def book(db: Session, student: Student, items: list[Choice], substitutes: list[int], now: datetime) -> Booking:
    """Turn the student's hold into a booking, in one transaction (tables.html, part 6).

    0. Lock the student (see the top of this file).
    1. Lock the slot, then check the hold is still theirs and hasn't run out.
    2. Check the rules again: the day, the pickup gap, other bookings (S8).
    3. Check the food: the limits (I3) and the substitutes (U2).
    4. Take a place in the slot: the database refuses going over capacity (S2).
    5. Take the food off stock, lowest id first (I4, I5).
    6. Save the booking, its food and substitutes, and let go of the hold.
    """
    settings = food_bank_settings(db)

    # 0. The student first. A walk-in being recorded at the counter for them right
    # now finishes first, and then the pickup gap below sees it.
    locks.student(db, student.id)

    # 1. Which slot does the hold say? Lock that slot first, then read the hold again.
    held = db.get(Hold, student.id)
    if held is None:
        raise _no_hold(db, student)
    slot = locks.slot(db, held.slot_id)
    hold = locks.hold(db, student.id)
    # A second press of Book waited for the lock above. By now the first press
    # has booked and let go of the hold.
    if hold is None or hold.slot_id != slot.id:
        raise _no_hold(db, student)
    if hold.held_until <= now:
        raise HoldRanOut(ran_out_saying(hold, settings))

    # 2. The rules, again: something may have changed while they chose. The held
    # time can't become a booking now, so it's "gone" (410), like a hold that ran
    # out: the page goes back to the times and says why (review S-5b).
    day = _day_as_it_is_now(db, slot)
    reason = why_not(db, student, day, settings, now)
    if reason is not None:
        raise HoldRanOut(reason)

    # 3. The food.
    _check_food(db, items, substitutes, settings)

    # 4. A place in the slot. The hold kept it free, and the database rule is the
    # safety net. But a Book that waited for the slot's lock past someone else's
    # hold running out may have filled it a moment ago (review C1): say so in words.
    if slot.booked_count >= slot.capacity:
        raise TimeTaken("Sorry, that time was just taken. Please choose another one.")
    slot.booked_count += 1

    # 5. The food off stock, and the substitutes locked, all lowest id first.
    # Substitutes get only a light lock (FOR KEY SHARE): they aren't reserved (U3)
    # and other students can still book them. But saving a substitute below takes
    # that lock anyway (the database checks the food still exists), and taken
    # there, after the booked food, it was out of order: Ana held oats and waited
    # for peanut butter while Ben held peanut butter and waited for oats, and the
    # database stopped one with a deadlock (found by the load test, 13 Nov).
    booked = {choice.variety_id: choice for choice in items}
    locked = locks.food(db, booked, only_kept=substitutes)
    for variety_id in sorted(booked):
        choice = booked[variety_id]
        variety = locked[variety_id]
        if not variety.has(choice.quantity):
            raise TimeTaken(f"Sorry, {variety.name} just ran out. Please choose something else.")
        variety.take(choice.quantity)

    # 6. Save it all.
    booking = _save_with_a_free_code(db, student, day, slot, now)
    db.add_all(BookingItem(booking_id=booking.id, variety_id=c.variety_id, quantity=c.quantity) for c in items)
    db.add_all(
        BookingSubstitute(booking_id=booking.id, rank=rank, variety_id=variety_id)
        for rank, variety_id in enumerate(substitutes, start=1)
    )
    db.delete(hold)
    db.flush()
    return booking


def _day_as_it_is_now(db: Session, slot: Slot) -> PickupDay:
    """The slot's day, read again after the slot was locked.

    Closing a day locks its slots first (services/day_changes.py). Read after
    the slot's lock, a day closed a moment ago is seen as closed, even if this
    request had read it before.
    """
    return db.scalar(
        select(PickupDay).where(PickupDay.id == slot.pickup_day_id).execution_options(populate_existing=True)
    )


def _no_hold(db: Session, student: Student) -> Problem:
    upcoming = upcoming_booking(db, student)
    if upcoming is not None:
        return AlreadyBooked(f"You're already booked. Your code is {upcoming.code}.")
    return HoldRanOut("Choose a pickup time first.")


def _check_food(db: Session, items: list[Choice], substitutes: list[int], settings: Settings) -> None:
    """The limits that need settings or other tables, so the code checks them (I3, U2)."""
    if not items:
        raise Problem("Please choose at least one item.")
    chosen_ids = [choice.variety_id for choice in items]
    if len(set(chosen_ids)) != len(chosen_ids):
        raise Problem("Each food can only be added once.")
    if any(choice.quantity < 1 for choice in items):
        raise Problem("Each food on your list needs a quantity of at least 1.")
    if len(substitutes) > settings.substitute_limit:
        raise Problem(f"You can choose up to {settings.substitute_limit} backups.")
    if len(set(substitutes)) != len(substitutes):
        raise Problem("Each backup can only be added once.")
    if set(substitutes) & set(chosen_ids):
        raise Problem("A backup can't be a food that's already on your list.")

    rows = db.execute(
        select(Variety, Item).join(Item, Item.id == Variety.item_id).where(Variety.id.in_(chosen_ids + substitutes))
    ).all()
    found = {variety.id: (variety, item) for variety, item in rows}
    for variety_id in chosen_ids + substitutes:
        if variety_id not in found:
            raise NotFound("Some of that food is no longer available. Please reload the page.")
        variety, item = found[variety_id]
        if not variety.active:
            raise Problem(f"{variety.name} is no longer available. Please choose something else.")
        # U2: a backup stands in for missing food, and extras have no backups.
        if item.is_extra and variety_id in substitutes:
            raise Problem(f"{item.name} is an extra, so it can't be a backup.")

    # Extras are booked too since 15 Nov (E1): one variety of each extra item, one of it
    # (E3), on top of the item limit. Students can still ask for others at the counter.
    extra_items: set[int] = set()
    for choice in items:
        item = found[choice.variety_id][1]
        if item.is_extra:
            if choice.quantity != 1 or item.id in extra_items:
                raise Problem(f"You can choose only one {item.name}. Extras are limited to one of each.")
            extra_items.add(item.id)
    food_choices = [choice for choice in items if not found[choice.variety_id][1].is_extra]

    total = sum(choice.quantity for choice in food_choices)
    if total > settings.item_limit:
        raise Problem(f"You can choose up to {settings.item_limit} items. Your list has {total}.")
    per_item: Counter[int] = Counter()
    for choice in food_choices:
        per_item[found[choice.variety_id][1].id] += choice.quantity
    for item_id, count in per_item.items():
        if count > settings.max_per_item:
            name = next(item.name for _, item in found.values() if item.id == item_id)
            limit = settings.max_per_item
            raise Problem(f"You can choose up to {limit} {name} in total, across all its kinds.")


def _save_with_a_free_code(db: Session, student: Student, day: PickupDay, slot: Slot, now: datetime) -> Booking:
    """Save the booking with a code nobody else has on this day.

    Two students booking different times at the same moment hold different
    slot locks, so neither can see the other's new code yet. If both drew the
    same one, the database's unique rule refuses the second, and it quietly
    draws again (review C8, 14 Nov), instead of answering "Something went wrong".
    The savepoint means a refused try leaves the rest of the booking as it was.
    """
    for _ in range(CODE_TRIES):
        try:
            with db.begin_nested():
                booking = Booking(
                    student_id=student.id,
                    pickup_day_id=day.id,
                    slot_id=slot.id,
                    code=_new_code(db, day),
                    status="booked",
                    booked_at=now,
                )
                db.add(booking)
                db.flush()
            return booking
        except IntegrityError as error:
            if refused_by(error) != "uq_bookings_pickup_day_id_code":
                raise
    raise Problem("Something went wrong. Please press Book again.")


def _new_code(db: Session, day: PickupDay) -> str:
    """A code nobody else has on this day, as far as this request can see.

    With 23 letters and 8 digits there are 4,232 codes a day. The Settings page
    keeps a day to 2,000 places, but cancelled bookings keep their codes too,
    so if every code is taken, it says so rather than trying forever (review C5).
    """
    taken = set(db.scalars(select(Booking.code).where(Booking.pickup_day_id == day.id)))
    if len(taken) >= len(CODE_LETTERS) * len(CODE_DIGITS) * len(CODE_LETTERS):
        raise Problem(
            f"We couldn't create a booking code for {say_day(day.pickup_date)}. Please contact the food bank."
        )
    while True:
        code = secrets.choice(CODE_LETTERS) + secrets.choice(CODE_DIGITS) + secrets.choice(CODE_LETTERS)
        if code not in taken:
            return code


# ---------- cancelling (S6, I6) ----------


def cancel(db: Session, student: Student, now: datetime) -> Booking:
    """The student cancels their upcoming booking, until booking closes (S6).

    The place and the food go straight back for someone else. The student can't
    book that day again, but can book a later one: cancellations don't count
    toward the pickup gap (F3).
    """
    found = upcoming_booking(db, student)
    if found is None:
        raise NotFound("You don't have a booking to cancel.")
    # Locks in the same order as booking: the slot, the booking, then the food.
    slot = locks.slot(db, found.slot_id)
    booking = locks.booking(db, found.id)
    if booking.status not in UPCOMING:
        raise NotFound("You don't have a booking to cancel.")
    day = db.get(PickupDay, booking.pickup_day_id)
    if now >= day.booking_closes_at:
        raise Problem(
            f"Cancellations closed at {say_moment(day.booking_closes_at)} because bags are being packed. "
            "If you can't make it, your food will go to someone else."
        )

    slot.booked_count -= 1
    booked = db.scalars(
        select(BookingItem).where(BookingItem.booking_id == booking.id).order_by(BookingItem.variety_id)
    ).all()
    locked = locks.food(db, {item.variety_id for item in booked})
    for item in booked:
        locked[item.variety_id].put_back(item.quantity)
    booking.status = "cancelled"
    booking.cancelled_at = now
    booking.cancel_reason = "student"
    db.flush()
    return booking
