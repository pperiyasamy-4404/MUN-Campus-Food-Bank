"""A student's booking: hold a time, book food, see it, cancel it (S5-S8, I3-I7, U2).

Every address here is the logged-in student's own: none takes a booking id, so
nobody can look at or cancel someone else's booking by changing a number.
"""

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.deps import DB, CurrentStudent, Link2FeedChecked, Now, PassCookie
from app.link2feed import Link2FeedAnswers
from app.models import Booking, BookingItem, BookingSubstitute, Hold, Item, PickupDay, Slot, Student, Variety
from app.security.inputs import McpNumber
from app.security.link2feed_pass import PASS_LIFETIME, good_until_of, make_pass, read_pass, set_pass_cookie
from app.services import booking as booking_rules
from app.services import link2feed_check, missed_pickups
from app.services.pickup_days import NEWFOUNDLAND, say_clock
from app.services.settings import food_bank_settings

router = APIRouter(prefix="/api")


# ---------- what goes out ----------


class Limits(BaseModel):
    item_limit: int
    max_per_item: int
    substitute_limit: int
    hold_minutes: int
    # Let go sooner after this long with nothing done on the page (idle release, 18 Nov).
    idle_minutes: int


class HoldOut(BaseModel):
    slot_id: int
    pickup_date: date
    starts_at: datetime
    # When it's let go if the student does nothing more (idle release, 18 Nov).
    held_until: datetime
    # The end of the 10 minutes, however busy they are.
    held_at_most_until: datetime
    # Counted by the server, so a phone with its clock wrong still counts down right.
    # To the end of the 10 minutes: what the bar on the page shows.
    seconds_left: int
    # To held_until: the page warns 15 seconds before.
    seconds_until_let_go: int


class FoodLine(BaseModel):
    variety: str
    item: str
    quantity: int
    # Extras are booked too since 15 Nov, on top of the item limit (E1).
    is_extra: bool = False


class SubstituteLine(BaseModel):
    rank: int
    variety: str
    item: str


class BookingOut(BaseModel):
    # What the student says at the counter. Volunteers see this, never the ID number (P4).
    code: str
    status: str
    pickup_date: date
    starts_at: datetime
    # The end of the time, for the "Add to calendar" file (review S-5c, 14 Nov).
    ends_at: datetime
    booked_at: datetime
    # Cancelling is allowed until booking closes (S6).
    cancel_until: datetime
    can_cancel: bool
    items: list[FoodLine]
    substitutes: list[SubstituteLine]
    # Where the bag is now, in words, like "Your bag is packed and waiting for you."
    # None while booking is still open (UX review, 15 Nov).
    news: str | None = None
    # What happens if they can't come, once cancelling has closed (UX review, 15 Nov:
    # "please tell the food bank" gave them no way to).
    if_you_cant_come: str | None = None


class ClosedDay(BaseModel):
    """The food bank closed the day the student had booked, so the booking was cancelled (S7)."""

    pickup_date: date
    reason: str


class CancelledDay(BaseModel):
    pickup_date: date
    # True if the student cancelled it, false if it was cancelled for them (a walk-in, a fix).
    you_cancelled: bool


class MissedPickupsOut(BaseModel):
    """Missed pickups pause online booking (18 Nov): where this student stands."""

    # This many in the last year pause online booking.
    limit: int
    # Counted now.
    count: int
    paused: bool
    # When it comes back by itself, if paused.
    back_on: date | None
    # "note", "warning" or "paused", with the words, or None while there's nothing to say.
    level: str | None
    saying: str | None


class MyBooking(BaseModel):
    limits: Limits
    booking: BookingOut | None
    hold: HoldOut | None
    # The first pickup day the gap allows, if there's been a pickup (F1). A real pickup
    # day, not a date like a Wednesday with no pickups (UX review B2, 15 Nov). Once
    # Link2Feed has checked them, their visits at every food bank count too (L11).
    next_pickup_allowed_on: date | None
    # Until when their MCP check with Link2Feed lasts (L10), or None: the page asks for it.
    link2feed_checked_until: datetime | None
    # Until that day is over. We have no other way to tell them (CONSTRAINTS.md, known issues).
    closed_day: ClosedDay | None
    # Days not over yet that had a booking of theirs, now cancelled. They can't be
    # booked again (S6), so the page says so on that day instead of offering times
    # that would only be refused (13 Nov).
    cancelled_days: list[CancelledDay]
    # None while the rule is off (the limit is 0).
    missed_pickups: MissedPickupsOut | None


def missed_pickups_out(db: DB, student: Student, settings, now: datetime) -> MissedPickupsOut | None:
    if settings.no_show_limit == 0:
        return None
    standing = missed_pickups.standing(db, student.id, settings, now)
    said = missed_pickups.student_saying(standing)
    return MissedPickupsOut(
        limit=standing.limit,
        count=standing.count,
        paused=standing.paused,
        back_on=standing.back_on,
        level=said[0] if said else None,
        saying=said[1] if said else None,
    )


def hold_out(hold: Hold, db: DB, now: datetime) -> HoldOut:
    slot = db.get(Slot, hold.slot_id)
    day = db.get(PickupDay, slot.pickup_day_id)
    return HoldOut(
        slot_id=slot.id,
        pickup_date=day.pickup_date,
        starts_at=slot.starts_at.astimezone(NEWFOUNDLAND),
        held_until=hold.held_until.astimezone(NEWFOUNDLAND),
        held_at_most_until=hold.held_at_most_until.astimezone(NEWFOUNDLAND),
        seconds_left=max(0, int((hold.held_at_most_until - now).total_seconds())),
        seconds_until_let_go=max(0, int((hold.held_until - now).total_seconds())),
    )


def bag_news(booking: Booking, day: PickupDay, slot: Slot, now: datetime) -> str | None:
    """Where the student's bag is now, by the server's clock. None while booking is open.

    UX review (15 Nov): at 4 pm, a student whose time was 3:30 saw their code and food,
    but not that the bag was ready, or that they could still come.
    """
    if booking.status not in booking_rules.UPCOMING or now < day.booking_closes_at:
        return None
    ready = "Your bag is packed and waiting for you." if booking.status == "packed" else "Your bag is being packed."
    if now < slot.starts_at:
        return ready
    if now < day.pickup_ends_at:
        # No full stop after a time: it ends in "p.m." already.
        return f"{ready} Your time was {say_clock(slot.starts_at)}, and you can still come until {say_clock(day.pickup_ends_at)}"
    return f"Pickup hours ended at {say_clock(day.pickup_ends_at)}"


def if_you_cant_come(settings) -> str:
    """What happens to a bag nobody picks up, and whether it counts against them (F1, 18 Nov)."""
    gap = (
        f" It also counts as a pickup, so you'd need to wait {settings.pickup_gap_days} days to book again."
        if settings.no_shows_count
        else ""
    )
    if settings.no_show_limit > 0:
        # Not "you don't need to do anything" any more: a miss counts (18 Nov).
        return (
            "If you can't make it, your food will go to someone else, but it will count as a missed pickup. "
            f"{settings.no_show_limit} missed pickups within 12 months pause online booking.{gap}"
        )
    if gap:
        return f"If you can't make it, you don't need to do anything. Your food will go to someone else.{gap}"
    return (
        "If you can't make it, you don't need to do anything. Your food will go to someone else, "
        "and a missed pickup won't count against you."
    )


def booking_out(booking: Booking, db: DB, now: datetime) -> BookingOut:
    slot = db.get(Slot, booking.slot_id)
    day = db.get(PickupDay, booking.pickup_day_id)
    items = db.execute(
        select(Variety.name, Item.name, BookingItem.quantity, Item.is_extra)
        .join(Variety, Variety.id == BookingItem.variety_id)
        .join(Item, Item.id == Variety.item_id)
        .where(BookingItem.booking_id == booking.id)
        .order_by(Item.name, Variety.name)
    ).all()
    substitutes = db.execute(
        select(BookingSubstitute.rank, Variety.name, Item.name)
        .join(Variety, Variety.id == BookingSubstitute.variety_id)
        .join(Item, Item.id == Variety.item_id)
        .where(BookingSubstitute.booking_id == booking.id)
        .order_by(BookingSubstitute.rank)
    ).all()
    return BookingOut(
        code=booking.code,
        status=booking.status,
        pickup_date=day.pickup_date,
        starts_at=slot.starts_at.astimezone(NEWFOUNDLAND),
        ends_at=(slot.starts_at + timedelta(minutes=food_bank_settings(db).slot_minutes)).astimezone(NEWFOUNDLAND),
        booked_at=booking.booked_at.astimezone(NEWFOUNDLAND),
        cancel_until=day.booking_closes_at.astimezone(NEWFOUNDLAND),
        can_cancel=booking.status in booking_rules.UPCOMING and now < day.booking_closes_at,
        items=[
            FoodLine(variety=variety, item=item, quantity=quantity, is_extra=is_extra)
            for variety, item, quantity, is_extra in items
        ],
        substitutes=[SubstituteLine(rank=rank, variety=variety, item=item) for rank, variety, item in substitutes],
        news=bag_news(booking, day, slot, now),
        if_you_cant_come=None if now < day.booking_closes_at else if_you_cant_come(food_bank_settings(db)),
    )


@router.get("/my-booking")
def my_booking(student: CurrentStudent, db: DB, now: Now, link2feed_pass: PassCookie = None) -> MyBooking:
    """Everything the booking page needs about this student. The days and food are
    at /api/pickup-days and /api/food, the same for everyone."""
    settings = food_bank_settings(db)
    upcoming = booking_rules.upcoming_booking(db, student)
    hold = db.get(Hold, student.id)
    checked_until = good_until_of(link2feed_pass, student, now)
    link2feed_allows = read_pass(link2feed_pass, student, now) if checked_until else None
    return MyBooking(
        limits=Limits(
            item_limit=settings.item_limit,
            max_per_item=settings.max_per_item,
            substitute_limit=settings.substitute_limit,
            hold_minutes=settings.hold_minutes,
            idle_minutes=settings.idle_minutes,
        ),
        booking=booking_out(upcoming, db, now) if upcoming else None,
        hold=hold_out(hold, db, now) if still_bookable(db, student, hold, now) else None,
        next_pickup_allowed_on=booking_rules.next_pickup_day(db, student, settings, link2feed_allows),
        link2feed_checked_until=checked_until,
        closed_day=closed_day(db, student, now),
        cancelled_days=cancelled_days(db, student, now),
        missed_pickups=missed_pickups_out(db, student, settings, now),
    )


def still_bookable(db: DB, student: Student, hold: Hold | None, now: datetime) -> bool:
    """A hold that hasn't run out, on a day the student can still book.

    If booking closed early or the day closed while they chose food, the hold can't
    become a booking, so the page shows the times again instead (review S-5b).
    """
    if hold is None or hold.held_until <= now:
        return False
    day = db.get(PickupDay, db.get(Slot, hold.slot_id).pickup_day_id)
    return booking_rules.why_not(db, student, day, food_bank_settings(db), now) is None


def cancelled_days(db: DB, student: Student, now: datetime) -> list[CancelledDay]:
    rows = db.execute(
        select(PickupDay.pickup_date, Booking.cancel_reason)
        .join(Booking, Booking.pickup_day_id == PickupDay.id)
        .where(Booking.student_id == student.id, Booking.status == "cancelled", PickupDay.no_show_at > now)
        .order_by(PickupDay.pickup_date)
    ).all()
    return [CancelledDay(pickup_date=day, you_cancelled=reason == "student") for day, reason in rows]


def closed_day(db: DB, student: Student, now: datetime) -> ClosedDay | None:
    """A booking of theirs the food bank cancelled by closing the day, if that day isn't over yet."""
    day = db.scalar(
        select(PickupDay)
        .join(Booking, Booking.pickup_day_id == PickupDay.id)
        .where(
            Booking.student_id == student.id,
            Booking.cancel_reason == "day_closed",
            PickupDay.no_show_at > now,
        )
        .order_by(PickupDay.pickup_date)
        .limit(1)
    )
    if day is None or day.closed_reason is None:
        return None
    return ClosedDay(pickup_date=day.pickup_date, reason=day.closed_reason)


# ---------- the MCP check with Link2Feed (L10, L11) ----------


class Link2FeedCheckIn(BaseModel):
    mcp: McpNumber


class Link2FeedCheckOut(BaseModel):
    # Until when the check lasts. The pass itself is in an HttpOnly cookie.
    checked_until: datetime
    # The first pickup day the gap allows, counting visits at every food bank. None: any day.
    next_pickup_allowed_on: date | None


@router.post("/link2feed-check")
def check_with_link2feed(
    details: Link2FeedCheckIn, student: CurrentStudent, db: DB, now: Now, link2feed: Link2FeedAnswers, response: Response
) -> Link2FeedCheckOut:
    """The student typed their MCP: Link2Feed checks it's theirs and when they last had food anywhere.

    The answer and the cookie say nothing about the MCP. It's forgotten here (L2).
    """
    allows = link2feed_check.check(db, student, details.mcp.get_secret_value(), link2feed, now)
    db.commit()
    checked_until = now + PASS_LIFETIME
    set_pass_cookie(response, make_pass(student, allows, checked_until))
    return Link2FeedCheckOut(
        checked_until=checked_until,
        next_pickup_allowed_on=booking_rules.next_pickup_day(db, student, food_bank_settings(db), allows),
    )


# ---------- holding a time ----------


class HoldIn(BaseModel):
    slot_id: int


@router.post("/holds", status_code=201)
def hold_a_time(details: HoldIn, student: CurrentStudent, db: DB, now: Now, link2feed_allows: Link2FeedChecked) -> HoldOut:
    """Only after the MCP check with Link2Feed (L10): 428 without one, and the page asks for it."""
    hold = booking_rules.hold_slot(db, student, details.slot_id, now, link2feed_allows)
    db.commit()
    return hold_out(hold, db, now)


class StillHereIn(BaseModel):
    # How long ago the student last did something on the page, by the page's own count.
    seconds_since_active: int = Field(ge=0, le=booking_rules.MOST_SECONDS_SINCE_ACTIVE)


@router.post("/holds/still-here")
def still_here(details: StillHereIn, student: CurrentStudent, db: DB, now: Now) -> HoldOut:
    """The student is still choosing: their time is kept a few minutes more (idle release, 18 Nov).

    410 if it was let go already, and the page says why. Sent at most about once a
    minute while they use the page, and when they press "I'm still here".
    """
    hold = booking_rules.still_here(db, student, details.seconds_since_active, now)
    db.commit()
    return hold_out(hold, db, now)


@router.delete("/holds", status_code=204)
def let_go(student: CurrentStudent, db: DB) -> Response:
    booking_rules.let_go(db, student)
    db.commit()
    return Response(status_code=204)


# ---------- booking ----------


class ChoiceIn(BaseModel):
    variety_id: int
    quantity: int = Field(default=1, ge=1, le=99)


class BookingIn(BaseModel):
    items: list[ChoiceIn] = Field(max_length=100)
    # Variety ids, best first.
    substitutes: list[int] = Field(default=[], max_length=100)


@router.post("/bookings", status_code=201)
def book(details: BookingIn, student: CurrentStudent, db: DB, now: Now) -> BookingOut:
    choices = [booking_rules.Choice(choice.variety_id, choice.quantity) for choice in details.items]
    booking = booking_rules.book(db, student, choices, details.substitutes, now)
    db.commit()
    return booking_out(booking, db, now)


@router.post("/my-booking/cancel", status_code=204)
def cancel(student: CurrentStudent, db: DB, now: Now) -> Response:
    booking_rules.cancel(db, student, now)
    db.commit()
    return Response(status_code=204)
