"""The MCP check with Link2Feed before a student chooses a time (rules L10, L11, L2).

The other tests count every student as checked already (conftest.py). These take
that away and go through the check itself, against a pretend Link2Feed.
"""

from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.deps import get_link2feed_allows
from app.link2feed import CAMPUS_FOOD_BANK
from app.main import app
from app.models import Slot, Student
from app.security.keyed_hash import id_hash
from app.security.link2feed_pass import PASS_COOKIE, TYPE_IT_AGAIN, TYPE_YOUR_MCP
from app.services.link2feed_check import NO_MATCH
from app.services.pickup_days import make_pickup_day
from tests.helpers import ID_NUMBER, MONDAY, OTHER_ID_NUMBER, add, log_in, make_staff, stop_the_clock_at
from tests.test_privacy import every_log_line, every_row_as_text  # noqa: F401 (a fixture)

OPEN = datetime(2026, 11, 8, 21, 0, tzinfo=UTC)  # Sunday 5:30 pm in St. John's
MCP = "100200300400"
OTHER_MCP = "500600700800"


@pytest.fixture
def setup(client, db_with_sample_week, link2feed):
    """Monday's pickup day, a student with a real ID number logged in, and the real MCP check."""
    db = db_with_sample_week
    app.dependency_overrides.pop(get_link2feed_allows)
    stop_the_clock_at(OPEN)
    day = make_pickup_day(db, MONDAY)
    student = add(db, Student(id_hash=id_hash(ID_NUMBER), created_by_staff_id=make_staff(db).id))
    log_in(client, db, student, OPEN)
    link2feed.add_person(MCP, ID_NUMBER, "student@example.com")
    return {"slot": db.scalars(select(Slot).where(Slot.pickup_day_id == day.id).order_by(Slot.starts_at)).first(), "student": student}


def check(client, mcp: str = MCP):
    return client.post("/api/link2feed-check", json={"mcp": mcp})


def hold(client, setup):
    return client.post("/api/holds", json={"slot_id": setup["slot"].id})


def test_checked_then_a_time_can_be_held(client, setup):
    checked = check(client)

    assert checked.status_code == 200
    assert checked.json() == {"checked_until": "2026-11-08T23:00:00Z", "next_pickup_allowed_on": None}
    assert hold(client, setup).status_code == 201


def test_no_time_without_the_check(client, setup):
    response = hold(client, setup)

    assert response.status_code == 428
    assert response.json() == {"detail": TYPE_YOUR_MCP}


def test_the_booking_page_knows_until_when(client, setup):
    assert client.get("/api/my-booking").json()["link2feed_checked_until"] is None

    check(client)

    assert client.get("/api/my-booking").json()["link2feed_checked_until"] == "2026-11-08T23:00:00Z"


def test_spaces_in_the_mcp_are_fine(client, setup):
    assert check(client, "1002 0030 0400").status_code == 200


def test_an_mcp_must_be_12_digits(client, setup):
    response = check(client, "1002003004")

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Enter the 12-digit number from your MCP card."


def test_someone_elses_mcp_says_the_same_as_nobodys(client, setup, link2feed):
    """So nobody can type a roommate's MCP to find out whether they use a food bank (L10)."""
    link2feed.add_person(OTHER_MCP, OTHER_ID_NUMBER, "roommate@example.com")

    someone_elses = check(client, OTHER_MCP)
    nobodys = check(client, "999999999999")

    assert someone_elses.status_code == nobodys.status_code == 400
    assert someone_elses.json() == nobodys.json() == {"detail": NO_MATCH}
    assert hold(client, setup).status_code == 428


def test_a_record_without_a_mun_number_never_matches(client, setup, link2feed):
    """They come to the counter, and a volunteer adds it in Link2Feed (L9)."""
    link2feed.add_person(OTHER_MCP, None, "student@example.com")

    assert check(client, OTHER_MCP).json() == {"detail": NO_MATCH}


def test_a_mun_number_with_spaces_on_the_record_matches(client, setup, link2feed):
    link2feed.add_person(OTHER_MCP, "2023 98765", "student@example.com")

    assert check(client, OTHER_MCP).status_code == 200


def test_five_wrong_tries_then_a_wait(client, setup):
    for _ in range(5):
        assert check(client, "999999999999").status_code == 400

    response = check(client)  # even the right one

    assert response.status_code == 429
    assert response.json() == {"detail": "Too many attempts. Please try again in 15 minutes."}
    assert response.headers["Retry-After"] == "900"


def test_the_right_mcp_clears_earlier_slips(client, setup):
    for _ in range(2):
        for _ in range(4):
            check(client, "999999999999")
        assert check(client).status_code == 200


def test_a_visit_at_another_food_bank_counts(client, setup, link2feed):
    """Picked up downtown on 5 November: with a 30-day gap, booking from the first pickup day after 5 December (L11)."""
    link2feed.add_person(OTHER_MCP, OTHER_ID_NUMBER, "x@example.com")
    priya = link2feed.find_by_mcp(MCP).client_id
    link2feed.save_visit(priya, date(2026, 11, 5))

    checked = check(client)
    response = hold(client, setup)

    assert checked.json()["next_pickup_allowed_on"] == "2026-12-07"  # Saturday 5th: Monday 7th is the first pickup day
    assert client.get("/api/my-booking").json()["next_pickup_allowed_on"] == "2026-12-07"
    assert response.status_code == 400
    assert response.json() == {"detail": "You can book your next pickup from Monday, December 7."}


def test_an_old_visit_doesnt_stop_them(client, setup, link2feed):
    link2feed.save_visit(link2feed.find_by_mcp(MCP).client_id, date(2026, 10, 1))

    check(client)

    assert hold(client, setup).status_code == 201


def test_the_check_lasts_2_hours(client, setup):
    check(client)
    stop_the_clock_at(OPEN + timedelta(hours=2))

    response = hold(client, setup)

    assert response.status_code == 428
    assert response.json() == {"detail": TYPE_IT_AGAIN}
    assert client.get("/api/my-booking").json()["link2feed_checked_until"] is None


def test_a_changed_pass_doesnt_work(client, setup, link2feed):
    """Taking the date out of the pass breaks its signature, so a visit elsewhere can't be dodged."""
    link2feed.save_visit(link2feed.find_by_mcp(MCP).client_id, date(2026, 11, 5))
    check(client)
    student_id, good_until, allowed_on, signature = client.cookies[PASS_COOKIE].split(".")
    assert allowed_on == "2026-12-05"
    client.cookies.delete(PASS_COOKIE)
    client.cookies.set(PASS_COOKIE, f"{student_id}.{good_until}..{signature}")

    response = hold(client, setup)

    assert response.status_code == 428
    assert response.json() == {"detail": TYPE_YOUR_MCP}


def test_another_students_pass_doesnt_work(client, db_with_sample_week, setup, link2feed):
    """Two students on one shared computer: the pass is only good for the one who was checked."""
    check(client)
    other = add(db_with_sample_week, Student(id_hash=id_hash(OTHER_ID_NUMBER), created_by_staff_id=make_staff(db_with_sample_week).id))
    log_in(client, db_with_sample_week, other, OPEN)

    assert hold(client, setup).status_code == 428


def test_logging_out_ends_the_check(client, setup):
    check(client)

    response = client.post("/api/logout")

    assert f'{PASS_COOKIE}=""' in response.headers["set-cookie"]


def test_the_mcp_is_never_kept_anywhere(every_log_line, client, db_with_sample_week, setup, link2feed):  # noqa: F811
    """Not in an answer, a cookie, a log line or any row of the database (L2). Nor the
    email or the Link2Feed number that Link2Feed answered with."""
    link2feed.save_visit(link2feed.find_by_mcp(MCP).client_id, date(2026, 11, 5))
    answers = [check(client, "999999999999"), check(client), hold(client, setup), client.get("/api/my-booking")]

    texts = (
        [response.text for response in answers]
        + [str(response.headers) for response in answers]
        + [record.getMessage() for record in every_log_line.records]
        + every_row_as_text(db_with_sample_week)
    )
    for secret in [MCP, "999999999999", "student@example.com", "L2F-10001", CAMPUS_FOOD_BANK]:
        assert not any(secret in text for text in texts), f"{secret} was kept"
    # The logs really did include the SQL, or the search above would prove little.
    assert any("INSERT INTO login_failures" in text for text in texts)
