"""Idle release (18 Nov, Prakash: like bank apps): a held time is let go when the
student does nothing on the page for 3 minutes, so it opens for others.

The 10 minutes still end the hold however busy they are. While the student uses
the page, it says so (POST /api/holds/still-here), and the time is kept until 3
minutes after they last did something. The page's side is pages/idleRelease.ts.

The other tests turn this off (tests/helpers.py), so here it's turned on: 3 minutes.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import Category, Hold, Item, PickupDay, Settings, Slot, Variety
from app.services import booking as rules
from app.services.booking import AlreadyBooked, Choice, HoldRanOut, TimeTaken
from app.services.pickup_days import make_pickup_day
from tests.helpers import MONDAY, add, log_in, make_student, stop_the_clock_at

OPEN = datetime(2026, 11, 8, 21, 0, tzinfo=UTC)  # Sunday 5:30 pm: booking for Monday is open

AWAY = "You were inactive for 3 minutes, so your time was released. Please choose a time again."
MINUTES_RAN_OUT = "Your 10 minutes are up, so your time was released. Please choose a time again."
# Past the 5 seconds a hold that ran out is still kept (HOLD_GRACE).
JUST_AFTER = timedelta(seconds=6)


@pytest.fixture
def monday(db_with_sample_week) -> PickupDay:
    """Monday's pickup day, with idle release on: 3 minutes, as the food bank has it."""
    db = db_with_sample_week
    db.get(Settings, 1).idle_minutes = 3
    db.flush()
    return make_pickup_day(db, MONDAY)


@pytest.fixture
def first(db, monday) -> Slot:
    """Monday's first time, with one place."""
    return db.scalars(select(Slot).where(Slot.pickup_day_id == monday.id).order_by(Slot.starts_at)).first()


@pytest.fixture
def rice(db, monday) -> Variety:
    grains = add(db, Category(name="Grains"))
    return add(db, Variety(item_id=add(db, Item(name="Rice", category_id=grains.id)).id, name="White rice", stock=5))


def at(minutes: float):
    return OPEN + timedelta(minutes=minutes)


# ---------- the rules ----------


def test_a_held_time_is_kept_for_3_minutes_at_first(db, first):
    hold = rules.hold_slot(db, make_student(db), first.id, OPEN)

    assert (hold.held_until, hold.held_at_most_until) == (at(3), at(10))


def test_a_time_nobody_is_using_goes_to_someone_else(db, first):
    rules.hold_slot(db, make_student(db), first.id, OPEN)
    other = make_student(db)

    with pytest.raises(TimeTaken):
        with db.begin_nested():
            rules.hold_slot(db, other, first.id, at(2))
    hold = rules.hold_slot(db, other, first.id, at(3) + JUST_AFTER)

    assert hold.student_id == other.id


def test_still_here_keeps_it_3_minutes_after_they_last_did_something(db, first):
    student = make_student(db)
    rules.hold_slot(db, student, first.id, OPEN)

    # At 2 minutes, the page says they last tapped 30 seconds ago.
    hold = rules.still_here(db, student, 30, at(2))

    assert hold.held_until == at(2 - 0.5 + 3)


def test_still_here_never_keeps_it_past_the_10_minutes(db, first):
    student = make_student(db)
    rules.hold_slot(db, student, first.id, OPEN)
    for minute in range(2, 10, 2):
        rules.still_here(db, student, 0, at(minute))

    hold = rules.still_here(db, student, 0, at(9))

    assert hold.held_until == at(10)


def test_still_here_never_makes_it_shorter(db, first):
    """A late "still here" about a tap long ago can't take time away."""
    student = make_student(db)
    rules.hold_slot(db, student, first.id, OPEN)

    hold = rules.still_here(db, student, 120, at(1))

    assert hold.held_until == at(3)


def test_a_time_let_go_cannot_be_kept_by_saying_still_here(db, first):
    student = make_student(db)
    rules.hold_slot(db, student, first.id, OPEN)

    with pytest.raises(HoldRanOut) as refusal:
        rules.still_here(db, student, 0, at(3))

    assert refusal.value.message == AWAY


def test_book_after_being_away_says_so(db, first, rice):
    student = make_student(db)
    rules.hold_slot(db, student, first.id, OPEN)

    with pytest.raises(HoldRanOut) as refusal:
        rules.book(db, student, [Choice(rice.id)], [], at(4))

    assert refusal.value.message == AWAY


def test_book_after_using_all_10_minutes_says_the_minutes_ran_out(db, first, rice):
    student = make_student(db)
    rules.hold_slot(db, student, first.id, OPEN)
    for minute in range(2, 10, 2):
        rules.still_here(db, student, 0, at(minute))

    with pytest.raises(HoldRanOut) as refusal:
        rules.book(db, student, [Choice(rice.id)], [], at(10))

    assert refusal.value.message == MINUTES_RAN_OUT


def test_still_there_and_booking_within_the_3_minutes_books(db, first, rice):
    student = make_student(db)
    rules.hold_slot(db, student, first.id, OPEN)
    rules.still_here(db, student, 0, at(2.5))

    booking = rules.book(db, student, [Choice(rice.id)], [], at(5))

    assert booking.slot_id == first.id


def test_holding_the_same_time_again_after_being_away_starts_afresh(db, first):
    """The "Keep 3:30" button after being away: a fresh 10 minutes, and 3 at first."""
    student = make_student(db)
    rules.hold_slot(db, student, first.id, OPEN)

    hold = rules.hold_slot(db, student, first.id, at(4))

    assert (hold.held_until, hold.held_at_most_until) == (at(7), at(14))


def test_still_here_without_a_held_time(db, first, rice):
    student = make_student(db)
    with pytest.raises(HoldRanOut, match="Choose a pickup time first."):
        with db.begin_nested():
            rules.still_here(db, student, 0, OPEN)

    # Booked meanwhile, on another phone: the page shows the booking.
    rules.hold_slot(db, student, first.id, OPEN)
    rules.book(db, student, [Choice(rice.id)], [], at(1))
    with pytest.raises(AlreadyBooked):
        rules.still_here(db, student, 0, at(1))


def test_idle_minutes_as_long_as_the_hold_turn_it_off(db, first):
    db.get(Settings, 1).idle_minutes = 10
    db.flush()

    hold = rules.hold_slot(db, make_student(db), first.id, OPEN)

    assert hold.held_until == hold.held_at_most_until == at(10)


def test_the_page_cannot_say_a_tap_was_too_long_ago(db, first):
    student = make_student(db)
    rules.hold_slot(db, student, first.id, OPEN)
    for seconds in (-1, rules.MOST_SECONDS_SINCE_ACTIVE + 1):
        with pytest.raises(ValueError):
            rules.still_here(db, student, seconds, at(1))


# ---------- the page's addresses ----------


@pytest.fixture
def student_logged_in(client, db, first):
    student = make_student(db)
    log_in(client, db, student, OPEN)
    stop_the_clock_at(OPEN)
    return student


def test_holding_a_time_says_both_times(client, first, student_logged_in):
    held = client.post("/api/holds", json={"slot_id": first.id}).json()

    assert (held["seconds_left"], held["seconds_until_let_go"]) == (600, 180)
    mine = client.get("/api/my-booking").json()
    assert mine["limits"]["idle_minutes"] == 3
    assert mine["hold"]["seconds_until_let_go"] == 180


def test_still_here_on_the_page(client, first, student_logged_in):
    client.post("/api/holds", json={"slot_id": first.id})
    stop_the_clock_at(at(2))

    response = client.post("/api/holds/still-here", json={"seconds_since_active": 0})

    assert response.status_code == 200
    assert (response.json()["seconds_left"], response.json()["seconds_until_let_go"]) == (480, 180)


def test_a_time_let_go_is_gone_from_the_page(client, db, first, student_logged_in):
    """410: the page goes back to the times and says why, like any time that ran out."""
    client.post("/api/holds", json={"slot_id": first.id})
    stop_the_clock_at(at(3))

    response = client.post("/api/holds/still-here", json={"seconds_since_active": 0})

    assert (response.status_code, response.json()) == (410, {"detail": AWAY})
    assert client.get("/api/my-booking").json()["hold"] is None
    # The row stays until the jobs tidy it up, but counts as free.
    assert db.get(Hold, student_logged_in.id) is not None


@pytest.mark.parametrize("seconds", [-1, rules.MOST_SECONDS_SINCE_ACTIVE + 1, "soon"])
def test_still_here_checks_what_the_page_sends(client, first, student_logged_in, seconds):
    client.post("/api/holds", json={"slot_id": first.id})

    response = client.post("/api/holds/still-here", json={"seconds_since_active": seconds})

    assert response.status_code == 422


def test_only_a_logged_in_student_says_still_here(client, db_with_sample_week):
    response = client.post("/api/holds/still-here", json={"seconds_since_active": 0})

    assert response.status_code == 401

