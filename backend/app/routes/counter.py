"""The counter, for staff: handing over a booked bag, and walk-ins (P5, B3, E3, U6, W1, W4, L12, L13).

ID numbers and MCP numbers only ever come in the body of a POST, never in a web address (P10).
Answers never include the student's hash or anything about them (P4).
"""

from datetime import date, datetime

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.deps import DB, CurrentStaff, Now
from app.link2feed import Link2FeedAnswers
from app.models import AuditLog, Booking, CounterItem, Item, PickupDay, Slot, Staff, Student, Variety
from app.problems import NotFound
from app.security.inputs import IdNumber, McpNumber
from app.security.keyed_hash import id_hash
from app.services import booking as booking_rules
from app.services import counter, link2feed_check, missed_pickups, packing
from app.services.booking import Choice
from app.services.photos import photo_urls
from app.services.pickup_days import to_newfoundland
from app.services.settings import food_bank_settings

router = APIRouter(prefix="/api")


# ---------- what the counter can hand out today ----------


class ShelfFood(BaseModel):
    variety_id: int
    variety: str
    item_id: int
    item: str
    photo_url: str | None
    # Left that nobody booked. None: not counted, in stock (decided 12 Nov).
    stock: int | None
    few_left: bool


class CounterLimits(BaseModel):
    item_limit: int
    max_per_item: int


class CounterPage(BaseModel):
    pickup_date: date | None
    is_open: bool
    # Why not, in words, like "Today isn't a pickup day. The next one is Monday, November 9."
    why_not: str | None
    # Walk-ins only during pickup hours (W3), like "Walk-ins are served from 3:30 p.m. to 5:30 p.m., ..."
    walk_ins_open: bool
    walk_ins_why_not: str | None
    # The Walk-in page shows the limits as a reminder: walk-ins choose in person (19 Nov).
    limits: CounterLimits
    # For a gap in a bag the substitutes couldn't fill (U6). Extras aren't listed:
    # nothing at the counter picks them since walk-ins stopped (19 Nov).
    food: list[ShelfFood]


@router.get("/counter")
def counter_page(staff: CurrentStaff, db: DB, now: Now) -> CounterPage:
    settings = food_bank_settings(db)
    day = counter.counter_day(db, now)
    why_not = counter.why_counter_closed(db, day, now)
    walk_ins_why_not = counter.why_walk_ins_closed(db, day, now)
    shelf = counter.on_the_shelf(db)
    urls = photo_urls(db, list({line.item.id for line in shelf}))

    def out(line: counter.ShelfLine) -> ShelfFood:
        return ShelfFood(
            variety_id=line.variety.id,
            variety=line.variety.name,
            item_id=line.item.id,
            item=line.item.name,
            photo_url=urls.get(line.item.id),
            stock=line.variety.stock,
            few_left=line.variety.few_left,
        )

    return CounterPage(
        pickup_date=day.pickup_date if day else None,
        is_open=why_not is None,
        why_not=why_not,
        walk_ins_open=walk_ins_why_not is None,
        walk_ins_why_not=walk_ins_why_not,
        limits=CounterLimits(item_limit=settings.item_limit, max_per_item=settings.max_per_item),
        food=[out(line) for line in shelf if not line.item.is_extra],
    )


# ---------- handing over a booked bag ----------


class BagCode(BaseModel):
    # What the student says, like K3P.
    code: str = Field(min_length=1, max_length=10)


class InBag(BaseModel):
    variety: str
    item_id: int
    item: str
    quantity: int


class GivenAtCounter(BaseModel):
    variety: str
    item: str
    quantity: int
    is_extra: bool


class BagAtCounter(BaseModel):
    id: int
    code: str
    starts_at: datetime
    status: str
    # Why it can't be handed over, like "Bag K3P isn't packed yet...".
    why_not: str | None
    packed_by: str | None
    picked_up_at: datetime | None
    picked_up_by: str | None
    contents: list[InBag]
    sticky_note: list[str]
    # Things the substitutes couldn't replace. The student chooses these from the shelf (U6).
    short: int
    # Once picked up: what they chose from the shelf, and their extras.
    given_at_counter: list[GivenAtCounter]


def bag_at_counter(booking: Booking, db: DB) -> BagAtCounter:
    food, substitutes = packing.food_in(db, booking), packing.substitutes_of(db, booking)
    problem = counter.why_not_hand_over(booking)
    packer = db.get(Staff, booking.packed_by_staff_id) if booking.packed_by_staff_id else None
    giver = db.get(Staff, booking.picked_up_by_staff_id) if booking.picked_up_by_staff_id else None
    return BagAtCounter(
        id=booking.id,
        code=booking.code,
        starts_at=to_newfoundland(db.get(Slot, booking.slot_id).starts_at),
        status=booking.status,
        why_not=problem.message if problem else None,
        packed_by=packer.username if packer else None,
        picked_up_at=to_newfoundland(booking.picked_up_at),
        picked_up_by=giver.username if giver else None,
        contents=[
            InBag(variety=thing.variety.name, item_id=thing.item.id, item=thing.item.name, quantity=thing.quantity)
            for thing in packing.bag_contents(food, substitutes)
        ],
        sticky_note=packing.saved_note(food, substitutes),
        short=len(packing.gaps(food, substitutes)),
        given_at_counter=[
            GivenAtCounter(variety=variety.name, item=item.name, quantity=row.quantity, is_extra=row.is_extra)
            for row, variety, item in db.execute(
                select(CounterItem, Variety, Item)
                .join(Variety, Variety.id == CounterItem.variety_id)
                .join(Item, Item.id == CounterItem.item_id)
                .where(CounterItem.booking_id == booking.id)
                .order_by(CounterItem.is_extra, Item.name)
            )
        ],
    )


@router.post("/counter/find")
def find_a_bag(details: BagCode, staff: CurrentStaff, db: DB, now: Now) -> BagAtCounter:
    """The bag for the code the student says. A POST, so codes don't end up in the browser's history."""
    return bag_at_counter(counter.find_bag(db, details.code, now), db)


class CardNumber(BaseModel):
    # The number on the student's MUN card, when they don't have their code.
    id_number: IdNumber


@router.post("/counter/find-by-card")
def find_a_bag_by_card(details: CardNumber, staff: CurrentStaff, db: DB, now: Now) -> BagAtCounter:
    """Today's bag for this MUN card: no code, say a dead phone (decided 12 Nov).
    A POST, so the ID number never goes in a web address (P10)."""
    looked_up(db, staff, "found_bag_by_card", now)
    return bag_at_counter(counter.find_bag_by_card(db, details.id_number.get_secret_value(), now), db)


def looked_up(db: DB, staff: Staff, action: str, now: datetime) -> None:
    """A line in the activity log: who looked up a card, and when, but not whose (review X3b, 14 Nov).

    Typing a card number tells a volunteer whether it has an account and when it
    can next pick up. The trace is what stops someone checking a friend's card.
    Saved before the look-up, so a look-up that finds nothing leaves a trace too.
    """
    db.add(AuditLog(at=now, staff_id=staff.id, action=action))
    db.commit()


class ChoiceIn(BaseModel):
    variety_id: int
    quantity: int = Field(default=1, ge=1, le=99)


class HandOver(BaseModel):
    code: str = Field(min_length=1, max_length=10)
    # The number on the student's MUN card, checked against the booking (P5).
    id_number: IdNumber
    # The number on their MCP card. Link2Feed's record for it must have the same MUN
    # number (L12), and the visit is saved there (L13). Never kept here (L2).
    mcp: McpNumber
    # What they chose from the shelf for the gaps (U6).
    choices: list[ChoiceIn] = Field(default=[], max_length=100)
    # Extras, by variety id: one of each extra item (E3).
    extras: list[int] = Field(default=[], max_length=100)


class HandedOver(BaseModel):
    code: str
    picked_up_at: datetime
    # The pickup gap counts from today (F1).
    next_pickup_on: date


@router.post("/counter/pickups", status_code=201)
def hand_over(details: HandOver, staff: CurrentStaff, db: DB, now: Now, link2feed: Link2FeedAnswers) -> HandedOver:
    """The bag goes to the student, and the visit into Link2Feed (L12, L13).

    1. Link2Feed: the MCP's record has the number on their MUN card. Asked first,
       before anything here changes.
    2. Ours: the bag is packed and the card matches the booking (P5).
    3. The visit is saved in Link2Feed, then ours is committed. If Link2Feed
       refuses, nothing here is saved, and the volunteer tries again. Saving the
       same visit twice is still one visit.
    """
    id_number = details.id_number.get_secret_value()
    client_id = link2feed_check.match_at_counter(
        link2feed, id_number, details.mcp.get_secret_value(), no_match=link2feed_check.HAND_OVER_NO_MATCH
    )
    booking = counter.hand_over(
        db,
        details.code,
        id_number,
        [Choice(choice.variety_id, choice.quantity) for choice in details.choices],
        details.extras,
        staff,
        now,
    )
    link2feed.save_visit(client_id, db.get(PickupDay, booking.pickup_day_id).pickup_date)
    booking.link2feed_visit = "saved"
    link2feed_check.save_waiting_visits(db, link2feed, booking.student_id, client_id)
    db.commit()
    student = db.get(Student, booking.student_id)
    return HandedOver(
        code=booking.code,
        picked_up_at=to_newfoundland(booking.picked_up_at),
        next_pickup_on=booking_rules.next_pickup_day(db, student, food_bank_settings(db)),
    )


# ---------- walk-ins ----------


class Card(BaseModel):
    """Both cards, like at a hand-over (L15). No old-system question: Link2Feed is the old system."""

    id_number: IdNumber
    mcp: McpNumber


class BookingToCancelOut(BaseModel):
    pickup_date: date
    code: str


class BookingPausedOut(BaseModel):
    """Online booking paused by missed pickups (18 Nov), for the volunteer."""

    missed: int
    # When it comes back by itself, if nobody turns it back on.
    back_on: date


class WalkInCheckOut(BaseModel):
    can_serve: bool
    why_not: str | None
    # No account for this card yet: recording the walk-in makes one.
    new_account: bool
    # W4: their booking for a later day, which serving them now cancels.
    cancels: BookingToCancelOut | None
    # Their online booking is paused: the volunteer can turn it back on after a chat.
    booking_paused: BookingPausedOut | None = None
    # If they're served today, their next pickup day, for "Record this walk-in?" (19 Nov).
    next_pickup_on: date | None = None


@router.post("/walk-ins/check")
def check_a_walk_in(details: Card, staff: CurrentStaff, db: DB, now: Now, link2feed: Link2FeedAnswers) -> WalkInCheckOut:
    """Can this student be served now? Saves nothing but a line saying someone looked (review X3b),
    and any of their visits waiting for Link2Feed (L14): their MCP is here, and it matches.

    Link2Feed first (L15): the MCP's record must have the number on their MUN card, and
    their last visit at any food bank counts toward the gap.
    """
    looked_up(db, staff, "checked_walk_in", now)
    id_number = details.id_number.get_secret_value()
    client_id = link2feed_check.match_at_counter(link2feed, id_number, details.mcp.get_secret_value())
    student = db.scalar(select(Student).where(Student.id_hash == id_hash(id_number)))
    if student is not None and link2feed_check.save_waiting_visits(db, link2feed, student.id, client_id):
        db.commit()
    checked = counter.check_walk_in(db, id_number, now, link2feed_allows=link2feed_check.visits_allow(db, link2feed, client_id))
    return WalkInCheckOut(
        can_serve=checked.can_serve,
        why_not=checked.why_not,
        new_account=checked.new_account,
        cancels=BookingToCancelOut(pickup_date=checked.cancels_on, code=checked.cancels.code) if checked.cancels else None,
        booking_paused=(
            BookingPausedOut(missed=checked.paused.count, back_on=checked.paused.back_on) if checked.paused else None
        ),
        next_pickup_on=checked.next_pickup_on,
    )


class TurnBackOnIn(BaseModel):
    # The card checked a moment ago on the Walk-in page, so it isn't typed again.
    id_number: IdNumber


class TurnedBackOn(BaseModel):
    # How many missed pickups stopped counting.
    forgiven: int


@router.post("/walk-ins/turn-booking-back-on")
def turn_booking_back_on(details: TurnBackOnIn, staff: CurrentStaff, db: DB, now: Now) -> TurnedBackOn:
    """Online booking back on for a student paused by missed pickups, after a short chat (18 Nov).

    Any volunteer can, at the counter: they're the ones who meet the student. Logged with who.
    """
    student = db.scalar(select(Student).where(Student.id_hash == id_hash(details.id_number.get_secret_value())))
    if student is None:
        raise NotFound("There's no account for this card.")
    forgiven = missed_pickups.turn_booking_back_on(db, student, food_bank_settings(db), staff, now)
    db.commit()
    return TurnedBackOn(forgiven=forgiven)


class WalkInIn(BaseModel):
    # No food list: they choose from the shelf in person (19 Nov).
    id_number: IdNumber
    # Their MCP card: checked with Link2Feed, and the visit saved there (L15).
    mcp: McpNumber
    # W4: yes, cancel their booking for a later day and serve them now.
    cancel_booking: bool = False


class WalkInDone(BaseModel):
    served_at: datetime
    new_account: bool
    cancelled: BookingToCancelOut | None
    next_pickup_on: date


@router.post("/walk-ins", status_code=201)
def record_a_walk_in(details: WalkInIn, staff: CurrentStaff, db: DB, now: Now, link2feed: Link2FeedAnswers) -> WalkInDone:
    """A walk-in served (L15): the same order as a hand-over. Link2Feed's match first,
    then ours, then the visit saved in Link2Feed, then ours committed (L13)."""
    id_number = details.id_number.get_secret_value()
    client_id = link2feed_check.match_at_counter(link2feed, id_number, details.mcp.get_secret_value())
    recorded = counter.record_walk_in(
        db,
        id_number,
        details.cancel_booking,
        staff,
        now,
        link2feed_allows=link2feed_check.visits_allow(db, link2feed, client_id),
    )
    link2feed.save_visit(client_id, db.get(PickupDay, recorded.walk_in.pickup_day_id).pickup_date)
    link2feed_check.save_waiting_visits(db, link2feed, recorded.walk_in.student_id, client_id)
    db.commit()
    cancelled = None
    if recorded.cancelled is not None:
        cancelled_day = db.get(PickupDay, recorded.cancelled.pickup_day_id)
        cancelled = BookingToCancelOut(pickup_date=cancelled_day.pickup_date, code=recorded.cancelled.code)
    return WalkInDone(
        served_at=to_newfoundland(recorded.walk_in.served_at),
        new_account=recorded.new_account,
        cancelled=cancelled,
        next_pickup_on=recorded.next_pickup_on,
    )
