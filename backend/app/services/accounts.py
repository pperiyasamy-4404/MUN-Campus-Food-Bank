"""Accounts and logging in: setup codes, passwords, and who did what (P1-P10, R1-R4).

Everything here is plain Python with a database session: no cookies, no web
addresses. app/routes/login.py and app/routes/accounts.py turn it into web
addresses, and tests can check each rule straight from here.

The routes commit. The one exception is a wrong try, which is saved the moment
it happens (see count_wrong_try).
"""

import hmac
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from math import ceil

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import refused_by
from app.models import AuditLog, SetupCode, Staff, Student
from app.problems import NameTaken, NotFound, Problem
from app.security import wrong_tries
from app.security.keyed_hash import id_hash, username_hash
from app.security.passwords import hash_password, needs_new_hash, password_check
from app.security.sessions import end_every_session, end_old_sessions
from app.security.setup_codes import new_setup_code, setup_code_hash
from app.security.wrong_tries import (
    count_wrong_try,
    forget_wrong_tries,
    tries_counted_under,
    wait_until,
)
from app.services import locks
from app.services.pickup_days import NEWFOUNDLAND
from app.services.settings import food_bank_settings

Account = Student | Staff


# ---------- what can go wrong ----------


class AccountProblem(Problem):
    """Something about an account the person can fix, like a password that's their ID number."""


class OldSystemQuestion(AccountProblem):
    """A new card: its old-system pickup must be answered before its account is made (review S-4)."""

    status_code = 422


class NotACoordinatorAnyMore(Problem):
    """Another coordinator made this one a volunteer, or switched them off, a moment ago."""

    status_code = 403


class WrongDetails(AccountProblem):
    """The same words whatever was wrong: no account, no password set yet, the
    wrong password, a wrong or expired code. So the answer never tells anyone
    whether a number has an account (P9)."""

    status_code = 401


class TooManyTries(AccountProblem):
    status_code = 429

    def __init__(self, next_try_at: datetime, now: datetime):
        self.retry_after_seconds = max(1, ceil((next_try_at - now).total_seconds()))
        minutes = ceil(self.retry_after_seconds / 60)
        super().__init__(f"Too many wrong tries. Try again in {minutes} minute{'' if minutes == 1 else 's'}.")


WRONG_STUDENT_PASSWORD = "That ID number and password don't match."
WRONG_STUDENT_CODE = "That ID number and setup code don't match, or the code has run out."
WRONG_STAFF_PASSWORD = "That username and password don't match."
WRONG_STAFF_CODE = "That username and setup code don't match, or the code has run out."


@dataclass
class IssuedCode:
    """A setup code to show once, at the counter or from the setup script. Never saved."""

    code: str
    expires_at: datetime
    new_account: bool = False
    # For a student's code: their account, so the counter can say when they can next pick up.
    student: Student | None = None


# ---------- at the counter (R1) ----------


def give_student_setup_code(
    db: Session,
    id_number: str,
    volunteer: Staff,
    now: datetime,
    old_system_pickup_on: date | None = None,
    log_out_everywhere: bool = False,
    old_system_answered: bool = True,
) -> IssuedCode:
    """The volunteer has checked the student's MUN card and typed its number.

    A new card gets an account. A card that already has one gets a new code,
    which is how a forgotten password is reset. The old password keeps working
    until the new code is used, so a code given by mistake locks nobody out.

    old_system_pickup_on: the student's last pickup in the food bank's old
    system, from the old records (decided 12 Nov). The pickup gap counts from it
    too. Example: food on 12 November the old way, a code on 21 November, and
    booking waits until 12 December. Left out, an earlier one is kept.

    old_system_answered=False: the volunteer wasn't asked (review S-4, 14 Nov). A
    card with an account answered when it was made, so that's fine. A new card
    gets nothing yet: OldSystemQuestion asks for the answer first.

    log_out_everywhere: "my flatmate knows my password" (review X5d, 14 Nov). Every
    login of the account ends now, not only when the new code is used tonight.
    """
    check_old_system_pickup(old_system_pickup_on, now)
    hashed = id_hash(id_number)
    if not old_system_answered and db.scalar(select(Student.id).where(Student.id_hash == hashed)) is None:
        raise OldSystemQuestion(
            'This card is new here. Choose their last pickup in the old system, or tick "No pickup in the old system".'
        )
    student, new_account = find_or_make_student(db, hashed, volunteer, now)
    record_old_system_pickup(db, student, old_system_pickup_on, volunteer, now)
    if log_out_everywhere and not new_account:
        end_every_session(db, student)
        log(db, volunteer, "logged_out_everywhere", now, student=student)
    issued = _give_setup_code(db, student, volunteer, now)
    issued.new_account = new_account
    issued.student = student
    return issued


def find_or_make_student(
    db: Session, hashed: str, volunteer: Staff | None, now: datetime, lock: bool = False
) -> tuple[Student, bool]:
    """The account for this card, made now if it's the first time. Returns it, and whether it's new.

    volunteer=None: the student is making it themselves, asking for their first
    password by email after Link2Feed matched them (L7).

    Two volunteers typing the same new card at the same second both find no
    account and both try to make one. The database's one-card-one-account rule
    (uq_students_id_hash) makes the second wait, then refuses it. The second
    then uses the account the first just made (21.5, 14 Nov), instead of
    answering "Something went wrong". lock=True locks the account, for the counter.
    """
    found = db.scalar(select(Student.id).where(Student.id_hash == hashed))
    student = (locks.student(db, found) if lock else db.get(Student, found)) if found is not None else None
    if student is not None:
        return student, False
    try:
        with db.begin_nested():
            student = Student(id_hash=hashed, created_at=now, created_by_staff_id=volunteer.id if volunteer else None)
            db.add(student)
            db.flush()
    except IntegrityError as error:
        if refused_by(error) != "uq_students_id_hash":
            raise
        made = db.scalar(select(Student.id).where(Student.id_hash == hashed))
        return (locks.student(db, made) if lock else db.get(Student, made)), False
    log(db, volunteer, "created_student", now, student=student)
    return student, True


def check_old_system_pickup(on: date | None, now: datetime) -> None:
    if on is not None and on > now.astimezone(NEWFOUNDLAND).date():
        raise AccountProblem("The last pickup in the old system can't be in the future.")


def record_old_system_pickup(db: Session, student: Student, on: date | None, volunteer: Staff, now: datetime) -> None:
    """The student's last pickup in the food bank's old system, from the old records (decided 12 Nov).

    None (never, or not given) keeps what's there: a later code for a forgotten
    password doesn't wipe a date typed before. An older date never replaces a
    later one either (review C3, 14 Nov): typed from an older paper record, it
    would start the pickup gap earlier and let the student book too soon.
    """
    check_old_system_pickup(on, now)
    if on is not None and (student.old_system_pickup_on is None or on > student.old_system_pickup_on):
        student.old_system_pickup_on = on
        log(db, volunteer, "recorded_old_system_pickup", now, student=student)


# ---------- students, on their own phone ----------


def set_student_password(
    db: Session,
    id_number: str,
    code: str,
    new_password: str,
    device_cookie: str | None,
    now: datetime,
    client_ip: str | None = None,
) -> Student:
    """ID number and setup code, then a password only the student knows (R1).

    Logs the student out everywhere else. If they had a password before, it
    counts as a reset, and they'll see "password reset on DATE" (R4).
    """
    if new_password == id_number:
        raise AccountProblem("Choose a password that isn't your ID number.")
    student = db.scalar(select(Student).where(Student.id_hash == id_hash(id_number)))
    _use_setup_code(db, student, code, id_hash(id_number), device_cookie, now, WRONG_STUDENT_CODE, client_ip)
    assert student is not None  # _use_setup_code refuses when there's no account
    if student.password_hash is not None:
        student.password_reset_at = now
    student.password_hash = hash_password(new_password)
    return student


def log_in_student(
    db: Session, id_number: str, password: str, device_cookie: str | None, now: datetime, client_ip: str | None = None
) -> Student:
    """P6: the ID number and the password, checked against the HMAC and the argon2 hash.

    client_ip: the computer's address, for the second wrong-tries limit (review X3a).
    """
    student = db.scalar(select(Student).where(Student.id_hash == id_hash(id_number)))
    _check_password(db, student, password, id_hash(id_number), device_cookie, now, WRONG_STUDENT_PASSWORD, client_ip)
    assert student is not None  # _check_password refuses when there's no account
    return student


# ---------- staff ----------


def set_staff_password(
    db: Session,
    username: str,
    code: str,
    new_password: str,
    device_cookie: str | None,
    now: datetime,
    client_ip: str | None = None,
) -> Staff:
    """The same as for students: the coordinator never sees the password (R3)."""
    if new_password.lower() == username.lower():
        raise AccountProblem("Choose a password that isn't your username.")
    staff = _active_staff_named(db, username)
    _use_setup_code(db, staff, code, username_hash(username), device_cookie, now, WRONG_STAFF_CODE, client_ip)
    assert staff is not None
    staff.password_hash = hash_password(new_password)
    return staff


def log_in_staff(
    db: Session, username: str, password: str, device_cookie: str | None, now: datetime, client_ip: str | None = None
) -> Staff:
    """A switched-off account logs in to nothing, with the same words as a wrong password."""
    staff = _active_staff_named(db, username)
    _check_password(db, staff, password, username_hash(username), device_cookie, now, WRONG_STAFF_PASSWORD, client_ip)
    assert staff is not None
    return staff


# ---------- coordinators (R3) ----------
#
# There can be several coordinators (decided 11 November). Any coordinator looks
# after every other staff account: setup codes, switching off and on, and making
# someone a coordinator or a volunteer. Nobody can change their own account
# here, so the coordinator doing it is always left, and there is never none.


def add_volunteer(db: Session, username: str, coordinator: Staff, now: datetime) -> tuple[Staff, IssuedCode]:
    """A new volunteer account, with a setup code to give them."""
    taken = NameTaken(f"There's already an account called {username}. Try adding an initial, like {username} B.")
    if _staff_named(db, username) is not None:
        raise taken
    # Two coordinators adding "Sam" at the same moment both pass the check above.
    # The database's rule (names unique ignoring capitals) refuses the second.
    try:
        with db.begin_nested():
            volunteer = Staff(username=username, role="volunteer", created_at=now, created_by_staff_id=coordinator.id)
            db.add(volunteer)
            db.flush()
    except IntegrityError as error:
        if refused_by(error) != "uq_staff_username_lower":
            raise
        raise taken from None
    log(db, coordinator, "created_volunteer", now, staff=volunteer)
    issued = _give_setup_code(db, volunteer, coordinator, now)
    issued.new_account = True
    return volunteer, issued


def give_volunteer_setup_code(db: Session, volunteer: Staff, coordinator: Staff, now: datetime) -> IssuedCode:
    """For a volunteer or another coordinator who hasn't set a password yet, lost
    their code, or forgot their password."""
    if volunteer.disabled_at is not None:
        raise AccountProblem(f"{volunteer.username}'s account is switched off.")
    return _give_setup_code(db, volunteer, coordinator, now)


def switch_off_volunteer(db: Session, volunteer: Staff, coordinator: Staff, now: datetime) -> None:
    """A volunteer who leaves can't log in again, starting now, until they're switched back on.

    The account itself is kept, so the log can still say who did what (R4).
    Another coordinator can be switched off too, like one who has left.
    """
    _lock_both(db, coordinator, volunteer)
    if volunteer.disabled_at is not None:
        return
    volunteer.disabled_at = now
    db.execute(delete(SetupCode).where(SetupCode.staff_id == volunteer.id))
    end_every_session(db, volunteer)
    log(db, coordinator, "switched_off_volunteer", now, staff=volunteer)


def switch_on_volunteer(db: Session, volunteer: Staff, coordinator: Staff, now: datetime) -> IssuedCode:
    """A volunteer who comes back keeps their account and username, so the log
    keeps all they did under one name.

    Their old password stops working, and they choose a new one with the code
    this gives. They may have been away for months, and the old password could
    have been shared or forgotten since. A code handed over in person also
    shows it really is them.
    """
    if volunteer.disabled_at is None:
        raise AccountProblem(f"{volunteer.username}'s account is already switched on.")
    volunteer.disabled_at = None
    volunteer.password_hash = None
    log(db, coordinator, "switched_on_volunteer", now, staff=volunteer)
    return _give_setup_code(db, volunteer, coordinator, now)


def make_coordinator(db: Session, volunteer: Staff, coordinator: Staff, now: datetime) -> None:
    """A volunteer becomes a coordinator, with the same account and password.

    For a second person in charge, or a new coordinator taking over: the one
    leaving is then made a volunteer or switched off by the new one.
    """
    _lock_both(db, coordinator, volunteer)
    if volunteer.role == "coordinator":
        raise AccountProblem(f"{volunteer.username} is a coordinator already.")
    if volunteer.disabled_at is not None:
        raise AccountProblem(f"{volunteer.username}'s account is switched off. Switch it on first.")
    volunteer.role = "coordinator"
    log(db, coordinator, "made_coordinator", now, staff=volunteer)


def make_volunteer(db: Session, other: Staff, coordinator: Staff, now: datetime) -> None:
    """Another coordinator goes back to being a volunteer. Their next click on a
    coordinator page is refused, because every request reads the role again."""
    _lock_both(db, coordinator, other)
    if other.role == "volunteer":
        raise AccountProblem(f"{other.username} is a volunteer already.")
    other.role = "volunteer"
    log(db, coordinator, "made_volunteer", now, staff=other)


def staff_with_id(db: Session, staff_id: int, coordinator: Staff) -> Staff:
    """Any staff account but the coordinator's own.

    Nobody changes their own account here: it stops a coordinator switching
    themselves off by mistake, and it means the one doing it always stays a
    coordinator, so there is never none. Their own password is reset by another
    coordinator, or by the setup script on the server.
    """
    staff = db.get(Staff, staff_id)
    if staff is None:
        raise NotFound("There's no staff account with that number.")
    if staff.id == coordinator.id:
        raise AccountProblem("That's your own account. Another coordinator can change it.")
    return staff


def _lock_both(db: Session, coordinator: Staff, other: Staff) -> None:
    """Lock both accounts, lowest id first, then check the coordinator still is one.

    Without this, Alex makes Jordan a volunteer while Jordan makes Alex a
    volunteer, at the same moment: both checks pass and nobody is coordinator.
    With it, the second waits, sees it was made a volunteer, and is refused.
    """
    locks.staff(db, [coordinator.id, other.id])
    if coordinator.role != "coordinator" or coordinator.disabled_at is not None:
        raise NotACoordinatorAnyMore("You're not a coordinator any more, so this wasn't done.")


def set_up_first_coordinator(db: Session, username: str, now: datetime) -> IssuedCode:
    """Run once on the server when the system is installed (R3). There is no web page for it.

    Run again with a coordinator's username, it gives them a new code, for a
    forgotten password. It never makes another coordinator: after the first,
    a coordinator makes a volunteer a coordinator on the Staff page.
    """
    named = _staff_named(db, username)
    if named is not None:
        if named.role != "coordinator":
            raise AccountProblem(f"{named.username} is a volunteer, not a coordinator.")
        return _give_setup_code(db, named, None, now)

    coordinators = db.scalars(select(Staff.username).where(Staff.role == "coordinator")).all()
    if coordinators:
        raise AccountProblem(
            f"A coordinator is already set up: {', '.join(coordinators)}. "
            "To give one a new setup code, run this again with that username. "
            "To add a coordinator, a coordinator makes a volunteer one on the Staff page."
        )
    coordinator = Staff(username=username, role="coordinator", created_at=now, created_by_staff_id=None)
    db.add(coordinator)
    db.flush()
    log(db, None, "created_coordinator", now, staff=coordinator)
    issued = _give_setup_code(db, coordinator, None, now)
    issued.new_account = True
    return issued


# ---------- shared steps ----------


def log(
    db: Session,
    by: Staff | None,
    action: str,
    now: datetime,
    *,
    student: Student | None = None,
    staff: Staff | None = None,
) -> None:
    """One line in the audit log (R4). by=None means the setup script, or a student by
    themselves (a password link by email, L7): the action says which."""
    db.add(
        AuditLog(
            at=now,
            staff_id=by.id if by else None,
            action=action,
            student_id=student.id if student else None,
            affected_staff_id=staff.id if staff else None,
        )
    )


def _give_setup_code(db: Session, account: Account, by: Staff | None, now: datetime) -> IssuedCode:
    """A new code for the account, replacing any earlier one, so each account has at most one."""
    is_student = isinstance(account, Student)
    db.execute(delete(SetupCode).where(_setup_code_of(account)))
    code = new_setup_code()
    expires_at = now + timedelta(days=food_bank_settings(db).setup_code_days)
    db.add(
        SetupCode(
            code_hash=setup_code_hash(code),
            student_id=account.id if is_student else None,
            staff_id=None if is_student else account.id,
            issued_by_staff_id=by.id if by else None,
            issued_at=now,
            expires_at=expires_at,
        )
    )
    if is_student:
        log(db, by, "issued_setup_code", now, student=account)
    else:
        log(db, by, "issued_setup_code", now, staff=account)
    return IssuedCode(code=code, expires_at=expires_at)


def _may_try(db: Session, who_hash: str, device_cookie: str | None, client_ip: str | None, now: datetime) -> tuple[str, str | None]:
    """Refuse with "Too many wrong tries" if this number (or trusted device) or this computer must wait (P9).

    Returns the names to count a wrong try under: the number's (or the trusted
    device's), and the computer's. A trusted device skips the computer's limit
    (review X3a): at 5 pm many students share one campus IP address.
    """
    settings = food_bank_settings(db)
    counted_under = tries_counted_under(who_hash, device_cookie)
    trusted = counted_under != who_hash
    computer = None if trusted or client_ip is None else wrong_tries.ip_counted_under(client_ip)
    waits = [wait_until(db, counted_under, settings, now)]
    if computer is not None:
        waits.append(wait_until(db, computer, settings, now, tries=wrong_tries.IP_TRIES))
    latest = max((moment for moment in waits if moment is not None), default=None)
    if latest is not None:
        raise TooManyTries(latest, now)
    return counted_under, computer


def _use_setup_code(
    db: Session,
    account: Account | None,
    typed_code: str,
    who_hash: str,
    device_cookie: str | None,
    now: datetime,
    wrong: str,
    client_ip: str | None = None,
) -> None:
    """Check the code, then use it up. Wrong codes count as wrong tries, like passwords."""
    counted_under, computer = _may_try(db, who_hash, device_cookie, client_ip, now)

    setup_code = None if account is None else db.scalar(select(SetupCode).where(_setup_code_of(account)))
    if (
        setup_code is None
        or setup_code.expires_at <= now
        # compare_digest takes as long whether the first or the last character is wrong.
        or not hmac.compare_digest(setup_code.code_hash, setup_code_hash(typed_code))
    ):
        count_wrong_try(db, counted_under, now, also_under=computer)
        raise WrongDetails(wrong)

    db.delete(setup_code)  # it works once (R1)
    end_every_session(db, account)  # a new password logs out every old login
    forget_wrong_tries(db, counted_under)


def _check_password(
    db: Session,
    account: Account | None,
    password: str,
    who_hash: str,
    device_cookie: str | None,
    now: datetime,
    wrong: str,
    client_ip: str | None = None,
) -> None:
    counted_under, computer = _may_try(db, who_hash, device_cookie, client_ip, now)

    # With no account, this still checks against a made-up hash, so it takes as long.
    checked = password_check(account.password_hash if account else None, password)
    if checked is None:
        count_wrong_try(db, counted_under, now, also_under=computer)
        raise WrongDetails(wrong)

    assert account is not None and account.password_hash is not None
    # Saved again: made with older, weaker settings, or before passwords were tidied (review X5c).
    if checked == "matches, save it again" or needs_new_hash(account.password_hash):
        account.password_hash = hash_password(password)
    # The computer's wrong tries stay: logging in to your own account mustn't clear a guesser's count.
    forget_wrong_tries(db, counted_under)
    end_old_sessions(db, account, now)


def _staff_named(db: Session, username: str) -> Staff | None:
    """Capitals don't matter: "Sam" and "sam" are the same account (uq_staff_username_lower)."""
    return db.scalar(select(Staff).where(func.lower(Staff.username) == username.lower()))


def _active_staff_named(db: Session, username: str) -> Staff | None:
    staff = _staff_named(db, username)
    return staff if staff is not None and staff.disabled_at is None else None


def _setup_code_of(account: Account):
    if isinstance(account, Student):
        return SetupCode.student_id == account.id
    return SetupCode.staff_id == account.id
