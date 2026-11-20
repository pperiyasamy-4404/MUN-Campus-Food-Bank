"""The account rules, checked straight from app/services/accounts.py, with no web addresses.

Staff setup codes (R3), passwords (P6, P8), slowing down wrong tries (P9), and
the audit log (R4). The web side is in test_login_api.py.
"""

import threading
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AuditLog, LoginFailure, LoginSession, Settings, SetupCode, Staff
from app.security import passwords, wrong_tries
from app.security.keyed_hash import id_hash, username_hash
from app.security.passwords import password_matches
from app.security.sessions import start_session
from app.security.wrong_tries import device_cookie_for
from app.services import accounts
from app.services.accounts import (
    WRONG_STAFF_PASSWORD,
    WRONG_STUDENT_PASSWORD,
    AccountProblem,
    NameTaken,
    NotFound,
    TooManyTries,
    WrongDetails,
)
from tests.helpers import (
    ID_NUMBER,
    OTHER_ID_NUMBER,
    PASSWORD,
    TEST_SETTINGS,
    coordinator,
    make_staff,
    student_with_password,
    volunteer_with_password,
    wait_until_someone_is_waiting_for_a_lock,
)

NOW = datetime(2026, 11, 8, 21, 0, tzinfo=UTC)
WRONG = "not my password at all"


def log_actions(db) -> list[tuple[str, int | None, int | None, int | None]]:
    """The audit log, as (action, by, student, staff it was done to)."""
    rows = db.execute(
        select(AuditLog.action, AuditLog.staff_id, AuditLog.student_id, AuditLog.affected_staff_id).order_by(AuditLog.id)
    )
    return [tuple(row) for row in rows]


# ---------- logging in (P6, P9) ----------


@pytest.mark.parametrize(
    "case",
    ["no account", "no password chosen yet", "wrong password"],
)
def test_every_wrong_login_gets_the_same_words(db_with_settings, case):
    """So the answer never tells anyone whether a number has an account (P9)."""
    db = db_with_settings
    if case == "no password chosen yet":
        accounts.find_or_make_student(db, id_hash(ID_NUMBER), make_staff(db), NOW)
    if case == "wrong password":
        student_with_password(db, NOW)
    password = PASSWORD if case != "wrong password" else WRONG

    with pytest.raises(WrongDetails) as refusal:
        accounts.log_in_student(db, ID_NUMBER, password, None, NOW)

    assert refusal.value.message == WRONG_STUDENT_PASSWORD
    assert refusal.value.status_code == 401


def try_wrong_passwords(db, times: int, id_number: str = ID_NUMBER, now: datetime = NOW, device: str | None = None):
    for _ in range(times):
        with pytest.raises(WrongDetails):
            accounts.log_in_student(db, id_number, WRONG, device, now)


def test_after_5_wrong_tries_even_the_right_password_has_to_wait(db_with_settings):
    """P9: the password isn't even checked, so guessing gets no faster."""
    db = db_with_settings
    student_with_password(db, NOW)
    try_wrong_passwords(db, 5)

    with pytest.raises(TooManyTries) as refusal:
        accounts.log_in_student(db, ID_NUMBER, PASSWORD, None, NOW + timedelta(minutes=1))

    assert refusal.value.status_code == 429
    assert refusal.value.retry_after_seconds == 14 * 60
    assert refusal.value.message == "Too many attempts. Please try again in 14 minutes."
    # Waiting doesn't add more wrong tries.
    assert len(db.scalars(select(LoginFailure)).all()) == 5


def test_a_try_is_allowed_again_15_minutes_after_the_oldest_one(db_with_settings):
    """Slowed down, never locked: nobody has to unlock the account."""
    db = db_with_settings
    student_with_password(db, NOW)
    try_wrong_passwords(db, 5)

    with pytest.raises(TooManyTries):
        accounts.log_in_student(db, ID_NUMBER, PASSWORD, None, NOW + timedelta(minutes=15, seconds=-1))
    accounts.log_in_student(db, ID_NUMBER, PASSWORD, None, NOW + timedelta(minutes=15))


def test_logging_in_forgets_the_earlier_slips(db_with_settings):
    db = db_with_settings
    student_with_password(db, NOW)
    try_wrong_passwords(db, 4)

    accounts.log_in_student(db, ID_NUMBER, PASSWORD, None, NOW)

    try_wrong_passwords(db, 4)  # 4 more slips, and still not made to wait
    accounts.log_in_student(db, ID_NUMBER, PASSWORD, None, NOW)


def test_numbers_with_no_account_are_slowed_down_too(db_with_settings):
    """Otherwise someone could tell which numbers have accounts from which ones say "wait"."""
    db = db_with_settings
    try_wrong_passwords(db, 5)

    with pytest.raises(TooManyTries):
        accounts.log_in_student(db, ID_NUMBER, WRONG, None, NOW)


def test_one_numbers_wrong_tries_do_not_slow_down_another(db_with_settings):
    db = db_with_settings
    student_with_password(db, NOW)
    try_wrong_passwords(db, 5, id_number=OTHER_ID_NUMBER)

    accounts.log_in_student(db, ID_NUMBER, PASSWORD, None, NOW)


def test_someone_elses_wrong_tries_do_not_slow_down_the_students_own_phone(db_with_settings):
    """The trusted-device cookie: the student's phone has logged in before, so its
    tries are counted on their own. A stranger who knows the number can't keep
    the student waiting on booking night."""
    db = db_with_settings
    student_with_password(db, NOW)
    phone = device_cookie_for(id_hash(ID_NUMBER))
    try_wrong_passwords(db, 5)  # the stranger, with no device cookie

    accounts.log_in_student(db, ID_NUMBER, PASSWORD, phone, NOW)


CAMPUS_IP = "203.0.113.7"


def test_many_numbers_guessed_from_one_computer_are_slowed_down(db_with_settings, monkeypatch):
    """X3a (review, 14 Nov): one common password tried on many ID numbers. Each number
    gets one wrong try, so the per-number limit never slows it. A second limit
    counts wrong tries from the same computer (its IP address)."""
    monkeypatch.setattr(wrong_tries, "IP_TRIES", 3)
    db = db_with_settings
    for n in range(3):
        with pytest.raises(WrongDetails):
            accounts.log_in_student(db, f"99900000{n}", WRONG, None, NOW, client_ip=CAMPUS_IP)

    with pytest.raises(TooManyTries):
        accounts.log_in_student(db, "999000009", WRONG, None, NOW, client_ip=CAMPUS_IP)
    # Another computer isn't slowed down,
    with pytest.raises(WrongDetails):
        accounts.log_in_student(db, "999000009", WRONG, None, NOW, client_ip="198.51.100.2")
    # and the IP address is only saved as a keyed hash, like the numbers.
    assert all(CAMPUS_IP not in row.who_hash for row in db.scalars(select(LoginFailure)))


def test_a_phone_that_logged_in_before_skips_the_computers_limit(db_with_settings, monkeypatch):
    """At 5 pm hundreds of students on campus Wi-Fi can share one IP address. A few
    typos must never stop the phones that have logged in before."""
    monkeypatch.setattr(wrong_tries, "IP_TRIES", 3)
    db = db_with_settings
    student_with_password(db, NOW)
    for n in range(3):
        with pytest.raises(WrongDetails):
            accounts.log_in_student(db, f"99900000{n}", WRONG, None, NOW, client_ip=CAMPUS_IP)
    phone = device_cookie_for(id_hash(ID_NUMBER))

    accounts.log_in_student(db, ID_NUMBER, PASSWORD, phone, NOW, client_ip=CAMPUS_IP)


# A letter like é can arrive as one character (U+00E9) or as e plus an accent (U+0301).
CAFE_ONE_CHARACTER = "café au lait"
CAFE_TWO_CHARACTERS = "café au lait"


def test_an_accented_password_works_however_the_phone_types_it(db_with_settings):
    """X5c (review, 14 Nov): chosen on an iPhone, typed on an Android laptop."""
    db = db_with_settings
    student_with_password(db, NOW, password=CAFE_ONE_CHARACTER)

    accounts.log_in_student(db, ID_NUMBER, CAFE_TWO_CHARACTERS, None, NOW)


def test_a_password_saved_before_14_november_still_works_and_is_saved_again(db_with_settings):
    """Hashes made before passwords were tidied (NFKC) were made from the bytes as typed."""
    db = db_with_settings
    student = student_with_password(db, NOW)
    student.password_hash = passwords._hasher.hash(CAFE_TWO_CHARACTERS)

    accounts.log_in_student(db, ID_NUMBER, CAFE_TWO_CHARACTERS, None, NOW)

    assert passwords._hasher.verify(student.password_hash, CAFE_ONE_CHARACTER)


def test_a_trusted_device_is_still_limited_to_5_tries(db_with_settings):
    db = db_with_settings
    student_with_password(db, NOW)
    phone = device_cookie_for(id_hash(ID_NUMBER))
    try_wrong_passwords(db, 5, device=phone)

    with pytest.raises(TooManyTries):
        accounts.log_in_student(db, ID_NUMBER, PASSWORD, phone, NOW)
    # ...and that doesn't slow down anyone else.
    accounts.log_in_student(db, ID_NUMBER, PASSWORD, None, NOW)


@pytest.mark.parametrize(
    "cookie",
    [
        "made-up-token.made-up-signature",
        "no-dot-at-all",
        # A real cookie, but for a different account.
        device_cookie_for(id_hash(OTHER_ID_NUMBER)),
    ],
)
def test_a_made_up_device_cookie_counts_as_no_cookie(db_with_settings, cookie):
    """Only the server can sign one, so a guesser can't make their own to skip the limit."""
    db = db_with_settings
    student_with_password(db, NOW)
    try_wrong_passwords(db, 5)

    with pytest.raises(TooManyTries):
        accounts.log_in_student(db, ID_NUMBER, PASSWORD, cookie, NOW)


# ---------- staff (R3) ----------


def test_the_coordinator_adds_a_volunteer_who_chooses_their_own_password(db_with_settings):
    db = db_with_settings
    alex = coordinator(db)

    volunteer, issued = accounts.add_volunteer(db, "Sam", alex, NOW)

    assert (volunteer.role, volunteer.created_by_staff_id, volunteer.password_hash) == ("volunteer", alex.id, None)
    assert issued.new_account
    accounts.set_staff_password(db, "Sam", issued.code, PASSWORD, None, NOW)
    assert password_matches(volunteer.password_hash, PASSWORD)
    assert log_actions(db) == [
        ("created_volunteer", alex.id, None, volunteer.id),
        ("issued_setup_code", alex.id, None, volunteer.id),
    ]


def test_capitals_do_not_matter_in_a_username(db_with_settings):
    db = db_with_settings
    sam = volunteer_with_password(db, NOW, "Sam")

    assert accounts.log_in_staff(db, "SAM", PASSWORD, None, NOW) is sam
    with pytest.raises(NameTaken):
        accounts.add_volunteer(db, "sam", coordinator(db), NOW)


def test_a_wrong_staff_password_gets_the_same_words_as_a_wrong_username(db_with_settings):
    db = db_with_settings
    volunteer_with_password(db, NOW, "Sam")

    for username, password in [("Sam", WRONG), ("Nobody", PASSWORD)]:
        with pytest.raises(WrongDetails) as refusal:
            accounts.log_in_staff(db, username, password, None, NOW)
        assert refusal.value.message == WRONG_STAFF_PASSWORD


def test_staff_wrong_tries_are_counted_per_username(db_with_settings):
    db = db_with_settings
    volunteer_with_password(db, NOW, "Sam")
    for _ in range(5):
        with pytest.raises(WrongDetails):
            accounts.log_in_staff(db, "sam", WRONG, None, NOW)

    with pytest.raises(TooManyTries):
        accounts.log_in_staff(db, "Sam", PASSWORD, None, NOW)
    saved = db.scalars(select(LoginFailure.who_hash)).all()
    assert set(saved) == {username_hash("Sam")}


def test_a_staff_password_can_not_be_the_username(db_with_settings):
    db = db_with_settings
    _, issued = accounts.add_volunteer(db, "Samantha", coordinator(db), NOW)

    with pytest.raises(AccountProblem, match="isn't your username"):
        accounts.set_staff_password(db, "Samantha", issued.code, "SAMANTHA", None, NOW)


def test_a_switched_off_volunteer_can_not_log_in_or_use_a_code(db_with_settings):
    """Logged out everywhere at once, but the account is kept for the log (R4)."""
    db = db_with_settings
    alex = coordinator(db)
    sam = volunteer_with_password(db, NOW, "Sam")
    start_session(db, sam, NOW)
    accounts.give_volunteer_setup_code(db, sam, alex, NOW)
    later = NOW + timedelta(hours=1)

    accounts.switch_off_volunteer(db, sam, alex, later)

    assert sam.disabled_at == later
    assert db.scalars(select(LoginSession).where(LoginSession.staff_id == sam.id)).all() == []
    assert db.scalars(select(SetupCode).where(SetupCode.staff_id == sam.id)).all() == []
    with pytest.raises(WrongDetails) as refusal:
        accounts.log_in_staff(db, "Sam", PASSWORD, None, later)
    assert refusal.value.message == WRONG_STAFF_PASSWORD
    with pytest.raises(AccountProblem, match="switched off"):
        accounts.give_volunteer_setup_code(db, sam, alex, later)
    assert db.get(Staff, sam.id) is not None
    assert log_actions(db)[-1] == ("switched_off_volunteer", alex.id, None, sam.id)


def test_switching_off_twice_changes_nothing_more(db_with_settings):
    db = db_with_settings
    alex = coordinator(db)
    sam = volunteer_with_password(db, NOW, "Sam")
    accounts.switch_off_volunteer(db, sam, alex, NOW)

    accounts.switch_off_volunteer(db, sam, alex, NOW + timedelta(days=1))

    assert sam.disabled_at == NOW
    assert [row[0] for row in log_actions(db)].count("switched_off_volunteer") == 1


def test_a_volunteer_who_comes_back_is_switched_back_on_with_a_new_code(db_with_settings):
    """Same account and username, so the log keeps everything they did under one name.
    The old password stops working: they choose a new one with the code."""
    db = db_with_settings
    alex = coordinator(db)
    sam = volunteer_with_password(db, NOW, "Sam")
    accounts.switch_off_volunteer(db, sam, alex, NOW)
    months_later = NOW + timedelta(days=120)

    issued = accounts.switch_on_volunteer(db, sam, alex, months_later)

    assert sam.disabled_at is None
    assert not issued.new_account
    with pytest.raises(WrongDetails):
        accounts.log_in_staff(db, "Sam", PASSWORD, None, months_later)
    accounts.set_staff_password(db, "Sam", issued.code, "a new phrase for a new term", None, months_later)
    assert accounts.log_in_staff(db, "Sam", "a new phrase for a new term", None, months_later) is sam
    assert len(db.scalars(select(Staff).where(Staff.username == "Sam")).all()) == 1
    assert [row[0] for row in log_actions(db)][-2:] == ["switched_on_volunteer", "issued_setup_code"]


def test_switching_on_an_account_that_is_on_is_refused(db_with_settings):
    """It would quietly stop their password working."""
    db = db_with_settings
    sam = volunteer_with_password(db, NOW, "Sam")

    with pytest.raises(AccountProblem, match="already switched on"):
        accounts.switch_on_volunteer(db, sam, coordinator(db), NOW)
    assert accounts.log_in_staff(db, "Sam", PASSWORD, None, NOW) is sam


def test_a_coordinator_can_not_pick_their_own_account(db_with_settings):
    """So they can't switch themselves off by mistake, and there's always a coordinator left."""
    db = db_with_settings
    alex = coordinator(db)

    with pytest.raises(AccountProblem, match="That's your own account"):
        accounts.staff_with_id(db, alex.id, alex)
    with pytest.raises(NotFound):
        accounts.staff_with_id(db, 999_999, alex)


# ---------- several coordinators (decided 11 November) ----------


def test_a_volunteer_is_made_a_coordinator_and_back(db_with_settings):
    db = db_with_settings
    alex = coordinator(db)
    jordan = volunteer_with_password(db, NOW, "Jordan")

    accounts.make_coordinator(db, jordan, alex, NOW)
    assert jordan.role == "coordinator"
    # Same account, same password.
    assert accounts.log_in_staff(db, "Jordan", PASSWORD, None, NOW) is jordan

    accounts.make_volunteer(db, jordan, alex, NOW)
    assert jordan.role == "volunteer"
    assert log_actions(db)[-2:] == [("made_coordinator", alex.id, None, jordan.id), ("made_volunteer", alex.id, None, jordan.id)]


def test_a_new_coordinator_takes_over_from_the_old_one(db_with_settings):
    """Alex is leaving: Alex makes Jordan a coordinator, then Jordan switches Alex off."""
    db = db_with_settings
    alex = coordinator(db)
    jordan = volunteer_with_password(db, NOW, "Jordan")

    accounts.make_coordinator(db, jordan, alex, NOW)
    accounts.switch_off_volunteer(db, alex, jordan, NOW)

    assert alex.disabled_at == NOW
    assert log_actions(db)[-1] == ("switched_off_volunteer", jordan.id, None, alex.id)


@pytest.mark.parametrize(
    "change, before, refusal",
    [
        (accounts.make_coordinator, "coordinator", "Jordan is a coordinator already."),
        (accounts.make_volunteer, "volunteer", "Jordan is a volunteer already."),
    ],
)
def test_changing_to_the_role_they_have_is_refused(db_with_settings, change, before, refusal):
    db = db_with_settings
    jordan = make_staff(db, "Jordan", role=before)

    with pytest.raises(AccountProblem, match=refusal):
        change(db, jordan, coordinator(db), NOW)


def test_a_switched_off_volunteer_is_not_made_a_coordinator(db_with_settings):
    """Switch them on first: that gives them a new setup code, so it really is them."""
    db = db_with_settings
    alex = coordinator(db)
    jordan = volunteer_with_password(db, NOW, "Jordan")
    accounts.switch_off_volunteer(db, jordan, alex, NOW)

    with pytest.raises(AccountProblem, match="switched off. Switch it on first."):
        accounts.make_coordinator(db, jordan, alex, NOW)
    assert jordan.role == "volunteer"


def test_someone_made_a_volunteer_a_moment_ago_can_not_change_accounts(db_with_settings):
    """Their page still shows the buttons, but the server reads their role again."""
    db = db_with_settings
    alex = coordinator(db)
    jordan = make_staff(db, "Jordan", role="coordinator")
    sam = make_staff(db, "Sam")
    accounts.make_volunteer(db, jordan, alex, NOW)

    with pytest.raises(accounts.NotACoordinatorAnyMore):
        accounts.make_coordinator(db, sam, jordan, NOW)
    assert sam.role == "volunteer"


@pytest.fixture
def two_coordinators(engine):
    """Alex and Jordan, saved for real, because two connections need to see them."""
    with Session(engine) as db:
        alex = Staff(username="Race Alex", role="coordinator")
        jordan = Staff(username="Race Jordan", role="coordinator")
        db.add_all([alex, jordan])
        db.commit()
        ids = {"alex": alex.id, "jordan": jordan.id}
    yield ids
    with Session(engine) as tidy:
        tidy.execute(delete(AuditLog).where(AuditLog.staff_id.in_(ids.values())))
        tidy.execute(delete(Staff).where(Staff.id.in_(ids.values())))
        tidy.commit()


def test_two_coordinators_make_each_other_volunteers_at_the_same_moment(engine, two_coordinators):
    """Without the lock both would pass the check, and the food bank would have no coordinator."""
    results = {}

    def jordan_demotes_alex():
        with Session(engine) as db:
            jordan, alex = db.get(Staff, two_coordinators["jordan"]), db.get(Staff, two_coordinators["alex"])
            try:
                accounts.make_volunteer(db, alex, jordan, NOW)
                db.commit()
                results["jordan"] = "done"
            except accounts.NotACoordinatorAnyMore as refusal:
                results["jordan"] = refusal

    with Session(engine) as db:
        alex, jordan = db.get(Staff, two_coordinators["alex"]), db.get(Staff, two_coordinators["jordan"])
        accounts.make_volunteer(db, jordan, alex, NOW)
        racer = threading.Thread(target=jordan_demotes_alex)
        racer.start()
        wait_until_someone_is_waiting_for_a_lock(engine)
        db.commit()
    racer.join(timeout=10)

    assert isinstance(results["jordan"], accounts.NotACoordinatorAnyMore)
    with Session(engine) as db:
        roles = dict(db.execute(select(Staff.username, Staff.role).where(Staff.id.in_(two_coordinators.values()))).all())
    assert roles == {"Race Alex": "coordinator", "Race Jordan": "volunteer"}


def test_two_coordinators_add_the_same_name_at_the_same_moment(db_with_settings, monkeypatch):
    """Both checked "no Sam yet" before either saved. The second is told the name is taken."""
    db = db_with_settings
    alex = coordinator(db)
    accounts.add_volunteer(db, "Sam", alex, NOW)
    monkeypatch.setattr(accounts, "_staff_named", lambda db, username: None)  # as if it checked before the first saved

    with pytest.raises(NameTaken, match="already an account called sam"):
        accounts.add_volunteer(db, "sam", alex, NOW)


# ---------- the setup script (R3) ----------


def test_the_setup_script_makes_the_first_coordinator(db_with_settings):
    db = db_with_settings

    issued = accounts.set_up_first_coordinator(db, "Alex", NOW)

    alex = db.scalar(select(Staff))
    assert (alex.username, alex.role, alex.created_by_staff_id) == ("Alex", "coordinator", None)
    assert issued.new_account
    # Nobody gave the code: the script did.
    assert db.scalar(select(SetupCode)).issued_by_staff_id is None
    assert log_actions(db) == [
        ("created_coordinator", None, None, alex.id),
        ("issued_setup_code", None, None, alex.id),
    ]
    accounts.set_staff_password(db, "alex", issued.code, PASSWORD, None, NOW)
    assert accounts.log_in_staff(db, "Alex", PASSWORD, None, NOW) is alex


def test_running_the_setup_script_again_gives_a_new_code(db_with_settings):
    """For a coordinator who forgot their password."""
    db = db_with_settings
    first = accounts.set_up_first_coordinator(db, "Alex", NOW)

    second = accounts.set_up_first_coordinator(db, "ALEX", NOW)

    assert not second.new_account
    assert second.code != first.code
    assert len(db.scalars(select(Staff)).all()) == 1


def test_the_setup_script_never_makes_a_second_coordinator(db_with_settings):
    db = db_with_settings
    accounts.set_up_first_coordinator(db, "Alex", NOW)

    with pytest.raises(AccountProblem, match="already set up: Alex"):
        accounts.set_up_first_coordinator(db, "Jordan", NOW)


def test_the_setup_script_does_not_turn_a_volunteer_into_the_coordinator(db_with_settings):
    db = db_with_settings
    accounts.set_up_first_coordinator(db, "Alex", NOW)
    make_staff(db, "Sam")

    with pytest.raises(AccountProblem, match="is a volunteer"):
        accounts.set_up_first_coordinator(db, "Sam", NOW)


# ---------- at the same moment ----------


def test_ten_wrong_tries_at_the_same_moment_still_get_only_5_checks(engine):
    """Without the lock in wait_until, all 10 would count 0 earlier tries and all be checked.

    Each try has its own connection, like 10 phones, and commits for real, so
    the test tidies up after itself.
    """
    with Session(engine) as db:
        db.add(Settings(**TEST_SETTINGS))
        db.commit()
    start_together = threading.Barrier(10)
    answers = []

    def one_phone():
        with Session(engine) as db:
            start_together.wait()
            try:
                accounts.log_in_student(db, ID_NUMBER, WRONG, None, NOW)
            except (WrongDetails, TooManyTries) as answer:
                answers.append(type(answer))

    try:
        phones = [threading.Thread(target=one_phone) for _ in range(10)]
        for phone in phones:
            phone.start()
        for phone in phones:
            phone.join()
        assert sorted(answer.__name__ for answer in answers) == ["TooManyTries"] * 5 + ["WrongDetails"] * 5
    finally:
        with Session(engine) as db:
            db.execute(delete(LoginFailure))
            db.execute(delete(Settings))
            db.commit()
