"""The packing queue and packing one bag, for staff (K1, U4-U8, R2).

Volunteers see each bag's code and food, never anything about the student (P4).
"""

from datetime import date, datetime

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.deps import DB, CurrentStaff, Now
from app.models import Booking, PickupDay, Slot, Staff
from app.services import packing
from app.services.packing import Missing
from app.services.refill import Outcome
from app.services.pickup_days import to_newfoundland

router = APIRouter(prefix="/api")


# ---------- the queue ----------


class QueueDay(BaseModel):
    pickup_date: date
    # Packing starts when booking closes (K1).
    packing_starts_at: datetime
    # The first pickup time, if the day has any.
    pickup_starts_at: datetime | None
    no_show_at: datetime
    can_pack: bool
    # Why not, in words, like "Packing for Monday, November 9 starts at 12:00 p.m., ..."
    why_not: str | None


class QueueBag(BaseModel):
    id: int
    code: str
    starts_at: datetime
    status: str
    things: int
    # Booked food that another volunteer found none of on the shelf (U7).
    ran_out: list[str]
    packed_at: datetime | None
    packed_by: str | None
    # Still to pack, and a volunteer opened it: "Sam is packing" (decided 12 Nov).
    packing_by: str | None
    packing_since: datetime | None
    packing_is_you: bool
    # Handed over at the counter: when, and by whom (UX review B1, 15 Nov).
    picked_up_at: datetime | None = None
    picked_up_by: str | None = None
    # Still to pack, and its pickup time has come: the student may be at the counter already.
    late: bool = False


class ComingDay(BaseModel):
    """A later pickup day that already has bags booked: shown, not packed yet (13 Nov night)."""

    pickup_date: date
    packing_starts_at: datetime
    bags: list[QueueBag]


class PackingQueue(BaseModel):
    # The day being packed now, or packed next. None if no pickup days are coming up.
    day: QueueDay | None
    bags: list[QueueBag]
    # The next days after it with bags booked already, so a booking is never out of sight.
    coming_up: list[ComingDay] = []


# How many later days the queue looks ahead.
DAYS_AHEAD = 2


def _queue_bags(db, day: PickupDay, staff: Staff, now: datetime) -> list[QueueBag]:
    return [
        QueueBag(
            id=bag.booking.id,
            code=bag.booking.code,
            starts_at=to_newfoundland(bag.starts_at),
            status=bag.booking.status,
            things=bag.things,
            ran_out=bag.ran_out,
            packed_at=to_newfoundland(bag.booking.packed_at),
            packed_by=bag.packed_by,
            packing_by=bag.packing_by,
            packing_since=to_newfoundland(bag.booking.packing_started_at) if bag.packing_by else None,
            packing_is_you=bag.packing_by is not None and bag.booking.packing_by_staff_id == staff.id,
            picked_up_at=to_newfoundland(bag.booking.picked_up_at),
            picked_up_by=bag.picked_up_by,
            late=bag.booking.status == "booked" and bag.starts_at <= now,
        )
        for bag in packing.queue(db, day)
    ]


def _coming_up(db, after: PickupDay, staff: Staff, now: datetime) -> list[ComingDay]:
    later = db.scalars(
        select(PickupDay)
        .where(PickupDay.pickup_date > after.pickup_date, PickupDay.closed_at.is_(None))
        .order_by(PickupDay.pickup_date)
        .limit(DAYS_AHEAD)
    ).all()
    days = [
        ComingDay(
            pickup_date=day.pickup_date,
            packing_starts_at=to_newfoundland(day.booking_closes_at),
            bags=_queue_bags(db, day, staff, now),
        )
        for day in later
    ]
    return [day for day in days if day.bags]


@router.get("/packing")
def packing_queue(staff: CurrentStaff, db: DB, now: Now) -> PackingQueue:
    day = packing.packing_day(db, now)
    if day is None:
        return PackingQueue(day=None, bags=[])
    why_not = packing.why_not_pack(day, now)
    return PackingQueue(
        day=QueueDay(
            pickup_date=day.pickup_date,
            packing_starts_at=to_newfoundland(day.booking_closes_at),
            pickup_starts_at=to_newfoundland(db.scalar(select(func.min(Slot.starts_at)).where(Slot.pickup_day_id == day.id))),
            no_show_at=to_newfoundland(day.no_show_at),
            can_pack=why_not is None,
            why_not=why_not,
        ),
        bags=_queue_bags(db, day, staff, now),
        coming_up=_coming_up(db, day, staff, now),
    )


# ---------- one bag ----------


class BagFood(BaseModel):
    variety_id: int
    variety: str
    item: str
    quantity: int
    # How many weren't on the shelf. Saved when the bag is packed, 0 before.
    missing: int
    # When a volunteer found none on the shelf, maybe while packing another bag (U7).
    ran_out_at: datetime | None
    # A booked extra (since 15 Nov): if none is left, the bag goes without it.
    is_extra: bool = False


class BagSubstitute(BaseModel):
    rank: int
    variety_id: int
    variety: str
    item: str
    # Once packed: the booked food it went in for.
    replaced: str | None


class Bag(BaseModel):
    id: int
    code: str
    pickup_date: date
    starts_at: datetime
    status: str
    packed_at: datetime | None
    packed_by: str | None
    can_pack: bool
    why_not: str | None
    # Packed by mistake? It can be undone until the bag is handed over (decided 7 Nov).
    can_unpack: bool
    food: list[BagFood]
    substitutes: list[BagSubstitute]
    # Once packed: what was written on the sticky note (U8).
    sticky_note: list[str]


def bag_out(booking: Booking, db: DB, now: datetime) -> Bag:
    day = db.get(PickupDay, booking.pickup_day_id)
    slot = db.get(Slot, booking.slot_id)
    food = packing.food_in(db, booking)
    substitutes = packing.substitutes_of(db, booking)
    names = {line.variety.id: line.variety.name for line in food}
    problem = packing.why_not_this_bag(db, booking, day, now)
    packer = db.get(Staff, booking.packed_by_staff_id) if booking.packed_by_staff_id else None
    return Bag(
        id=booking.id,
        code=booking.code,
        pickup_date=day.pickup_date,
        starts_at=to_newfoundland(slot.starts_at),
        status=booking.status,
        packed_at=to_newfoundland(booking.packed_at),
        packed_by=packer.username if packer else None,
        can_pack=problem is None,
        why_not=problem.message if problem else None,
        can_unpack=packing.why_not_unpack(booking, day, now) is None,
        food=[
            BagFood(
                variety_id=line.variety.id,
                variety=line.variety.name,
                item=line.item.name,
                quantity=line.row.quantity,
                missing=line.row.missing,
                ran_out_at=to_newfoundland(line.variety.ran_out_at),
                is_extra=line.item.is_extra,
            )
            for line in food
        ],
        substitutes=[
            BagSubstitute(
                rank=line.row.rank,
                variety_id=line.variety.id,
                variety=line.variety.name,
                item=line.item.name,
                replaced=names.get(line.row.replaces_variety_id) if line.row.replaces_variety_id else None,
            )
            for line in substitutes
        ],
        sticky_note=packing.saved_note(food, substitutes) if booking.packed_at else [],
    )


@router.get("/packing/bags/{booking_id}")
def one_bag(booking_id: int, staff: CurrentStaff, db: DB, now: Now) -> Bag:
    return bag_out(packing.find_bag(db, booking_id), db, now)


# ---------- who is packing it (decided 12 Nov) ----------


class StartIn(BaseModel):
    # True: the volunteer was warned that someone else opened it, and packs it anyway.
    anyway: bool = False


class WhoIsPackingOut(BaseModel):
    yours: bool
    by: str
    since: datetime


@router.post("/packing/bags/{booking_id}/start")
def start_packing(booking_id: int, details: StartIn, staff: CurrentStaff, db: DB, now: Now) -> WhoIsPackingOut:
    """The page opens a bag to pack. If someone else opened it first, it says who, and changes nothing."""
    who = packing.start_packing(db, booking_id, staff, now, details.anyway)
    db.commit()
    return WhoIsPackingOut(yours=who.yours, by=who.by, since=to_newfoundland(who.since))


# ---------- the plan, and Packed ----------


class MissingIn(BaseModel):
    variety_id: int
    # How many weren't on the shelf. Leave it out for "none at all".
    how_many: int | None = Field(default=None, ge=1, le=99)


class Findings(BaseModel):
    # Booked food that isn't on the shelf, in the order the volunteer found out.
    missing: list[MissingIn] = Field(default=[], max_length=100)
    # Substitutes the volunteer looked for and found none of.
    not_on_shelf: list[int] = Field(default=[], max_length=100)

    def missing_food(self) -> list[Missing]:
        return [Missing(found.variety_id, found.how_many) for found in self.missing]


class SubstitutePlan(BaseModel):
    rank: int
    variety_id: int
    outcome: Outcome
    # For "use": the booked food it goes in for.
    replaces: str | None


class PlanOut(BaseModel):
    substitutes: list[SubstitutePlan]
    sticky_note: list[str]
    # Things in the bag once it's packed, and things booked. Fewer in the bag
    # means the student chooses the rest at the counter (U6).
    in_bag: int
    booked: int
    # The substitutes to put in, best first. The page sends these back with Packed.
    uses: list[int]


def plan_out(plan: packing.Plan) -> PlanOut:
    names = plan.names()
    replaces = {used: names[gap] for gap, used in plan.refill.swaps if used is not None}
    return PlanOut(
        substitutes=[
            SubstitutePlan(
                rank=line.row.rank,
                variety_id=line.variety.id,
                outcome=plan.refill.outcomes[line.variety.id],
                replaces=replaces.get(line.variety.id),
            )
            for line in plan.substitutes
        ],
        sticky_note=plan.sticky_note(),
        in_bag=plan.in_bag(),
        booked=plan.booked(),
        uses=plan.refill.used,
    )


@router.post("/packing/bags/{booking_id}/plan")
def what_goes_in(booking_id: int, findings: Findings, staff: CurrentStaff, db: DB, now: Now) -> PlanOut:
    """Works out the refill for what the volunteer found so far. Saves nothing."""
    return plan_out(packing.plan(db, booking_id, findings.missing_food(), findings.not_on_shelf, now))


class PackedIn(Findings):
    # What the plan said to put in. If it has changed since, Packed is refused (409).
    uses: list[int] = Field(default=[], max_length=100)
    # Food someone else marked out of stock that this volunteer found (Found it).
    # It comes off every other bag's list too (decided 12 Nov).
    found: list[int] = Field(default=[], max_length=100)


@router.post("/packing/bags/{booking_id}/packed")
def packed(booking_id: int, details: PackedIn, staff: CurrentStaff, db: DB, now: Now) -> Bag:
    packing.pack(
        db, booking_id, details.missing_food(), details.not_on_shelf, details.uses, staff, now, found=details.found
    )
    db.commit()
    return bag_out(packing.find_bag(db, booking_id), db, now)


@router.post("/packing/bags/{booking_id}/unpack")
def undo_packed(booking_id: int, staff: CurrentStaff, db: DB, now: Now) -> Bag:
    """Packed by mistake: the bag goes back to "to pack", and its substitutes back on the shelf."""
    packing.unpack(db, booking_id, staff, now)
    db.commit()
    return bag_out(packing.find_bag(db, booking_id), db, now)
