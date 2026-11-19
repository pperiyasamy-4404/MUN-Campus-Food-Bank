"""Helpers for tests that use the database: making rows, and expecting a rule to refuse."""

import secrets
from contextlib import contextmanager
from datetime import UTC, date, datetime, time, timedelta
from time import sleep

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.deps import get_now
from app.main import app
from app.models import Booking, Category, Item, PickupDay, Settings, Slot, Staff, Student, Variety
from app.sample_data import SAMPLE_SETTINGS
from app.services import accounts

# The tests' own pickup afternoon: 3:30 to 5:30 pm, no-shows at 6 pm, and booking opening
# at 5 pm the day before. Fixed here, so the tests check the rules on the same timeline
# whatever the food bank's real times are (those are in app/sample_data.py and the
# coordinator's settings: 3:30 to 7:30 since 13 Nov, booking 2 days before since 15 Nov).
#
# Idle release is off here (idle minutes = the 10 hold minutes, 18 Nov), so each test of
# the 10 minutes stays about the 10 minutes. tests/test_idle_release.py turns it on.
TEST_SETTINGS = SAMPLE_SETTINGS | {"no_show_time": time(18, 0), "booking_opens_days_before": 1, "idle_minutes": 10}
TEST_PICKUP_HOURS = [(1, time(15, 30), time(17, 30)), (4, time(15, 30), time(17, 30))]

MONDAY = date(2026, 11, 9)
THURSDAY = date(2026, 11, 12)


@contextmanager
def refused_by(db, rule: str):
    """Expect the database to refuse what happens inside the block, because of the named rule.

    Checking the rule's name makes sure the test fails for the right reason, not
    because some other rule (like a missing value) happened to refuse it.
    """
    with pytest.raises(IntegrityError) as refusal:
        with db.begin_nested():
            yield
            db.flush()
    refused_rule = refusal.value.orig.diag.constraint_name
    assert refused_rule == rule, f"refused by {refused_rule}, not {rule}"


def stop_the_clock_at(moment: datetime) -> None:
    """Make the server think it is this moment. The client fixture puts the real clock back."""
    app.dependency_overrides[get_now] = lambda: moment


def new_hash() -> str:
    """A made-up HMAC: 64 characters of 0-9 and a-f."""
    return secrets.token_hex(32)


def add(db, row):
    db.add(row)
    db.flush()
    return row


def make_settings(db, **changes) -> Settings:
    return add(db, Settings(**(TEST_SETTINGS | changes)))


def make_staff(db, username: str | None = None, role: str = "volunteer") -> Staff:
    return add(db, Staff(username=username or f"volunteer-{secrets.token_hex(3)}", role=role))


def make_student(db) -> Student:
    return add(db, Student(id_hash=new_hash(), created_by_staff_id=make_staff(db).id))


def make_day(db, on: date = MONDAY) -> PickupDay:
    """A pickup day with sample times: opens 5 pm the day before, closes 12 pm,
    pickup 3:30 to 5:30 pm, no-show 6 pm."""
    opens = datetime.combine(on - timedelta(days=1), time(20, 30), tzinfo=UTC)
    return add(
        db,
        PickupDay(
            pickup_date=on,
            booking_opens_at=opens,
            booking_closes_at=opens + timedelta(hours=19),
            pickup_starts_at=opens + timedelta(hours=22, minutes=30),
            pickup_ends_at=opens + timedelta(hours=24, minutes=30),
            no_show_at=opens + timedelta(hours=25),
        ),
    )


def make_slot(db, day: PickupDay | None = None, capacity: int = 1, minutes_in: int = 0) -> Slot:
    day = day or make_day(db)
    starts_at = datetime.combine(day.pickup_date, time(19, 0), tzinfo=UTC) + timedelta(minutes=minutes_in)
    return add(db, Slot(pickup_day_id=day.id, starts_at=starts_at, capacity=capacity))


def make_variety(db, stock: int | None = 5) -> Variety:
    name = secrets.token_hex(3)
    category = add(db, Category(name=f"Category {name}"))
    item = add(db, Item(name=f"Item {name}", category_id=category.id))
    return add(db, Variety(item_id=item.id, name=f"Variety {name}", stock=stock))


def make_booking(db, student: Student | None = None, slot: Slot | None = None, code: str = "K3P", **columns) -> Booking:
    student = student or make_student(db)
    slot = slot or make_slot(db)
    return add(
        db,
        Booking(student_id=student.id, slot_id=slot.id, pickup_day_id=slot.pickup_day_id, code=code, **columns),
    )


# ---------- accounts ----------

# Made-up card numbers. Nothing in the test database ever has them as text.
ID_NUMBER = "202398765"
OTHER_ID_NUMBER = "202311111"
PASSWORD = "blue kettle on the stove"


def student_with_password(db, now: datetime, id_number: str = ID_NUMBER, password: str = PASSWORD) -> Student:
    """A student who got a setup code at the counter and chose a password with it."""
    issued = accounts.give_student_setup_code(db, id_number, make_staff(db), now)
    return accounts.set_student_password(db, id_number, issued.code, password, None, now)


def coordinator(db, username: str = "Alex") -> Staff:
    return make_staff(db, username=username, role="coordinator")


def volunteer_with_password(db, now: datetime, username: str = "Sam", password: str = PASSWORD) -> Staff:
    """A volunteer the coordinator added, who chose a password with their setup code."""
    volunteer, issued = accounts.add_volunteer(db, username, coordinator(db, f"Coordinator {username}"), now)
    accounts.set_staff_password(db, username, issued.code, password, None, now)
    return volunteer


# ---------- two connections at once ----------


def wait_until_someone_is_waiting_for_a_lock(engine, seconds: float = 5, at_least: int = 1) -> None:
    """Give the second connection time to reach the database and start waiting for the first one's lock.

    at_least: how many connections must be waiting, for a race of three.
    """
    deadline = datetime.now(UTC) + timedelta(seconds=seconds)
    with engine.connect() as watcher:
        while datetime.now(UTC) < deadline:
            waiting = watcher.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND wait_event_type = 'Lock'"
                )
            ).scalar_one()
            if waiting >= at_least:
                return
            watcher.rollback()
            sleep(0.05)


def mcp_of(id_number: str) -> str:
    """A test student's made-up MCP, like the demo's: the last 3 digits of the ID number, 4 times."""
    return id_number[-3:] * 4


def sign_up(link2feed, id_number: str, visits: tuple = ()) -> str:
    """The student, signed up in the pretend Link2Feed at a counter (L4). Returns their MCP."""
    link2feed.add_person(mcp_of(id_number), id_number, f"student{id_number[-3:]}@example.com", visits=visits)
    return mcp_of(id_number)


def log_in(client, db, account: Staff | Student, now: datetime) -> None:
    """Log the test's browser in as this account, without the slow password check.

    The password side is tested in test_login_api.py. Here it would only add a
    tenth of a second of argon2 to every test.
    """
    from app.security.sessions import COOKIE, start_session

    ticket, _ = start_session(db, account, now)
    db.flush()
    client.cookies.set(COOKIE, ticket)
