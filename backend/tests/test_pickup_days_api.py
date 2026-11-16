"""GET /api/pickup-days: the upcoming pickup days and their slots."""

from datetime import UTC, date, time

from sqlalchemy import select

from app.config import config
from app.models import Slot
from app.routes import pickup_days as pickup_days_route
from app.services.pickup_days import make_pickup_day, newfoundland_moment
from tests.helpers import stop_the_clock_at


def at(on: date, clock: time):
    """A Newfoundland clock time, as the UTC moment the server's clock would give."""
    return newfoundland_moment(on, clock).astimezone(UTC)


def pickup_days(client):
    response = client.get("/api/pickup-days")
    assert response.status_code == 200
    return response.json()


def test_a_day_comes_with_its_slots_in_newfoundland_time(client, db_with_sample_week):
    """Winter time is UTC-3:30, so the times end in -03:30 (T1)."""
    make_pickup_day(db_with_sample_week, date(2026, 11, 9))
    stop_the_clock_at(at(date(2026, 11, 4), time(12, 0)))

    [day] = pickup_days(client)

    assert day["pickup_date"] == "2026-11-09"
    assert day["booking_opens_at"] == "2026-11-08T17:00:00-03:30"
    assert day["booking_closes_at"] == "2026-11-09T12:00:00-03:30"
    assert day["booking_status"] == "not_open_yet"
    assert day["closed_reason"] is None
    # 3:30 to 5:30 pm in 10-minute slots: 12 of them, the last at 5:20 (S1).
    assert len(day["slots"]) == 12
    first = day["slots"][0]
    assert (first["starts_at"], first["free"]) == ("2026-11-09T15:30:00-03:30", True)
    assert isinstance(first["id"], int)
    assert day["slots"][-1]["starts_at"] == "2026-11-09T17:20:00-03:30"


def test_a_summer_day_is_shown_in_summer_time(client, db_with_sample_week):
    """Summer time is UTC-2:30. The clock time students see stays 3:30 pm."""
    make_pickup_day(db_with_sample_week, date(2026, 7, 13))
    stop_the_clock_at(at(date(2026, 7, 1), time(9, 0)))

    [day] = pickup_days(client)

    assert day["booking_opens_at"] == "2026-07-12T17:00:00-02:30"
    assert day["slots"][0]["starts_at"] == "2026-07-13T15:30:00-02:30"


def test_past_days_are_left_out_and_today_is_kept(client, db_with_sample_week):
    for pickup_date in [date(2026, 11, 2), date(2026, 11, 5), date(2026, 11, 9)]:
        make_pickup_day(db_with_sample_week, pickup_date)
    stop_the_clock_at(at(date(2026, 11, 5), time(16, 0)))

    assert [day["pickup_date"] for day in pickup_days(client)] == ["2026-11-05", "2026-11-09"]


def test_today_means_today_in_newfoundland(client, db_with_sample_week):
    """At 11 pm on Thursday in St. John's it is already Friday in UTC. Thursday still counts as today."""
    make_pickup_day(db_with_sample_week, date(2026, 11, 5))
    stop_the_clock_at(at(date(2026, 11, 5), time(23, 0)))

    assert [day["pickup_date"] for day in pickup_days(client)] == ["2026-11-05"]


def test_booking_status_is_worked_out_from_the_clock(client, db_with_sample_week):
    make_pickup_day(db_with_sample_week, date(2026, 11, 9))
    stop_the_clock_at(at(date(2026, 11, 8), time(17, 0)))

    [day] = pickup_days(client)

    assert day["booking_status"] == "open"


def test_a_slot_says_only_free_or_taken(client, db_with_sample_week):
    """X3c (review, 14 Nov): anyone can see this list without logging in. With 3
    students per time and 1 booked, it says "free", not "2 places left", so nobody
    can count how many students booked each time."""
    day = make_pickup_day(db_with_sample_week, date(2026, 11, 9))
    first, second = db_with_sample_week.scalars(
        select(Slot).where(Slot.pickup_day_id == day.id).order_by(Slot.starts_at).limit(2)
    ).all()
    first.capacity, first.booked_count = 3, 1
    second.booked_count = 1
    db_with_sample_week.flush()
    stop_the_clock_at(at(date(2026, 11, 4), time(12, 0)))

    [day_out] = pickup_days(client)

    assert [slot["free"] for slot in day_out["slots"][:2]] == [True, False]
    assert "places_left" not in day_out["slots"][0]


def test_a_closed_day_says_why(client, db_with_sample_week):
    day = make_pickup_day(db_with_sample_week, date(2026, 11, 9))
    day.closed_at = at(date(2026, 11, 7), time(10, 0))
    day.closed_reason = "Snow storm"
    db_with_sample_week.flush()
    stop_the_clock_at(at(date(2026, 11, 8), time(18, 0)))

    [day_out] = pickup_days(client)

    assert day_out["booking_status"] == "day_closed"
    assert day_out["closed_reason"] == "Snow storm"


def test_no_pickup_days_is_an_empty_list(client, db_with_sample_week):
    assert pickup_days(client) == []



def test_the_seconds_until_booking_opens_come_from_the_servers_clock(client, db_with_sample_week):
    # The page counts down from this, so a phone with a wrong clock still shows the right countdown (13 Nov).
    make_pickup_day(db_with_sample_week, date(2026, 11, 9))
    stop_the_clock_at(at(date(2026, 11, 8), time(14, 45)))

    [day] = pickup_days(client)
    assert day["seconds_until_booking_opens"] == (2 * 60 + 15) * 60  # opens at 5 pm

    stop_the_clock_at(at(date(2026, 11, 8), time(17, 30)))
    [day] = pickup_days(client)
    assert day["seconds_until_booking_opens"] == 0


# ---------- kept for a second at the 5 pm rush (review H6, 14 Nov) ----------


def test_the_times_are_read_once_a_second_at_most(client, db_with_sample_week, monkeypatch):
    """At 5 pm hundreds of phones ask for the times at once. They were waiting at the
    door for a database connection (3 to 6 seconds in the load test), not for slow SQL.
    What the database said is now kept for 1 second, and everyone in it shares it."""
    monkeypatch.setattr(config, "pickup_days_kept_seconds", 1.0)
    clock = [100.0]
    monkeypatch.setattr(pickup_days_route, "_seconds", lambda: clock[0])
    day = make_pickup_day(db_with_sample_week, date(2026, 11, 9))
    stop_the_clock_at(at(date(2026, 11, 8), time(17, 30)))
    assert pickup_days(client)[0]["slots"][0]["free"] is True

    # Someone books the first time.
    first = db_with_sample_week.scalars(select(Slot).where(Slot.pickup_day_id == day.id).order_by(Slot.starts_at)).first()
    first.booked_count = first.capacity
    db_with_sample_week.flush()

    clock[0] = 100.9
    assert pickup_days(client)[0]["slots"][0]["free"] is True  # kept: up to a second old
    clock[0] = 101.0
    assert pickup_days(client)[0]["slots"][0]["free"] is False  # asked again


def test_the_status_and_countdown_are_never_kept(client, db_with_sample_week, monkeypatch):
    """Only what the database said is kept. Booking opening at 5:00 pm shows at once,
    and the countdown is counted from this moment, so it never sticks at 1 second."""
    monkeypatch.setattr(config, "pickup_days_kept_seconds", 1.0)
    monkeypatch.setattr(pickup_days_route, "_seconds", lambda: 100.0)
    make_pickup_day(db_with_sample_week, date(2026, 11, 9))
    stop_the_clock_at(at(date(2026, 11, 8), time(16, 59, 59)))
    before = pickup_days(client)[0]
    stop_the_clock_at(at(date(2026, 11, 8), time(17, 0)))
    after = pickup_days(client)[0]

    assert (before["booking_status"], before["seconds_until_booking_opens"]) == ("not_open_yet", 1)
    assert (after["booking_status"], after["seconds_until_booking_opens"]) == ("open", 0)


def test_a_new_day_after_midnight_is_read_again(client, db_with_sample_week, monkeypatch):
    """Kept for one Newfoundland date only: at midnight yesterday's day goes at once."""
    monkeypatch.setattr(config, "pickup_days_kept_seconds", 1.0)
    monkeypatch.setattr(pickup_days_route, "_seconds", lambda: 100.0)
    make_pickup_day(db_with_sample_week, date(2026, 11, 9))
    stop_the_clock_at(at(date(2026, 11, 9), time(23, 59, 59)))
    assert len(pickup_days(client)) == 1
    stop_the_clock_at(at(date(2026, 11, 10), time(0, 0)))
    assert pickup_days(client) == []


def test_the_weekly_hours_for_the_footer(client, db_with_sample_week):
    """Anyone can read them, in words, from the settings (15 Nov)."""
    answer = client.get("/api/pickup-hours")

    assert answer.status_code == 200
    assert answer.json() == [
        {"weekday": 1, "day": "Monday", "starts": "3:30 p.m.", "ends": "5:30 p.m."},
        {"weekday": 4, "day": "Thursday", "starts": "3:30 p.m.", "ends": "5:30 p.m."},
    ]
