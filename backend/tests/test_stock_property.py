"""The stock always adds up, whatever happens in whatever order (review M2, 15 Nov).

Hypothesis makes up hundreds of pickup days: random students book random food,
some cancel, some bags are packed, some unpacked again, some handed over, the
no-show job runs, volunteers fix pickups both ways, and sometimes the day is
closed. Each step is one transaction, like one request: refused steps change
nothing. After every step it checks two things that must always be true:

1. Every tin is in exactly one place: still on the shelf to book (stock), or in
   a booking that's booked, packed or picked up. Cancelling, a no-show, closing
   the day or fixing a pickup back to a no-show puts it back. So for each food,
   stock + food in those bookings = what we started with.
2. Each time's booked count is its bookings that aren't cancelled.

There's plenty of every food here (1,000), so nothing runs out and nothing is
marked out of stock: those rules stop at 0 on purpose (C2, I6), and they have
tests of their own.
"""

from collections import Counter
from datetime import UTC, datetime

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from sqlalchemy import func, select

from app.models import Booking, BookingItem, Category, Item, Slot, Variety
from app.problems import Problem
from app.security.keyed_hash import id_hash
from app.services import booking as booking_rules
from app.services import counter, day_changes, no_shows, packing
from app.services.booking import Choice
from app.services.pickup_days import make_pickup_day
from tests.helpers import MONDAY, add, make_staff
from app.models import Student

OPEN = datetime(2026, 11, 8, 21, 0, tzinfo=UTC)  # Sunday 5:30 pm: booking is open
PACKING = datetime(2026, 11, 9, 16, 0, tzinfo=UTC)  # Monday 12:30 pm
COUNTER = datetime(2026, 11, 9, 19, 10, tzinfo=UTC)  # Monday 3:40 pm
AFTER_NO_SHOWS = datetime(2026, 11, 9, 21, 35, tzinfo=UTC)  # Monday 6:05 pm

STUDENTS = 6
FOODS = 4
PLENTY = 1000
LIVE = ("booked", "packed", "picked_up")

# Each student's story for the day, in order: book, then maybe cancel; maybe packed,
# maybe unpacked again; maybe handed over; after the no-show job, maybe a fix.
story = st.fixed_dictionaries(
    {
        "foods": st.sets(st.integers(0, FOODS - 1), min_size=1, max_size=FOODS),
        # Odds that let most stories reach the counter and the fixes.
        "cancel": st.integers(0, 4).map(lambda n: n == 0),  # 1 in 5
        "pack": st.integers(0, 4).map(lambda n: n > 0),  # 4 in 5
        "unpack": st.integers(0, 3).map(lambda n: n == 0),  # 1 in 4
        "hand over": st.integers(0, 4).map(lambda n: n > 1),  # 3 in 5
        "fix": st.sampled_from([None, None, "fix to picked up", "fix to no-show"]),
    }
)
WHEN = [OPEN, PACKING, COUNTER, AFTER_NO_SHOWS]


def _mixed(data, events_by_student: dict[int, list]) -> list:
    """Everyone's steps shuffled together, each student's own still in order."""
    turns = [n for n, events in events_by_student.items() for _ in events]
    order = data.draw(st.permutations(turns))
    left = {n: list(events) for n, events in events_by_student.items()}
    return [left[n].pop(0) for n in order]


@settings(max_examples=150, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(stories=st.lists(story, min_size=1, max_size=STUDENTS), close_after=st.integers(-6 * STUDENTS, 2 * STUDENTS), data=st.data())
def test_the_stock_always_adds_up(db_with_sample_week, stories, close_after, data):
    db = db_with_sample_week
    booking = _mixed(data, {n: [("book", n, s["foods"])] + ([("cancel", n, None)] if s["cancel"] else []) for n, s in enumerate(stories)})
    if close_after >= 0:  # about 1 day in 4 is closed, part way through booking
        booking.insert(min(close_after, len(booking)), ("close", 0, None))
    packing_steps = _mixed(data, {n: [("pack", n, None)] * s["pack"] + [("unpack", n, None)] * (s["pack"] and s["unpack"]) for n, s in enumerate(stories)})
    counter_steps = [("hand over", n, None) for n, s in enumerate(stories) if s["hand over"]]
    fixes = _mixed(data, {n: [(s["fix"], n, None)] if s["fix"] else [] for n, s in enumerate(stories)})
    steps = [(0, step) for step in booking] + [(1, step) for step in packing_steps] + [(2, step) for step in counter_steps]
    steps += [(3, ("no-shows", 0, None))] + [(3, step) for step in fixes]

    example = db.begin_nested()  # each example starts from the same database
    try:
        _play(db, steps)
    finally:
        example.rollback()


def _play(db, steps):
    day = make_pickup_day(db, MONDAY)
    staff = make_staff(db, "Sam")
    category = add(db, Category(name="Pantry"))
    foods = []
    for n in range(FOODS):
        item = add(db, Item(name=f"Food {n}", category_id=category.id))
        foods.append(add(db, Variety(item_id=item.id, name=f"Kind {n}", stock=PLENTY)))
    cards = [f"20260{n:04d}" for n in range(STUDENTS)]
    students = [add(db, Student(id_hash=id_hash(card), created_by_staff_id=staff.id)) for card in cards]
    db.flush()

    def bag_of(n):
        return db.scalar(select(Booking).where(Booking.student_id == students[n].id).order_by(Booking.id.desc()))

    for phase, (what, n, food_numbers) in steps:
        now = WHEN[phase]
        bag = bag_of(n)
        try:
            with db.begin_nested():  # one request: a refusal undoes all of it
                if what == "book":
                    free = db.scalar(
                        select(Slot).where(Slot.pickup_day_id == day.id, Slot.booked_count == 0).order_by(Slot.starts_at)
                    )
                    booking_rules.hold_slot(db, students[n], free.id, now)
                    booking_rules.book(db, students[n], [Choice(foods[f].id) for f in sorted(food_numbers)], [], now)
                elif what == "cancel":
                    booking_rules.cancel(db, students[n], now)
                elif what == "close":
                    day_changes.close_day(db, MONDAY, "Snow storm", staff, now)
                elif bag is None:
                    continue
                elif what == "pack":
                    packing.pack(db, bag.id, [], [], [], staff, now)
                elif what == "unpack":
                    packing.unpack(db, bag.id, staff, now)
                elif what == "hand over":
                    counter.hand_over(db, bag.code, cards[n], [], [], staff, now)
                elif what == "no-shows":
                    for due in no_shows.due_no_shows(db, now):
                        no_shows.mark_no_show(db, due, now)
                elif what == "fix to picked up":
                    no_shows.fix_to_picked_up(db, bag.id, staff, now)
                elif what == "fix to no-show":
                    no_shows.fix_to_no_show(db, bag.id, staff, now)
        except Problem:
            pass  # refused, like a page saying why: nothing changed
        _check(db, day, foods, f"after {what} (student {n})")


def _check(db, day, foods, when):
    in_bookings = Counter(
        dict(
            db.execute(
                select(BookingItem.variety_id, func.sum(BookingItem.quantity))
                .join(Booking, Booking.id == BookingItem.booking_id)
                .where(Booking.status.in_(LIVE))
                .group_by(BookingItem.variety_id)
            ).all()
        )
    )
    for food in foods:
        db.refresh(food)
        assert food.stock + in_bookings[food.id] == PLENTY, f"{food.name} doesn't add up {when}"

    for slot in db.scalars(select(Slot).where(Slot.pickup_day_id == day.id)):
        db.refresh(slot)
        taken = db.scalar(select(func.count()).select_from(Booking).where(Booking.slot_id == slot.id, Booking.status != "cancelled"))
        assert slot.booked_count == taken, f"a slot's booked count is wrong {when}"
