"""Missed pickups pause online booking (the president's ask, decided 18 Nov).

3 missed pickups in the last 12 months, rolling, pause online booking. Walk-ins
still work. A volunteer can turn it back on at the counter; a coordinator can
excuse one miss for a good reason. app/services/missed_pickups.py.

The pickup day is Monday 9 November 2026: booking opens Sunday 5 pm, no-shows at 6 pm.
"""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import AuditLog, Category, Item, MissedPickup, PickupDay, Settings, Slot, Student, Variety
from app.problems import Problem
from app.security.keyed_hash import id_hash
from app.services import booking as booking_rules
from app.services import missed_pickups, no_shows, packing, retention
from app.services.booking import Choice
from app.services.missed_pickups import NotPaused
from app.services.pickup_days import make_pickup_day
from tests.helpers import ID_NUMBER, MONDAY, add, coordinator, log_in, make_staff, mcp_of, refused_by, sign_up, stop_the_clock_at

OPEN = datetime(2026, 11, 8, 21, 0, tzinfo=UTC)  # Sunday 5:30 pm: booking for Monday is open
TODAY = date(2026, 11, 8)  # that Sunday, in St. John's
PACKING = datetime(2026, 11, 9, 16, 0, tzinfo=UTC)  # Monday 12:30 pm
COUNTER = datetime(2026, 11, 9, 19, 10, tzinfo=UTC)  # Monday 3:40 pm: walk-ins open
NO_SHOW = datetime(2026, 11, 9, 21, 30, tzinfo=UTC)  # Monday 6:00 pm
AFTER = datetime(2026, 11, 9, 21, 45, tzinfo=UTC)  # Monday 6:15 pm

PAUSED_FROM = "Online booking is paused because you've missed 3 pickups in the last 12 months."


@pytest.fixture
def monday(db_with_sample_week) -> PickupDay:
    return make_pickup_day(db_with_sample_week, MONDAY)


@pytest.fixture
def oats(db_with_sample_week) -> Variety:
    db = db_with_sample_week
    pantry = add(db, Category(name="Pantry"))
    return add(db, Variety(item_id=add(db, Item(name="Oats", category_id=pantry.id)).id, name="Quick oats", stock=5))


@pytest.fixture
def student(db_with_sample_week) -> Student:
    """The student whose MUN card has ID_NUMBER."""
    db = db_with_sample_week
    return add(db, Student(id_hash=id_hash(ID_NUMBER), created_by_staff_id=make_staff(db).id))


def missed(db, student: Student, *days_ago: int) -> list[MissedPickup]:
    """Misses from before, whose bookings' details are already deleted (only the date is kept)."""
    return [add(db, MissedPickup(student_id=student.id, missed_on=TODAY - timedelta(days=ago))) for ago in days_ago]


def settings(db) -> Settings:
    return db.get(Settings, 1)


def standing(db, student: Student, now: datetime = OPEN) -> missed_pickups.Standing:
    return missed_pickups.standing(db, student.id, settings(db), now)


def first_slot(db, day: PickupDay) -> Slot:
    return db.scalars(select(Slot).where(Slot.pickup_day_id == day.id, Slot.booked_count == 0).order_by(Slot.starts_at)).first()


def missed_bag(db, monday, student, oats):
    """Booked Sunday, packed Monday, not picked up: the 6 pm job makes it a no-show."""
    booking_rules.hold_slot(db, student, first_slot(db, monday).id, OPEN)
    bag = booking_rules.book(db, student, [Choice(oats.id)], [], OPEN)
    packing.pack(db, bag.id, [], [], [], make_staff(db), PACKING)
    no_shows.mark_no_show(db, bag.id, NO_SHOW)
    return bag


# ---------- noting a miss ----------


def test_the_no_show_job_notes_the_miss_with_its_date_only(db, monday, student, oats):
    bag = missed_bag(db, monday, student, oats)

    [row] = db.scalars(select(MissedPickup)).all()
    assert (row.student_id, row.booking_id, row.missed_on) == (student.id, bag.id, MONDAY)
    assert (row.excused_at, row.forgiven_at) == (None, None)


def test_fixing_a_pickup_takes_the_miss_away_and_back(db, monday, student, oats):
    bag = missed_bag(db, monday, student, oats)
    lee = make_staff(db, "Lee")

    no_shows.fix_to_picked_up(db, bag.id, lee, AFTER)
    assert db.scalars(select(MissedPickup)).all() == []

    no_shows.fix_to_no_show(db, bag.id, lee, AFTER)
    assert db.scalar(select(MissedPickup.booking_id)) == bag.id


def test_a_miss_is_noted_once(db, monday, student, oats):
    bag = missed_bag(db, monday, student, oats)

    missed_pickups.note_missed(db, bag)

    assert len(db.scalars(select(MissedPickup)).all()) == 1


def test_one_miss_per_bag_in_the_database_too(db, monday, student, oats):
    bag = missed_bag(db, monday, student, oats)
    with refused_by(db, "uq_missed_pickups_booking_id"):
        db.add(MissedPickup(student_id=student.id, booking_id=bag.id, missed_on=MONDAY))


# ---------- counting: the last 12 months, rolling ----------


def test_three_misses_in_a_year_pause_online_booking(db, monday, student):
    missed(db, student, 300, 200, 10)

    now = standing(db, student)

    assert (now.count, now.paused) == (3, True)
    # Back by itself when the oldest is a year old: 300 days ago + 365.
    assert now.back_on == TODAY + timedelta(days=65)
    with pytest.raises(Problem) as refusal:
        booking_rules.hold_slot(db, student, first_slot(db, monday).id, OPEN)
    assert refusal.value.message.startswith(PAUSED_FROM)
    assert "You can still come as a walk-in" in refusal.value.message
    # 19 Nov: what to do, not who can do it.
    assert refusal.value.message.endswith("To book online sooner, please visit the counter and speak with a volunteer.")
    assert "Online booking will be available again on Tuesday, January 12" in refusal.value.message


def test_a_miss_counts_for_365_days_then_drops_off(db, student):
    missed(db, student, 364, 200, 10)
    assert standing(db, student).paused

    assert not standing(db, student, OPEN + timedelta(days=1)).paused


def test_the_page_says_a_note_after_one_miss_and_a_warning_after_two(db, student):
    assert missed_pickups.student_saying(standing(db, student)) is None

    missed(db, student, 30)
    level, words = missed_pickups.student_saying(standing(db, student))
    assert level == "note"
    assert words == (
        "You missed your pickup on Friday, October 9. Missed pickups count for 12 months, and 3 will pause online "
        "booking. If you can't make it, please cancel before booking closes."
    )

    missed(db, student, 10)
    level, words = missed_pickups.student_saying(standing(db, student))
    assert level == "warning"
    assert words.startswith("You've missed 2 pickups in the last 12 months. One more will pause online booking")


def test_excused_and_forgiven_misses_dont_count(db, student):
    rows = missed(db, student, 300, 200, 10)
    rows[0].excused_at = OPEN
    db.flush()
    assert (standing(db, student).count, standing(db, student).paused) == (2, False)

    rows[1].forgiven_at = OPEN
    db.flush()
    assert standing(db, student).count == 1


def test_a_limit_of_0_turns_the_rule_off(db, monday, student):
    missed(db, student, 30, 20, 10, 5)
    settings(db).no_show_limit = 0
    db.flush()

    assert not standing(db, student).paused
    assert missed_pickups.student_saying(standing(db, student)) is None
    assert booking_rules.hold_slot(db, student, first_slot(db, monday).id, OPEN).student_id == student.id


def test_the_window_is_a_setting(db, student):
    missed(db, student, 100, 50, 10)
    settings(db).no_show_window_days = 90
    db.flush()

    assert standing(db, student).count == 2


# ---------- staff ----------


def test_a_volunteer_turns_online_booking_back_on(db, monday, student):
    missed(db, student, 300, 200, 10)
    sam = make_staff(db, "Sam")

    assert missed_pickups.turn_booking_back_on(db, student, settings(db), sam, OPEN) == 3

    assert (standing(db, student).count, standing(db, student).paused) == (0, False)
    log = db.scalar(select(AuditLog).where(AuditLog.action == "turned_booking_back_on"))
    assert (log.staff_id, log.student_id) == (sam.id, student.id)
    # They can book online again.
    assert booking_rules.hold_slot(db, student, first_slot(db, monday).id, OPEN).student_id == student.id


def test_turning_back_on_a_booking_that_isnt_paused_is_refused(db, student):
    missed(db, student, 10)

    with pytest.raises(NotPaused):
        missed_pickups.turn_booking_back_on(db, student, settings(db), make_staff(db), OPEN)


def test_a_coordinator_excuses_a_miss_and_can_count_it_again(db, monday, student, oats):
    bag = missed_bag(db, monday, student, oats)
    alex = coordinator(db)

    missed_pickups.excuse(db, bag.id, True, alex, AFTER)
    assert missed_pickups.state_of(db, bag, settings(db)) == "excused"
    assert bag.status == "no_show"  # still a no-show in the weekly totals

    missed_pickups.excuse(db, bag.id, False, alex, AFTER)
    assert missed_pickups.state_of(db, bag, settings(db)) == "counts"
    actions = db.scalars(select(AuditLog.action).where(AuditLog.booking_id == bag.id).order_by(AuditLog.id)).all()
    assert actions[-2:] == ["excused_no_show", "counted_no_show_again"]


def test_only_a_miss_that_counts_can_be_excused(db, monday, student, oats):
    bag = missed_bag(db, monday, student, oats)
    no_shows.fix_to_picked_up(db, bag.id, make_staff(db), AFTER)

    with pytest.raises(Problem, match="isn't a missed pickup that counts"):
        missed_pickups.excuse(db, bag.id, True, coordinator(db), AFTER)


def test_a_miss_forgiven_at_the_counter_cant_be_excused(db, monday, student, oats):
    """Turning booking back on forgave it already: excusing it too would mean nothing (20 Nov)."""
    missed(db, student, 10, 20)
    bag = missed_bag(db, monday, student, oats)
    missed_pickups.turn_booking_back_on(db, student, settings(db), make_staff(db), AFTER)

    with pytest.raises(Problem, match="no longer counts, because online booking was turned back on"):
        missed_pickups.excuse(db, bag.id, True, coordinator(db), AFTER)


def test_excusing_twice_is_logged_once(db, monday, student, oats):
    """Two coordinators press Excuse at the same time, say: one line in the activity log."""
    bag = missed_bag(db, monday, student, oats)
    alex = coordinator(db)

    missed_pickups.excuse(db, bag.id, True, alex, AFTER)
    missed_pickups.excuse(db, bag.id, True, alex, AFTER)

    assert db.scalars(select(AuditLog.action).where(AuditLog.booking_id == bag.id, AuditLog.action == "excused_no_show")).all() == [
        "excused_no_show"
    ]


# ---------- tidying up ----------


def test_misses_that_no_longer_count_are_deleted(db, student):
    missed(db, student, 400, 365, 364)

    tidied = retention.tidy_up(db, OPEN)

    assert tidied.missed_pickups == 2
    assert db.scalars(select(MissedPickup.missed_on)).all() == [TODAY - timedelta(days=364)]


# ---------- the student's booking page ----------


@pytest.fixture
def student_logged_in(client, db, monday, student):
    log_in(client, db, student, OPEN)
    stop_the_clock_at(OPEN)
    return student


def test_the_booking_page_says_when_booking_is_paused(client, db, monday, student_logged_in):
    missed(db, student_logged_in, 300, 200, 10)

    mine = client.get("/api/my-booking").json()["missed_pickups"]

    assert {key: mine[key] for key in ("limit", "count", "paused", "back_on", "level")} == {
        "limit": 3,
        "count": 3,
        "paused": True,
        "back_on": "2027-01-12",
        "level": "paused",
    }
    assert mine["saying"].startswith(PAUSED_FROM)
    response = client.post("/api/holds", json={"slot_id": first_slot(db, monday).id})
    assert response.json()["detail"].startswith(PAUSED_FROM)


def test_the_booking_page_with_no_misses(client, student_logged_in):
    assert client.get("/api/my-booking").json()["missed_pickups"] == {
        "limit": 3,
        "count": 0,
        "paused": False,
        "back_on": None,
        "level": None,
        "saying": None,
    }


def test_nothing_about_misses_while_the_rule_is_off(client, db, student_logged_in):
    settings(db).no_show_limit = 0
    db.flush()

    assert client.get("/api/my-booking").json()["missed_pickups"] is None


# ---------- the walk-in desk ----------


@pytest.fixture
def at_the_counter(client, db, monday, student, link2feed):
    """Monday 3:40 pm, walk-ins open, Sam logged in, and the student paused by 3 misses."""
    sign_up(link2feed, ID_NUMBER)
    missed(db, student, 300, 200, 10)
    log_in(client, db, make_staff(db, "Sam"), COUNTER)
    stop_the_clock_at(COUNTER)


def test_the_walk_in_check_shows_the_pause(client, at_the_counter):
    checked = client.post("/api/walk-ins/check", json={"id_number": ID_NUMBER, "mcp": mcp_of(ID_NUMBER)}).json()

    assert checked["can_serve"] is True  # walk-ins still work
    assert checked["booking_paused"] == {"missed": 3, "back_on": "2027-01-12"}


def test_a_volunteer_turns_booking_back_on_at_the_counter(client, at_the_counter):
    response = client.post("/api/walk-ins/turn-booking-back-on", json={"id_number": ID_NUMBER})

    assert (response.status_code, response.json()) == (200, {"forgiven": 3})
    assert client.post("/api/walk-ins/check", json={"id_number": ID_NUMBER, "mcp": mcp_of(ID_NUMBER)}).json()["booking_paused"] is None
    again = client.post("/api/walk-ins/turn-booking-back-on", json={"id_number": ID_NUMBER})
    assert (again.status_code, again.json()) == (409, {"detail": "Online booking isn't paused for this student."})


def test_turning_back_on_a_card_with_no_account(client, at_the_counter):
    response = client.post("/api/walk-ins/turn-booking-back-on", json={"id_number": "202300000"})

    assert response.status_code == 404


def test_only_staff_turn_booking_back_on(client, db_with_sample_week):
    response = client.post("/api/walk-ins/turn-booking-back-on", json={"id_number": ID_NUMBER})

    assert response.status_code == 401


# ---------- Fix a pickup ----------


@pytest.fixture
def after_the_day(client, db, monday, student, oats):
    """Monday is over, and the student's bag was a no-show."""
    bag = missed_bag(db, monday, student, oats)
    stop_the_clock_at(AFTER)
    return bag


def test_the_fix_page_says_the_miss_counts(client, db, after_the_day):
    log_in(client, db, make_staff(db, "Lee"), AFTER)

    [bag] = client.get("/api/fixes").json()["bags"]

    assert (bag["status"], bag["missed"]) == ("no_show", "counts")


def test_only_a_coordinator_excuses(client, db, after_the_day):
    log_in(client, db, make_staff(db, "Lee"), AFTER)

    response = client.post(f"/api/fixes/{after_the_day.id}/excuse", json={"excused": True})

    assert response.status_code == 403


def test_a_coordinator_excuses_on_the_fix_page(client, db, after_the_day):
    log_in(client, db, coordinator(db), AFTER)

    excused = client.post(f"/api/fixes/{after_the_day.id}/excuse", json={"excused": True})
    assert (excused.status_code, excused.json()["missed"]) == (200, "excused")

    counted = client.post(f"/api/fixes/{after_the_day.id}/excuse", json={"excused": False})
    assert counted.json()["missed"] == "counts"
