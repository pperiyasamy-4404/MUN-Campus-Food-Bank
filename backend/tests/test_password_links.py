"""A first or forgotten password, by email (rules L7, L8, L2).

The student types their MUN number and MCP. If Link2Feed matches them, a one-time
link goes to the email on their Link2Feed record. Since 19 Nov evening the page says
what happened: sent, no match, or no email on the record.
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import config
from app.main import app
from app.models import AuditLog, Student
from app.security.keyed_hash import id_hash
from app.services.password_links import LINK_GONE, NO_EMAIL, NO_MATCH, SENT, SENT_ALREADY
from tests.helpers import ID_NUMBER, OTHER_ID_NUMBER, PASSWORD, add, make_staff, mcp_of, sign_up, stop_the_clock_at
from tests.test_privacy import every_log_line, every_row_as_text  # noqa: F401 (a fixture)

NOW = datetime(2026, 11, 8, 21, 0, tzinfo=UTC)
EMAIL = f"student{ID_NUMBER[-3:]}@example.com"


@pytest.fixture
def setup(client, db_with_settings, link2feed):
    """The test student signed up in Link2Feed at the counter, and nothing in our system yet."""
    stop_the_clock_at(NOW)
    sign_up(link2feed, ID_NUMBER)
    sign_up(link2feed, OTHER_ID_NUMBER)
    return db_with_settings


def ask(client, id_number=ID_NUMBER, mcp=None):
    return client.post("/api/password-link", json={"id_number": id_number, "mcp": mcp or mcp_of(id_number)})


def secret_in(email) -> str:
    """The secret at the end of the link in the email, after the #."""
    link = next(line for line in email.body.splitlines() if "/set-password#" in line)
    return link.split("#", 1)[1]


def choose(client, secret, password=PASSWORD):
    return client.post("/api/set-password", json={"link": secret, "new_password": password})


def test_a_link_goes_to_the_email_on_their_link2feed_record(client, setup, mailer, site_url):
    response = ask(client)

    assert (response.status_code, response.json()) == (200, {"message": SENT})
    [email] = mailer.inbox()
    assert email.to == EMAIL
    assert email.subject == "Set your Campus Food Bank password"
    assert f"{site_url}/set-password#" in email.body


def test_the_link_sets_a_password_and_logs_them_in(client, setup, mailer):
    ask(client)

    response = choose(client, secret_in(mailer.inbox()[0]))

    assert response.status_code == 200
    assert response.json() == {"kind": "student", "password_reset_at": None}
    assert client.get("/api/me").json()["kind"] == "student"
    client.post("/api/logout")
    logged_in = client.post("/api/student/login", json={"id_number": ID_NUMBER, "password": PASSWORD})
    assert logged_in.status_code == 200


def test_their_account_is_made_by_themselves(client, setup):
    """No setup code at the counter: the first link makes it, with no volunteer named (L7)."""
    assert setup.scalar(select(Student).where(Student.id_hash == id_hash(ID_NUMBER))) is None

    ask(client)

    student = setup.scalar(select(Student).where(Student.id_hash == id_hash(ID_NUMBER)))
    assert student.created_by_staff_id is None
    assert student.password_hash is None  # until they tap the link
    actions = setup.scalars(select(AuditLog.action).where(AuditLog.student_id == student.id).order_by(AuditLog.id)).all()
    assert actions == ["created_student", "emailed_password_link"]


def test_the_link_works_once(client, setup, mailer):
    ask(client)
    secret = secret_in(mailer.inbox()[0])
    choose(client, secret)

    again = choose(client, secret, "another long password")

    assert (again.status_code, again.json()) == (410, {"detail": LINK_GONE})


def test_the_link_lasts_an_hour(client, setup, mailer):
    ask(client)
    stop_the_clock_at(NOW + timedelta(hours=1))

    response = choose(client, secret_in(mailer.inbox()[0]))

    assert (response.status_code, response.json()) == (410, {"detail": LINK_GONE})


def test_a_new_password_needs_8_characters(client, setup, mailer):
    ask(client)

    response = choose(client, secret_in(mailer.inbox()[0]), "short")

    assert response.json()["detail"][0]["msg"] == "Choose a password of at least 8 characters."


def test_a_made_up_link_does_nothing(client, setup):
    assert choose(client, "not-a-real-link").status_code == 410
    assert choose(client, "x" * 500).status_code == 410


def test_each_answer_says_what_happened(client, setup, link2feed, mailer):
    """19 Nov evening (Prakash, changing L8): someone else's MCP and an MCP nobody has say
    the numbers don't match, a record with no email says so, and only the right numbers
    send an email."""
    link2feed.add_person("777777777777", "202377777", None)

    someone_elses = ask(client, ID_NUMBER, mcp=mcp_of(OTHER_ID_NUMBER))
    nobodys = ask(client, ID_NUMBER, mcp="999999999999")
    no_email = ask(client, "202377777", mcp="777777777777")
    right = ask(client)

    assert (someone_elses.status_code, someone_elses.json()) == (400, {"detail": NO_MATCH})
    assert (nobodys.status_code, nobodys.json()) == (400, {"detail": NO_MATCH})
    assert (no_email.status_code, no_email.json()) == (400, {"detail": NO_EMAIL})
    assert (right.status_code, right.json()) == (200, {"message": SENT})
    assert [email.to for email in mailer.inbox()] == [EMAIL]


def test_one_email_every_2_minutes(client, setup, mailer):
    """So nobody can fill someone's inbox. A new link replaces the one before."""
    ask(client)
    again = ask(client)
    assert again.json() == {"message": SENT_ALREADY}
    assert len(mailer.inbox()) == 1
    first = secret_in(mailer.inbox()[0])

    stop_the_clock_at(NOW + timedelta(minutes=2, seconds=1))
    ask(client)

    assert len(mailer.inbox()) == 2
    assert choose(client, first).status_code == 410
    assert choose(client, secret_in(mailer.inbox()[0])).status_code == 200


def test_five_wrong_tries_then_a_wait(client, setup, mailer):
    for _ in range(5):
        ask(client, mcp="999999999999")

    response = ask(client)  # even the right one

    assert response.status_code == 429
    assert mailer.inbox() == []


def test_wrong_tries_here_dont_slow_down_logging_in(client, setup, db_with_settings, mailer):
    """Counted on their own: someone trying numbers here can't keep the student out of their account."""
    ask(client)
    choose(client, secret_in(mailer.inbox()[0]))
    for _ in range(6):
        ask(client, mcp="999999999999")

    response = client.post("/api/student/login", json={"id_number": ID_NUMBER, "password": PASSWORD})

    assert response.status_code == 200


def test_a_forgotten_password(client, setup, mailer):
    """The same link, for an account with a password: a reset, and every old login ends."""
    ask(client)
    choose(client, secret_in(mailer.inbox()[0]))
    stop_the_clock_at(NOW + timedelta(minutes=5))
    old_phone = dict(client.cookies)

    ask(client)
    response = choose(client, secret_in(mailer.inbox()[0]), "a brand new long password")

    assert response.json()["password_reset_at"] is not None
    client.cookies.clear()
    client.cookies.update(old_phone)
    assert client.get("/api/me").json() is None


def test_a_student_made_at_the_counter_gets_a_link_too(client, setup, mailer):
    """Served as a walk-in before, so their account exists: the link sets its first password."""
    add(setup, Student(id_hash=id_hash(OTHER_ID_NUMBER), created_by_staff_id=make_staff(setup).id))

    ask(client, OTHER_ID_NUMBER)
    response = choose(client, secret_in(mailer.inbox()[0]))

    assert response.json() == {"kind": "student", "password_reset_at": None}


def test_the_link_points_at_our_own_website(client, setup, mailer, site_url):
    """Never at the address the request claims to be for (password-reset poisoning)."""
    client.post(
        "/api/password-link", json={"id_number": ID_NUMBER, "mcp": mcp_of(ID_NUMBER)}, headers={"Host": "evil.example"}
    )

    [email] = mailer.inbox()
    assert "evil.example" not in email.body
    assert f"{site_url}/set-password#" in email.body


def test_no_email_while_site_url_still_says_this_computer(client, setup, mailer, monkeypatch):
    """SITE_URL forgotten on the live server: every link would point at the student's own
    phone. Refused before anything is counted or saved, and errors.log says what to fix (20 Nov)."""
    monkeypatch.setattr(config, "site_url", "http://localhost:5173")
    browser = TestClient(app, base_url="https://foodbank.example.ca", raise_server_exceptions=False)

    response = browser.post("/api/password-link", json={"id_number": ID_NUMBER, "mcp": mcp_of(ID_NUMBER)})

    assert response.status_code == 500
    assert mailer.inbox() == []
    assert setup.scalar(select(Student)) is None
    assert setup.scalar(select(AuditLog)) is None


def test_localhost_is_fine_on_this_computer(client, setup, mailer, monkeypatch):
    """On our laptop (and in the demo) the website really is on this computer."""
    monkeypatch.setattr(config, "site_url", "http://localhost:5173")
    laptop = TestClient(app, base_url="https://localhost")

    assert laptop.post("/api/password-link", json={"id_number": ID_NUMBER, "mcp": mcp_of(ID_NUMBER)}).status_code == 200
    [email] = mailer.inbox()
    assert "http://localhost:5173/set-password#" in email.body


def test_nothing_from_link2feed_is_kept(every_log_line, client, setup, mailer):  # noqa: F811
    """The MCP and the email address: not in an answer, a log line or a row (L2). The
    link's secret isn't in the database either, only its keyed hash."""
    answers = [ask(client, mcp="999999999999"), ask(client)]
    secret = secret_in(mailer.inbox()[0])
    answers.append(choose(client, secret))

    texts = (
        [response.text for response in answers]
        + [str(response.headers) for response in answers]
        + [record.getMessage() for record in every_log_line.records]
        + every_row_as_text(setup)
    )
    for kept in [mcp_of(ID_NUMBER), "999999999999", EMAIL, secret, ID_NUMBER]:
        assert not any(kept in text for text in texts), f"{kept} was kept"
    assert any("INSERT INTO setup_codes" in text for text in texts)


def test_the_pretend_inbox_shows_what_was_sent(client, setup):
    ask(client)

    [email] = client.get("/api/pretend-inbox").json()

    assert email["to"] == EMAIL
    assert email["sent_at"] == "2026-11-08T17:30:00-03:30"
