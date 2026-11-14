"""The small things a live server needs (13 Nov): safety headers, the API docs page
off unless turned on, and server errors written to a log without any ID number."""

import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.config import config
from app.main import app
from tests.helpers import ID_NUMBER, PASSWORD


@pytest.fixture
def a_route_that_breaks():
    """An address that fails like a bug would, added for one test and then taken away."""

    async def breaks(request_body: dict) -> dict:
        raise RuntimeError("a bug in our code")

    app.add_api_route("/api/test-only/breaks", breaks, methods=["POST"])
    yield "/api/test-only/breaks"
    app.router.routes = [route for route in app.router.routes if getattr(route, "path", "") != "/api/test-only/breaks"]


def test_every_answer_has_the_safety_headers(client):
    headers = client.get("/api/pickup-days").headers

    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Referrer-Policy"] == "same-origin"
    assert "frame-ancestors 'none'" in headers["Content-Security-Policy"]
    assert "script-src 'self'" in headers["Content-Security-Policy"]
    assert headers["Permissions-Policy"].startswith("camera=()")
    # Over https (the tests pretend to be), browsers are told to keep using https.
    assert headers["Strict-Transport-Security"] == "max-age=31536000"


def test_an_error_answer_has_them_too(client):
    # A refusal from the rules, not a server error: the same headers.
    answer = client.get("/api/my-booking")

    assert answer.status_code == 401
    assert answer.headers["X-Frame-Options"] == "DENY"


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_the_api_docs_are_off_unless_turned_on(client, monkeypatch, path):
    monkeypatch.setattr(config, "api_docs", False)
    assert client.get(path).status_code == 404

    monkeypatch.setattr(config, "api_docs", True)
    assert client.get(path).status_code == 200


def test_a_server_error_says_so_in_words_and_is_logged_without_the_body(db, caplog, a_route_that_breaks):
    caplog.set_level(logging.ERROR, logger="app.errors")
    # raise_server_exceptions=False: answer the way the real server would, instead of
    # passing the error on to the test.
    browser = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)

    answer = browser.post(a_route_that_breaks, json={"id_number": ID_NUMBER, "password": PASSWORD})

    assert answer.status_code == 500
    assert answer.json() == {"detail": "Something went wrong on our side. Please try again in a minute."}
    assert "RuntimeError: a bug in our code" not in answer.text
    [line] = [record for record in caplog.records if record.name == "app.errors"]
    assert line.getMessage().splitlines()[0] == f"POST {a_route_that_breaks} failed"
    assert "RuntimeError: a bug in our code" in caplog.text  # the traceback, for whoever fixes it
    # P10: nothing that was sent ends up in the log or the answer.
    assert ID_NUMBER not in caplog.text and ID_NUMBER not in answer.text
    assert PASSWORD not in caplog.text


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "cross-site"},
        # Another page on the same main domain, like a different something.mun.ca: SameSite lets the cookie through.
        {"Sec-Fetch-Site": "same-site"},
        {"Origin": "https://evil.example"},
        {"Origin": "https://other.testserver"},
    ],
)
def test_a_change_sent_from_another_website_is_refused(client, headers):
    """X1 (review, 14 Nov): SameSite=Strict lets sibling subdomains through, and some
    buttons send no body at all (cancel, switch off, log out). The browser says where
    a request came from, and the server refuses anything not from this site."""
    answer = client.post("/api/logout", headers=headers)

    assert answer.status_code == 403
    assert answer.json() == {"detail": "This came from another website, so it was refused."}


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "same-origin"},
        {"Origin": "https://testserver"},
        # Not a browser (the load test, a script on the server): no header, nothing to check.
        {},
    ],
)
def test_a_change_from_this_site_goes_through(client, headers):
    assert client.post("/api/logout", headers=headers).status_code == 204


def test_reading_from_another_website_is_not_refused(client):
    """Only changes are checked. A link from elsewhere to the home page must still work."""
    assert client.get("/api/pickup-days", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200


def test_the_secret_key_must_be_long_enough():
    """X5a (14 Nov): a short key like "test" would make every ID hash easy to work back."""
    from pydantic import ValidationError

    from app.config import Config

    fine = {"database_url": "postgresql://x", "test_database_url": "postgresql://y", "_env_file": None}
    with pytest.raises(ValidationError, match="SECRET_KEY must be at least 32 characters"):
        Config(secret_key="test", **fine)
    assert len(Config(secret_key="k" * 32, **fine).secret_key.get_secret_value()) == 32


def test_a_server_error_has_the_safety_headers_too(db, a_route_that_breaks):
    """21.1 (14 Nov): the 500 answer is made outside the middleware, so it used to have none."""
    browser = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)

    answer = browser.post(a_route_that_breaks, json={})

    assert answer.status_code == 500
    assert answer.headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in answer.headers["Content-Security-Policy"]
    assert answer.headers["Cache-Control"] == "no-store"
    assert answer.headers["Strict-Transport-Security"] == "max-age=31536000"


SOMEONES_HASH = "3f9a" * 16


@pytest.fixture
def a_route_the_database_refuses():
    """Fails the way a duplicate account does: the database's own DETAIL line names the value."""

    async def refused(request_body: dict) -> dict:
        orig = Exception(
            'duplicate key value violates unique constraint "uq_students_id_hash"\n'
            f"DETAIL:  Key (id_hash)=({SOMEONES_HASH}) already exists."
        )
        raise IntegrityError("INSERT INTO students (id_hash) VALUES (%(id_hash)s)", None, orig) from orig

    app.add_api_route("/api/test-only/refused", refused, methods=["POST"])
    yield "/api/test-only/refused"
    app.router.routes = [route for route in app.router.routes if getattr(route, "path", "") != "/api/test-only/refused"]


def test_a_database_error_is_logged_without_its_detail_lines(db, caplog, a_route_the_database_refuses):
    """X2 (14 Nov): "Key (id_hash)=(...) already exists" would put a student's ID hash in errors.log."""
    caplog.set_level(logging.ERROR, logger="app.errors")
    browser = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)

    answer = browser.post(a_route_the_database_refuses, json={})

    assert answer.status_code == 500
    assert SOMEONES_HASH not in caplog.text
    assert 'unique constraint "uq_students_id_hash"' in caplog.text  # what went wrong, for whoever fixes it
    assert "in refused" in caplog.text  # and where: the stack, without the values


def test_the_error_log_never_drops_a_line_when_it_cant_start_a_new_file(tmp_path, monkeypatch):
    # Windows: another server process has the file open, so it can't be renamed.
    from app.main import ErrorLogFile

    log_file = tmp_path / "errors.log"
    handler = ErrorLogFile(log_file, maxBytes=100, backupCount=5, encoding="utf-8")

    def in_use(source, dest):
        raise PermissionError("The process cannot access the file because it is being used by another process")

    monkeypatch.setattr(handler, "rotate", in_use)
    logger = logging.getLogger("test.error_log")
    logger.addHandler(handler)
    logger.propagate = False
    try:
        for n in range(5):
            logger.error("POST /api/bookings failed, number %d, padded to pass 100 bytes quickly" + "." * 40, n)
    finally:
        logger.removeHandler(handler)
        handler.close()

    lines = log_file.read_text(encoding="utf-8").splitlines()
    assert [line.split("number ")[1][0] for line in lines] == ["0", "1", "2", "3", "4"]
