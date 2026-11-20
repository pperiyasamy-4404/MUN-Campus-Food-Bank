import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import BACKEND_DIR, config
from app.deps import get_db, get_link2feed_allows
from app.link2feed import PretendLink2Feed, get_link2feed
from app.mail import PretendMailer, get_mailer
from app.main import app
from app.models import PickupHours
from app.routes import pickup_days as pickup_days_route
from app.services import locks, photos
from tests.helpers import TEST_PICKUP_HOURS, add, make_settings

# Every row lock in every test is checked against the one order (review M1,
# app/services/locks.py): a lock out of order fails the test it happens in.
locks.check_order = True


@pytest.fixture(scope="session")
def alembic_config():
    """Alembic, pointed at the test database instead of the working one."""
    alembic_config = AlembicConfig(BACKEND_DIR / "alembic.ini")
    alembic_config.set_main_option("sqlalchemy.url", config.test_database_url)
    return alembic_config


@pytest.fixture(scope="session")
def engine(alembic_config):
    """The test database, emptied and rebuilt from the migrations once per test run."""
    if config.test_database_url == config.database_url:
        pytest.exit("TEST_DATABASE_URL must point to a different database than DATABASE_URL")
    engine = create_engine(config.test_database_url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(alembic_config, "head")
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def nothing_kept_from_before(monkeypatch):
    """Every test starts with nothing kept in memory. The database is emptied between
    tests, so item numbers and photo versions come round again (review H1). And the
    pickup times are read every time (review H6): tests change a slot, then ask again
    in the same second. The tests of keeping them turn it back on."""
    photos.memory.forget_all()
    pickup_days_route.forget_kept()
    monkeypatch.setattr(config, "pickup_days_kept_seconds", 0)


@pytest.fixture(autouse=True)
def link2feed():
    """A pretend Link2Feed of the test's own, in memory, with nobody signed up yet.

    And every student counts as checked with Link2Feed, with no visits anywhere
    (the MCP check, L10): holding a time in a test about something else needn't
    type an MCP first. tests/test_link2feed_check.py takes that away, to test the
    check itself.
    """
    pretend = PretendLink2Feed()
    app.dependency_overrides[get_link2feed] = lambda: pretend
    app.dependency_overrides[get_link2feed_allows] = lambda: None
    yield pretend
    app.dependency_overrides.pop(get_link2feed, None)
    app.dependency_overrides.pop(get_link2feed_allows, None)


@pytest.fixture(autouse=True)
def mailer():
    """A pretend email service of the test's own, in memory: nothing is sent or written."""
    pretend = PretendMailer()
    app.dependency_overrides[get_mailer] = lambda: pretend
    yield pretend
    app.dependency_overrides.pop(get_mailer, None)


SITE_URL = "https://foodbank.example.ca"


@pytest.fixture(autouse=True)
def site_url(monkeypatch):
    """The website's address in password emails, as on the live server. The tests talk to
    "testserver", not this computer, so the default (localhost) would be refused there
    (routes/login.py check_site_url). test_password_links.py tests that refusal."""
    monkeypatch.setattr(config, "site_url", SITE_URL)
    return SITE_URL


@pytest.fixture
def db(engine):
    """A database session for one test. Everything it changes is undone afterwards."""
    with engine.connect() as connection:
        outer = connection.begin()
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        # A test plays several people in this one transaction (Ana books, then Ben),
        # which the real app never does, so the lock order isn't checked here. It is
        # in every request (client, below) and in the race tests' own sessions.
        session.info["check_locks"] = False
        yield session
        session.close()
        outer.rollback()


@pytest.fixture
def db_with_settings(db):
    """The sample settings, like 7 days for a setup code and 5 tries per 15 minutes."""
    make_settings(db)
    return db


@pytest.fixture
def db_with_sample_week(db):
    """The tests' own settings, with pickups on Monday and Thursday, 3:30 to 5:30 pm (TEST_PICKUP_HOURS)."""
    make_settings(db)
    for weekday, starts_at, ends_at in TEST_PICKUP_HOURS:
        add(db, PickupHours(weekday=weekday, starts_at=starts_at, ends_at=ends_at))
    return db


@pytest.fixture
def client(db):
    """Asks the server questions, the way the browser does.

    The server uses this test's database session, so it sees the rows the test
    made, and they are undone afterwards like any other test change.

    It pretends to use https, because login cookies are Secure: sent over https only.
    Like a browser, it keeps the cookies it is given and sends them back.
    """
    def one_request():
        # Each request is one transaction in the real app: the lock order is checked
        # inside it, from a clean start (review M1).
        locks.forget(db)
        db.info["check_locks"] = True
        try:
            yield db
        finally:
            db.info["check_locks"] = False
            locks.forget(db)

    app.dependency_overrides[get_db] = one_request
    yield TestClient(app, base_url="https://testserver")
    app.dependency_overrides.clear()
