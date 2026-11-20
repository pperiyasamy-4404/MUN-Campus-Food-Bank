"""Holding, booking and cancelling, checked straight from app/services/booking.py.

The pickup day is Monday 9 November 2026. With the sample settings, booking
opens Sunday 8 November at 5 pm and closes Monday at 12 pm, St. John's time.
The web side is in test_booking_api.py.
"""

import re
import threading
from datetime import UTC, date, datetime, timedelta
from time import sleep

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.models import (
    Booking,
    BookingItem,
    BookingSubstitute,
    Category,
    Hold,
    Item,
    PickupDay,
    Settings,
    Slot,
    Staff,
    Student,
    Variety,
)
from app.problems import NotFound, Problem
from app.services import booking as rules
from app.services import locks
from app.services.booking import AlreadyBooked, Choice, TimeTaken
from app.services.pickup_days import make_pickup_day
from tests.helpers import MONDAY, TEST_SETTINGS, add, make_staff, make_student, wait_until_someone_is_waiting_for_a_lock

BEFORE_OPEN = datetime(2026, 11, 8, 20, 29, tzinfo=UTC)  # Sunday 4:59 pm
OPEN = datetime(2026, 11, 8, 21, 0, tzinfo=UTC)  # Sunday 5:30 pm
CLOSED = datetime(2026, 11, 9, 15, 30, tzinfo=UTC)  # Monday 12:00 pm
NO_SHOW = datetime(2026, 11, 9, 21, 30, tzinfo=UTC)  # Monday 6:00 pm


@pytest.fixture
def monday(db_with_sample_week) -> PickupDay:
    """Monday's pickup day, with its 12 slots of 1 place each."""
    return make_pickup_day(db_with_sample_week, MONDAY)


def slots_of(db, day: PickupDay) -> list[Slot]:
    return list(db.scalars(select(Slot).where(Slot.pickup_day_id == day.id).order_by(Slot.starts_at)))


@pytest.fixture
def food(db_with_sample_week):
    """Oats in two kinds, chicken, rice, and bread in two kinds (an extra)."""
    db = db_with_sample_week
    breakfast = add(db, Category(name="Breakfast"))
    oats = add(db, Item(name="Oats", category_id=breakfast.id))
    chicken = add(db, Item(name="Canned chicken", category_id=breakfast.id))
    rice = add(db, Item(name="Rice", category_id=breakfast.id))
    bread = add(db, Item(name="Bread", category_id=breakfast.id, is_extra=True))
    return {
        "quick oats": add(db, Variety(item_id=oats.id, name="Quick oats", stock=5)),
        "steel-cut oats": add(db, Variety(item_id=oats.id, name="Steel-cut oats", stock=5)),
        "chicken": add(db, Variety(item_id=chicken.id, name="Chunk chicken", stock=2)),
        "rice": add(db, Variety(item_id=rice.id, name="White rice", stock=5)),
        "bread": add(db, Variety(item_id=bread.id, name="White bread", stock=5)),
        "brown bread": add(db, Variety(item_id=bread.id, name="Whole wheat bread", stock=5)),
    }


def refused(db, kind, call):
    """Expect a refusal, and undo whatever the call did, the way the route's missing commit would."""
    with pytest.raises(kind) as refusal:
        with db.begin_nested():
            call()
    return refusal.value


def booked(db, student: Student, monday: PickupDay, food: dict, *names: str, substitutes=()) -> Booking:
    """A student holds Monday's first free time and books these."""
    free = next(slot for slot in slots_of(db, monday) if slot.booked_count == 0 and not db.scalar(select(Hold).where(Hold.slot_id == slot.id)))
    rules.hold_slot(db, student, free.id, OPEN)
    return rules.book(db, student, [Choice(food[n].id) for n in names], [food[n].id for n in substitutes], OPEN)


# ---------- holding a time (S5, S8) ----------


def test_a_time_is_held_for_10_minutes(db, monday):
    student = make_student(db)
    first = slots_of(db, monday)[0]

    hold = rules.hold_slot(db, student, first.id, OPEN)

    assert (hold.slot_id, hold.held_until) == (first.id, OPEN + timedelta(minutes=10))


@pytest.mark.parametrize(
    "now, message",
    [
        (BEFORE_OPEN, "Booking for Monday, November 9 opens Sunday, November 8 at 5:00 p.m."),
        (CLOSED, "Booking for Monday, November 9 has closed."),
    ],
)
def test_a_time_can_only_be_held_while_booking_is_open(db, monday, now, message):
    with pytest.raises(Problem) as refusal:
        rules.hold_slot(db, make_student(db), slots_of(db, monday)[0].id, now)
    assert refusal.value.message == message


def test_a_closed_day_says_why(db, monday):
    monday.closed_at, monday.closed_reason = OPEN, "snow storm"

    with pytest.raises(Problem, match="The food bank is closed on Monday, November 9. Reason: snow storm"):
        rules.hold_slot(db, make_student(db), slots_of(db, monday)[0].id, OPEN)


def test_one_hold_at_a_time(db, monday):
    """Holding a second time lets go of the first, so nobody can block several at 5 pm."""
    student = make_student(db)
    first, second = slots_of(db, monday)[:2]
    rules.hold_slot(db, student, first.id, OPEN)

    rules.hold_slot(db, student, second.id, OPEN + timedelta(minutes=1))

    assert db.scalars(select(Hold.slot_id).where(Hold.student_id == student.id)).all() == [second.id]


def test_holding_the_same_time_again_adds_no_time(db, monday):
    student = make_student(db)
    first = slots_of(db, monday)[0]
    rules.hold_slot(db, student, first.id, OPEN)

    hold = rules.hold_slot(db, student, first.id, OPEN + timedelta(minutes=9))

    assert hold.held_until == OPEN + timedelta(minutes=10)


def test_a_held_time_is_not_offered_to_others_until_the_hold_runs_out(db, monday):
    first = slots_of(db, monday)[0]
    rules.hold_slot(db, make_student(db), first.id, OPEN)
    ben = make_student(db)

    with pytest.raises(TimeTaken, match="Sorry, that time was just taken"):
        rules.hold_slot(db, ben, first.id, OPEN + timedelta(minutes=9))
    # Free 5 seconds after the 10 minutes, the grace for a last-second Book (review C1).
    rules.hold_slot(db, ben, first.id, OPEN + timedelta(minutes=10, seconds=5))


def test_a_booked_time_is_full(db, monday, food):
    booking = booked(db, make_student(db), monday, food, "rice")

    with pytest.raises(TimeTaken):
        rules.hold_slot(db, make_student(db), booking.slot_id, OPEN)


# ---------- who may book (F1, F2, S6) ----------


def test_one_upcoming_booking_at_a_time(db, monday, food):
    """F2: a booking for Monday means no hold for Thursday."""
    student = make_student(db)
    booked(db, student, monday, food, "rice")
    thursday = make_pickup_day(db, date(2026, 11, 12))

    with pytest.raises(Problem, match="You already have a booking for Monday, November 9"):
        rules.hold_slot(db, student, slots_of(db, thursday)[0].id, datetime(2026, 11, 11, 21, 0, tzinfo=UTC))


def test_after_cancelling_a_day_it_cannot_be_booked_again(db, monday, food):
    """S6: otherwise cancelling and booking again would change the items. A later day is fine."""
    student = make_student(db)
    booked(db, student, monday, food, "rice")
    rules.cancel(db, student, OPEN)

    with pytest.raises(Problem, match="You cancelled your booking for Monday, November 9, so that day can't be booked again"):
        rules.hold_slot(db, student, slots_of(db, monday)[5].id, OPEN)
    thursday = make_pickup_day(db, date(2026, 11, 12))
    rules.hold_slot(db, student, slots_of(db, thursday)[0].id, datetime(2026, 11, 11, 21, 0, tzinfo=UTC))


def test_a_day_already_booked_cannot_be_held_again(db, monday, food):
    """Another time on the same day: they have one already (the words end there, unlike F2's)."""
    student = make_student(db)
    booked(db, student, monday, food, "rice")

    with pytest.raises(Problem, match=r"^You already have a booking for Monday, November 9\.$"):
        rules.hold_slot(db, student, slots_of(db, monday)[5].id, OPEN)


def test_a_day_cancelled_for_them_cannot_be_booked_again_either(db, monday, food):
    """S6 too when it wasn't the student who cancelled: here, they were served as a walk-in
    before Monday (W4). Different words: they didn't cancel it themselves (20 Nov)."""
    student = make_student(db)
    booking = booked(db, student, monday, food, "rice")
    booking.status, booking.cancel_reason, booking.cancelled_at = "cancelled", "walk_in", OPEN
    db.flush()

    with pytest.raises(Problem, match="^Your booking for Monday, November 9 was cancelled, so that day can't be booked again"):
        rules.hold_slot(db, student, slots_of(db, monday)[5].id, OPEN)


@pytest.mark.parametrize(
    "last_pickup, allowed",
    [
        (date(2026, 10, 10), True),  # 30 days before Monday 9 November
        (date(2026, 10, 11), False),  # 29 days
    ],
)
def test_the_pickup_gap_counts_calendar_days(db, monday, last_pickup, allowed):
    """F1: 30 days, from the date of the last pickup to the date of the new one."""
    student = make_student(db)
    student.last_pickup_on = last_pickup

    if allowed:
        rules.hold_slot(db, student, slots_of(db, monday)[0].id, OPEN)
    else:
        with pytest.raises(Problem, match="You can book your next pickup from Thursday, November 12."):
            rules.hold_slot(db, student, slots_of(db, monday)[0].id, OPEN)


@pytest.mark.parametrize("no_shows_count", [False, True])
def test_no_shows_count_toward_the_gap_only_if_the_setting_says_so(db, monday, no_shows_count):
    db.get(Settings, 1).no_shows_count = no_shows_count
    student = make_student(db)
    last_monday = make_pickup_day(db, MONDAY - timedelta(days=7))
    add(
        db,
        Booking(
            student_id=student.id,
            pickup_day_id=last_monday.id,
            slot_id=slots_of(db, last_monday)[0].id,
            code="N2S",
            status="no_show",
            no_show_at=OPEN - timedelta(days=7),
        ),
    )
    settings = db.get(Settings, 1)

    allowed_on = rules.next_pickup_allowed_on(db, student, settings)

    assert allowed_on == (MONDAY + timedelta(days=23) if no_shows_count else None)


# ---------- pressing Book ----------


def test_booking_takes_the_place_and_the_food(db, monday, food):
    student = make_student(db)
    first = slots_of(db, monday)[0]
    rules.hold_slot(db, student, first.id, OPEN)

    booking = rules.book(
        db,
        student,
        [Choice(food["quick oats"].id), Choice(food["chicken"].id)],
        [food["rice"].id, food["steel-cut oats"].id],
        OPEN + timedelta(minutes=4),
    )

    assert re.fullmatch(r"[A-Z][2-9][A-Z]", booking.code)
    assert (booking.status, booking.slot_id, booking.booked_at) == ("booked", first.id, OPEN + timedelta(minutes=4))
    assert first.booked_count == 1
    assert (food["quick oats"].stock, food["chicken"].stock, food["rice"].stock) == (4, 1, 5)  # substitutes aren't reserved (U3)
    assert db.get(Hold, student.id) is None
    ranked = db.scalars(
        select(BookingSubstitute.variety_id).where(BookingSubstitute.booking_id == booking.id).order_by(BookingSubstitute.rank)
    ).all()
    assert ranked == [food["rice"].id, food["steel-cut oats"].id]


def test_booking_needs_a_hold(db, monday, food):
    with pytest.raises(Problem, match="Choose a pickup time first."):
        rules.book(db, make_student(db), [Choice(food["rice"].id)], [], OPEN)


def test_a_hold_that_ran_out_cannot_be_booked(db, monday, food):
    student = make_student(db)
    rules.hold_slot(db, student, slots_of(db, monday)[0].id, OPEN)

    refusal = refused(db, Problem, lambda: rules.book(db, student, [Choice(food["rice"].id)], [], OPEN + timedelta(minutes=10)))

    assert refusal.message == "Your 10 minutes are up, so your time was released. Please choose a time again."
    assert food["rice"].stock == 5


def test_pressing_book_twice_makes_one_booking(db, monday, food):
    """B4: the second press finds the first booking, and says its code."""
    student = make_student(db)
    first = booked(db, student, monday, food, "rice")

    with pytest.raises(AlreadyBooked, match=f"Your code is {first.code}"):
        rules.book(db, student, [Choice(food["rice"].id)], [], OPEN)
    assert db.scalar(select(func.count()).select_from(Booking)) == 1


@pytest.mark.parametrize(
    "items, substitutes, message",
    [
        ([], [], "Please choose at least one item."),
        (["rice", "rice"], [], "Each food can only be added once."),
        (["quick oats", "steel-cut oats"], [], "You can choose up to 1 Oats in total, across all its kinds."),
        (["rice", "bread", "brown bread"], [], "You can choose only one Bread. Extras are limited to one of each."),
        (["rice"], ["rice"], "A backup can't be a food that's already on your list."),
        (["rice"], ["chicken", "chicken"], "Each backup can only be added once."),
        (["rice"], ["bread"], "Bread is an extra, so it can't be a backup."),
    ],
)
def test_the_food_rules(db, monday, food, items, substitutes, message):
    """I3, E3, U2: checked by the code, because they need the settings or other tables."""
    student = make_student(db)
    rules.hold_slot(db, student, slots_of(db, monday)[0].id, OPEN)

    refusal = refused(
        db, Problem, lambda: rules.book(db, student, [Choice(food[n].id) for n in items], [food[n].id for n in substitutes], OPEN)
    )

    assert refusal.message == message


def test_the_item_limit_and_the_substitute_limit(db, monday, food):
    settings = db.get(Settings, 1)
    settings.item_limit, settings.substitute_limit = 2, 1
    student = make_student(db)
    rules.hold_slot(db, student, slots_of(db, monday)[0].id, OPEN)
    three = [Choice(food[n].id) for n in ["quick oats", "chicken", "rice"]]

    assert refused(db, Problem, lambda: rules.book(db, student, three, [], OPEN)).message == (
        "You can choose up to 2 items. Your list has 3."
    )
    two_substitutes = [food["steel-cut oats"].id, food["rice"].id]
    assert refused(db, Problem, lambda: rules.book(db, student, three[:1], two_substitutes, OPEN)).message == (
        "You can choose up to 1 backups."
    )


def test_hidden_food_cannot_be_booked(db, monday, food):
    food["rice"].active = False
    student = make_student(db)
    rules.hold_slot(db, student, slots_of(db, monday)[0].id, OPEN)

    refusal = refused(db, Problem, lambda: rules.book(db, student, [Choice(food["rice"].id)], [], OPEN))

    assert refusal.message == "White rice is no longer available. Please choose something else."


def test_food_that_ran_out_while_choosing(db, monday, food):
    """The whole booking is undone: the place and the other food are untouched (I4)."""
    student = make_student(db)
    first = slots_of(db, monday)[0]
    rules.hold_slot(db, student, first.id, OPEN)
    food["chicken"].stock = 0

    refusal = refused(
        db, TimeTaken, lambda: rules.book(db, student, [Choice(food["rice"].id), Choice(food["chicken"].id)], [], OPEN)
    )

    assert refusal.message == "Sorry, Chunk chicken just ran out. Please choose something else."
    assert (first.booked_count, food["rice"].stock) == (0, 5)
    assert db.get(Hold, student.id) is not None  # still theirs, to choose again


# ---------- cancelling (S6, I6) ----------


def test_cancelling_gives_back_the_place_and_the_food(db, monday, food):
    student = make_student(db)
    booking = booked(db, student, monday, food, "quick oats", "chicken")
    slot = db.get(Slot, booking.slot_id)

    rules.cancel(db, student, OPEN + timedelta(hours=1))

    assert (booking.status, booking.cancel_reason, booking.cancelled_at) == ("cancelled", "student", OPEN + timedelta(hours=1))
    assert (slot.booked_count, food["quick oats"].stock, food["chicken"].stock) == (0, 5, 2)
    # Someone else can have the time straight away.
    rules.hold_slot(db, make_student(db), slot.id, OPEN + timedelta(hours=1))


def test_cancelling_closes_when_booking_closes(db, monday, food):
    student = make_student(db)
    booked(db, student, monday, food, "rice")

    with pytest.raises(Problem, match="Cancellations closed at Monday, November 9 at 12:00 p.m."):
        rules.cancel(db, student, CLOSED)


def test_nothing_to_cancel(db, monday):
    with pytest.raises(NotFound):
        rules.cancel(db, make_student(db), OPEN)


# ---------- at the same moment, on two connections ----------


@pytest.fixture
def world(engine):
    """Committed rows for the race tests: the settings, Monday with two 1-place slots,
    two students, and one tin of chicken. Everything is deleted afterwards."""
    with Session(engine) as db:
        db.add(Settings(**TEST_SETTINGS))
        staff = Staff(username="Race staff", role="volunteer")
        db.add(staff)
        db.flush()
        day = PickupDay(
            pickup_date=MONDAY + timedelta(days=900),
            booking_opens_at=OPEN - timedelta(hours=1),
            booking_closes_at=OPEN + timedelta(hours=18),
            pickup_starts_at=OPEN + timedelta(hours=21),
            pickup_ends_at=OPEN + timedelta(hours=23),
            no_show_at=OPEN + timedelta(hours=24),
        )
        db.add(day)
        db.flush()
        slots = [Slot(pickup_day_id=day.id, starts_at=OPEN + timedelta(days=1, minutes=10 * n), capacity=1) for n in range(2)]
        ana = Student(id_hash="a" * 64, created_by_staff_id=staff.id)
        ben = Student(id_hash="b" * 64, created_by_staff_id=staff.id)
        category = Category(name="Race category")
        db.add_all([*slots, ana, ben, category])
        db.flush()
        item = Item(name="Race item", category_id=category.id)
        db.add(item)
        db.flush()
        tin = Variety(item_id=item.id, name="Last tin", stock=1)
        db.add(tin)
        db.commit()
        ids = {
            "day": day.id,
            "slots": [slot.id for slot in slots],
            "ana": ana.id,
            "ben": ben.id,
            "tin": tin.id,
            "item": item.id,
            "category": category.id,
            "staff": staff.id,
        }
    yield ids
    with engine.begin() as tidy:
        tidy.execute(delete(Booking).where(Booking.pickup_day_id == ids["day"]))
        tidy.execute(delete(Hold).where(Hold.student_id.in_([ids["ana"], ids["ben"]])))
        tidy.execute(delete(Slot).where(Slot.pickup_day_id == ids["day"]))
        tidy.execute(delete(PickupDay).where(PickupDay.id == ids["day"]))
        tidy.execute(delete(Variety).where(Variety.id == ids["tin"]))
        tidy.execute(delete(Item).where(Item.id == ids["item"]))
        tidy.execute(delete(Category).where(Category.id == ids["category"]))
        tidy.execute(delete(Student).where(Student.id.in_([ids["ana"], ids["ben"]])))
        tidy.execute(delete(Staff).where(Staff.id == ids["staff"]))
        tidy.execute(delete(Settings))


def at_the_same_moment(engine, first, second) -> dict:
    """Run first() and, while its transaction is still open, second() on another connection.

    Each gets its own session. first() runs, then waits; second() starts and
    blocks on a lock; then first commits, and second finishes. Returns what
    each one raised, if anything.
    """
    results = {}

    def run_second():
        with Session(engine) as db:
            try:
                second(db)
                db.commit()
                results["second"] = "done"
            except Problem as refusal:
                results["second"] = refusal

    with Session(engine) as db:
        first(db)
        racer = threading.Thread(target=run_second)
        racer.start()
        wait_until_someone_is_waiting_for_a_lock(engine)
        db.commit()
    racer.join(timeout=10)
    return results


def test_two_students_hold_the_last_place_at_the_same_moment(engine, world):
    slot = world["slots"][0]

    results = at_the_same_moment(
        engine,
        lambda db: rules.hold_slot(db, db.get(Student, world["ana"]), slot, OPEN),
        lambda db: rules.hold_slot(db, db.get(Student, world["ben"]), slot, OPEN),
    )

    assert isinstance(results["second"], TimeTaken)
    with Session(engine) as db:
        assert db.scalars(select(Hold.student_id).where(Hold.slot_id == slot)).all() == [world["ana"]]


def test_two_students_book_the_last_tin_at_the_same_moment(engine, world):
    """Each holds their own time. Only one may get the tin (I4)."""
    with Session(engine) as db:
        rules.hold_slot(db, db.get(Student, world["ana"]), world["slots"][0], OPEN)
        db.commit()  # two students, two requests (the lock order is checked per transaction)
        rules.hold_slot(db, db.get(Student, world["ben"]), world["slots"][1], OPEN)
        db.commit()
    tin = [Choice(world["tin"])]

    results = at_the_same_moment(
        engine,
        lambda db: rules.book(db, db.get(Student, world["ana"]), tin, [], OPEN),
        lambda db: rules.book(db, db.get(Student, world["ben"]), tin, [], OPEN),
    )

    assert isinstance(results["second"], TimeTaken)
    assert "Last tin just ran out" in results["second"].message
    with engine.connect() as check:
        assert check.execute(select(Variety.stock).where(Variety.id == world["tin"])).scalar_one() == 0
        assert check.execute(select(func.count()).select_from(Booking).where(Booking.pickup_day_id == world["day"])).scalar_one() == 1


def test_pressing_book_twice_at_the_same_moment(engine, world):
    """B4: a double click sends two requests. The second waits, then finds the booking."""
    with Session(engine) as db:
        rules.hold_slot(db, db.get(Student, world["ana"]), world["slots"][0], OPEN)
        db.commit()
    tin = [Choice(world["tin"])]

    results = at_the_same_moment(
        engine,
        lambda db: rules.book(db, db.get(Student, world["ana"]), tin, [], OPEN),
        lambda db: rules.book(db, db.get(Student, world["ana"]), tin, [], OPEN),
    )

    assert isinstance(results["second"], AlreadyBooked)
    with engine.connect() as check:
        assert check.execute(select(func.count()).select_from(Booking).where(Booking.pickup_day_id == world["day"])).scalar_one() == 1


# ---------- food with no number (decided 12 Nov) ----------


def test_food_with_no_number_can_be_booked_by_anyone_and_keeps_no_number(db, monday, food):
    """Nobody counts the rice, so every student can book it. Nothing is taken off or put back."""
    food["rice"].stock = None
    first = booked(db, make_student(db), monday, food, "rice")
    booked(db, make_student(db), monday, food, "rice")
    assert food["rice"].stock is None

    rules.cancel(db, db.get(Student, first.student_id), OPEN + timedelta(hours=1))

    assert food["rice"].stock is None


# ---------- found by the review, 14 Nov ----------


def test_a_hold_that_just_ran_out_is_kept_for_a_few_seconds(db, monday):
    """C1: Ana presses Book a moment before her 10 minutes end, and her request may
    wait a moment for the slot's lock. Ben can't take the time in those few seconds."""
    ana, ben = make_student(db), make_student(db)
    first = slots_of(db, monday)[0]
    rules.hold_slot(db, ana, first.id, OPEN)
    ends = OPEN + timedelta(minutes=10)

    refused(db, TimeTaken, lambda: rules.hold_slot(db, ben, first.id, ends + timedelta(seconds=1)))
    assert rules.hold_slot(db, ben, first.id, ends + timedelta(seconds=6)).slot_id == first.id


def test_book_says_the_time_was_taken_if_it_filled_up_while_book_waited(db, monday, food):
    """C1: Ana's Book read the clock before her hold ran out, then waited for the
    slot's lock long enough for Ben to hold the time. Ana books it. Ben's Book must
    then say so in words, not answer "Something went wrong" (the database's
    not-over-capacity rule refusing him)."""
    ana, ben = make_student(db), make_student(db)
    first = slots_of(db, monday)[0]
    rice = [Choice(food["rice"].id)]
    rules.hold_slot(db, ana, first.id, OPEN)
    ends = OPEN + timedelta(minutes=10)
    rules.hold_slot(db, ben, first.id, ends + timedelta(seconds=30))
    rules.book(db, ana, rice, [], ends - timedelta(seconds=1))

    refusal = refused(db, TimeTaken, lambda: rules.book(db, ben, rice, [], ends + timedelta(seconds=31)))

    assert refusal.message == "Sorry, that time was just taken. Please choose another one."


@pytest.mark.parametrize("stock", [None, 2], ids=["no number", "counted"])
def test_food_that_ran_out_is_not_put_back_until_someone_checks_the_shelf(db, monday, food, stock):
    """C2: Sam finds no rice while packing one bag. The other bag with rice becomes
    a no-show, which would put its rice back: but there is none on the shelf.
    It stays at 0 until someone checks the shelf (a count, or In stock)."""
    from app.services import no_shows, packing

    rice = food["rice"]
    rice.stock = stock
    first = booked(db, make_student(db), monday, food, "rice")
    second = booked(db, make_student(db), monday, food, "rice")
    packing.pack(db, first.id, [packing.Missing(rice.id)], [], [], make_staff(db), CLOSED)
    assert (rice.stock, rice.ran_out_at) == (0, CLOSED)

    no_shows.mark_no_show(db, second.id, NO_SHOW)

    assert rice.stock == 0


def test_two_bookings_that_draw_the_same_code_both_get_one(db, monday, food, monkeypatch):
    """C8: two students booking different times run side by side, so neither sees
    the other's code yet. If both draw K3P, the second quietly draws again,
    instead of answering "Something went wrong"."""
    first = booked(db, make_student(db), monday, food, "rice")
    other = "X9Y" if first.code != "X9Y" else "Y9X"
    draws = iter([first.code, other])
    monkeypatch.setattr(rules, "_new_code", lambda db, day: next(draws))

    second = booked(db, make_student(db), monday, food, "rice")

    assert second.code == other


def test_a_day_with_every_booking_code_taken_says_so(db, monday, food, monkeypatch):
    """C5: with 1 possible code, the second booking can't get one. It says so, rather than trying forever."""
    monkeypatch.setattr(rules, "CODE_LETTERS", "A")
    monkeypatch.setattr(rules, "CODE_DIGITS", "2")
    booked(db, make_student(db), monday, food, "rice")

    refusal = refused(db, Problem, lambda: booked(db, make_student(db), monday, food, "rice"))

    assert "couldn't create a booking code" in refusal.message


def test_two_bookings_with_each_others_food_as_substitutes_never_trap_each_other(engine, world, monkeypatch):
    """Found by the load test with 4 server processes (13 Nov): a deadlock, so a 500.

    Ana books oats with peanut butter as a substitute; Ben books peanut butter
    with oats as a substitute. Saving a substitute makes the database take a
    light lock on that food (to check it still exists). Taken last, out of
    order, Ana held oats and waited for peanut butter while Ben held peanut
    butter and waited for oats. book() now takes every food's lock, booked or
    substitute, lowest id first.

    To make it happen every time, each booking is paused just after taking its
    food's locks (in _new_code, the step before anything is saved), and both
    are let go together.
    """
    with Session(engine) as db:
        butter_item = Item(name="Race butter", category_id=world["category"])
        db.add(butter_item)
        db.flush()
        oats = Variety(item_id=world["item"], name="Race oats", stock=None)
        butter = Variety(item_id=butter_item.id, name="Race peanut butter", stock=None)
        db.add_all([oats, butter])
        db.flush()
        ids = {"oats": oats.id, "butter": butter.id, "butter_item": butter_item.id}
        rules.hold_slot(db, db.get(Student, world["ana"]), world["slots"][0], OPEN)
        db.commit()  # two students, two requests (the lock order is checked per transaction)
        rules.hold_slot(db, db.get(Student, world["ben"]), world["slots"][1], OPEN)
        db.commit()

    paused = {"ana": threading.Event(), "ben": threading.Event()}
    go = threading.Event()
    real_new_code = rules._new_code

    def pause_here(db, day):
        paused[threading.current_thread().name].set()
        go.wait(timeout=10)
        return real_new_code(db, day)

    monkeypatch.setattr(rules, "_new_code", pause_here)
    results = {}

    def book(student_id, food, substitute):
        name = threading.current_thread().name
        with Session(engine) as db:
            try:
                rules.book(db, db.get(Student, student_id), [Choice(food)], [substitute], OPEN)
                db.commit()
                results[name] = "booked"
            except Exception as error:  # noqa: BLE001 - a deadlock is exactly what this test looks for
                results[name] = type(error).__name__

    def ben_waiting_for_a_lock() -> bool:
        with engine.connect() as watcher:
            return watcher.execute(
                text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND wait_event_type = 'Lock'")
            ).scalar_one() > 0

    try:
        ana = threading.Thread(target=book, name="ana", args=(world["ana"], ids["oats"], ids["butter"]))
        ben = threading.Thread(target=book, name="ben", args=(world["ben"], ids["butter"], ids["oats"]))
        ana.start()
        assert paused["ana"].wait(timeout=10)
        ben.start()
        # Ben either reaches the same point (the old order: he holds peanut butter),
        # or waits for Ana's lock on the oats first (the new order: he holds nothing yet).
        for _ in range(200):
            if paused["ben"].is_set() or ben_waiting_for_a_lock():
                break
            sleep(0.05)
        go.set()
        ana.join(timeout=15)
        ben.join(timeout=15)

        assert results == {"ana": "booked", "ben": "booked"}
    finally:
        go.set()
        with engine.begin() as tidy:
            tidy.execute(delete(Booking).where(Booking.pickup_day_id == world["day"]))
            tidy.execute(delete(Variety).where(Variety.id.in_([ids["oats"], ids["butter"]])))
            tidy.execute(delete(Item).where(Item.id == ids["butter_item"]))


def test_one_student_holds_two_different_times_from_two_phones_at_the_same_moment(engine, world):
    """Found by the load test with 4 server processes (13 Nov): a 500.

    Each phone locked only its own slot, so neither waited: both saw no hold and
    both saved one, and the second broke "one hold per student". Now holding
    locks the student first, like booking: the second phone waits, finds the
    first one's hold, and moves it to its own time (the newest choice wins).
    """
    first_slot, second_slot = world["slots"]

    results = at_the_same_moment(
        engine,
        lambda db: rules.hold_slot(db, db.get(Student, world["ana"]), first_slot, OPEN),
        lambda db: rules.hold_slot(db, db.get(Student, world["ana"]), second_slot, OPEN),
    )

    assert results == {"second": "done"}
    with Session(engine) as db:
        assert db.scalars(select(Hold.slot_id).where(Hold.student_id == world["ana"])).all() == [second_slot]



def test_a_book_waiting_as_its_hold_ends_still_books_and_nobody_else_gets_the_time(engine, world):
    """C1 as a real race, with two clocks (review M2, 15 Nov).

    Ana presses Book a tenth of a second before her 10 minutes end. Her request
    waits for the slot, which another request holds for a moment. Meanwhile Ben
    tries to hold the same time, one second after Ana's hold ran out by his clock,
    and gets to the slot first. The 5 seconds' grace refuses him, then Ana is booked.
    Before C1, Ben could hold it in that second, and his Book later broke the
    one-student-per-place rule: a 500.
    """
    slot = world["slots"][0]
    with Session(engine) as db:
        rules.hold_slot(db, db.get(Student, world["ana"]), slot, OPEN)
        db.commit()
    hold_ends = OPEN + timedelta(minutes=10)
    results = {}

    def run(name, work):
        with Session(engine) as db:
            try:
                work(db)
                db.commit()
                results[name] = "done"
            except Problem as refusal:
                results[name] = refusal

    ana_books = lambda db: rules.book(db, db.get(Student, world["ana"]), [Choice(world["tin"])], [], hold_ends - timedelta(seconds=0.1))  # noqa: E731
    ben_holds = lambda db: rules.hold_slot(db, db.get(Student, world["ben"]), slot, hold_ends + timedelta(seconds=1))  # noqa: E731

    with Session(engine) as other_request:
        locks.slot(other_request, slot)  # a moment's wait on the slot, like any other request on it
        # Ben waits first, so he reaches the slot first (the database lets waiters in
        # in order), while Ana's Book is still waiting: only the grace can refuse him.
        ben = threading.Thread(target=run, args=("ben", ben_holds))
        ben.start()
        wait_until_someone_is_waiting_for_a_lock(engine)
        ana = threading.Thread(target=run, args=("ana", ana_books))
        ana.start()
        wait_until_someone_is_waiting_for_a_lock(engine, at_least=2)
        other_request.commit()
    ana.join(timeout=10)
    ben.join(timeout=10)

    assert results["ana"] == "done"
    assert isinstance(results["ben"], TimeTaken)
    assert results["ben"].message == "Sorry, that time was just taken. Please choose another one."
    with engine.connect() as check:
        assert check.execute(select(Slot.booked_count).where(Slot.id == slot)).scalar_one() == 1



# ---------- extras, booked too (E1, E3, decided 15 Nov) ----------


def test_extras_are_booked_on_top_of_the_list(db, monday, food):
    """Bread and eggs are booked like food since 15 Nov (they were only asked for at the
    counter). They don't count toward the item limit, and come off the count like food."""
    db.get(Settings, 1).item_limit = 1

    bag = booked(db, make_student(db), monday, food, "rice", "bread")

    lines = db.scalars(select(BookingItem.variety_id).where(BookingItem.booking_id == bag.id)).all()
    assert set(lines) == {food["rice"].id, food["bread"].id}
    assert (food["rice"].stock, food["bread"].stock) == (4, 4)


def test_an_extra_is_one_of_each(db, monday, food):
    student = make_student(db)
    rules.hold_slot(db, student, slots_of(db, monday)[0].id, OPEN)

    refusal = refused(db, Problem, lambda: rules.book(db, student, [Choice(food["rice"].id), Choice(food["bread"].id, 2)], [], OPEN))

    assert refusal.message == "You can choose only one Bread. Extras are limited to one of each."


def test_the_next_pickup_day_is_a_real_pickup_day(db_with_sample_week):
    """UX review B2 (15 Nov): the words name a day with pickups (Mondays and Thursdays
    here), never a Wednesday, and skip a closed day."""
    db = db_with_sample_week
    wednesday = date(2026, 11, 11)
    thursday = make_pickup_day(db, date(2026, 11, 12))

    assert rules.first_pickup_day_from(db, wednesday) == thursday.pickup_date
    assert rules.first_pickup_day_from(db, thursday.pickup_date) == thursday.pickup_date

    thursday.closed_at, thursday.closed_reason = OPEN, "Snow"
    db.flush()
    assert rules.first_pickup_day_from(db, wednesday) == date(2026, 11, 16)  # Monday, not made yet
