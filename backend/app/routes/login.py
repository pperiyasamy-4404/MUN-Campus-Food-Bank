"""Logging in and out, a staff password with a setup code (P6, R3), and a
student's first or forgotten password by email (L7, L8).

ID numbers and passwords only ever come in the body of a POST, never in the
web address, so they can't end up in a browser's history or a server log (P10).
"""

from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, BackgroundTasks, Request, Response
from pydantic import BaseModel, Field, SecretStr

from app.config import config
from app.deps import DB, DeviceCookie, Login, LoginTicket, Now
from app.link2feed import Link2FeedAnswers
from app.mail import Email, MailerToUse
from app.models import Staff, Student
from app.security.inputs import IdNumber, McpNumber, NewPassword, Password, SetupCode, Username
from app.security.keyed_hash import id_hash, username_hash
from app.security.link2feed_pass import clear_pass_cookie
from app.security.sessions import clear_login_cookie, end_session, set_login_cookie, start_session
from app.security.wrong_tries import set_device_cookie
from app.services import accounts, password_links
from app.services.pickup_days import NEWFOUNDLAND

router = APIRouter(prefix="/api")


# ---------- what comes in ----------


class StudentLogin(BaseModel):
    id_number: IdNumber
    password: Password


class StaffLogin(BaseModel):
    username: Username
    password: Password


class StaffSetup(BaseModel):
    username: Username
    setup_code: SetupCode
    new_password: NewPassword


# ---------- what goes out ----------


class StudentMe(BaseModel):
    """Nothing about the student but what they need to see (P3)."""

    kind: Literal["student"] = "student"
    # Shown as "Your password was reset on 4 Nov" (R4).
    password_reset_at: datetime | None


class StaffMe(BaseModel):
    kind: Literal["staff"] = "staff"
    username: str
    role: Literal["volunteer", "coordinator"]


Me = Annotated[StudentMe | StaffMe, Field(discriminator="kind")]


def about(account: Student | Staff) -> StudentMe | StaffMe:
    if isinstance(account, Student):
        reset_at = account.password_reset_at
        return StudentMe(password_reset_at=reset_at.astimezone(NEWFOUNDLAND) if reset_at else None)
    return StaffMe(username=account.username, role=account.role)  # type: ignore[arg-type]


def logged_in(db: DB, response: Response, account: Student | Staff, who_hash: str, now: datetime) -> StudentMe | StaffMe:
    """Start the login, save everything, and hand the browser its cookies."""
    ticket, lifetime = start_session(db, account, now)
    db.commit()
    set_login_cookie(response, ticket, lifetime)
    # This browser has now logged in to this account, so its wrong tries count on their own (P9).
    set_device_cookie(response, who_hash)
    return about(account)


def client_ip(request: Request) -> str | None:
    """The computer's address, for the second wrong-tries limit (review X3a).

    Behind Caddy, uvicorn's --proxy-headers puts the real address here (deploy page).
    Only its keyed hash is ever saved.
    """
    return request.client.host if request.client else None


# ---------- the addresses ----------


@router.post("/student/login")
def student_login(
    details: StudentLogin, db: DB, now: Now, request: Request, response: Response, device: DeviceCookie = None
) -> StudentMe:
    id_number = details.id_number.get_secret_value()
    student = accounts.log_in_student(
        db, id_number, details.password.get_secret_value(), device, now, client_ip=client_ip(request)
    )
    return logged_in(db, response, student, id_hash(id_number), now)  # type: ignore[return-value]


# ---------- a first or forgotten password, by email (L7, L8) ----------


class PasswordLinkIn(BaseModel):
    id_number: IdNumber
    mcp: McpNumber


THIS_COMPUTER = {"localhost", "127.0.0.1", "::1"}


class SiteUrlNotSet(RuntimeError):
    """A server error on purpose: the student sees "Something went wrong on our side",
    and errors.log says what to fix."""


def check_site_url(request: Request) -> None:
    """SITE_URL left as this computer, on a server reached from somewhere else (20 Nov).

    Every link would point at localhost, which on a student's phone is the phone itself,
    so nobody could set a password, and nothing would say why. Refused before anything
    is counted or saved. The request's own address is only compared, never used in the
    link, so a made-up one can only cause this refusal (see config.site_url).
    """
    if urlsplit(config.site_url).hostname in THIS_COMPUTER and request.url.hostname not in THIS_COMPUTER:
        raise SiteUrlNotSet("SITE_URL in backend/.env still points to this computer. Set it to the website's real address.")


class PasswordLinkOut(BaseModel):
    # Sent, or sent a moment ago. A mismatch or no email is a 400 with the words.
    message: str


@router.post("/password-link")
def ask_for_a_password_link(
    details: PasswordLinkIn,
    db: DB,
    now: Now,
    request: Request,
    link2feed: Link2FeedAnswers,
    mailer: MailerToUse,
    background: BackgroundTasks,
) -> PasswordLinkOut:
    """MUN number and MCP: if Link2Feed matches them, a link goes to the email on their record.

    The answer says what happened (19 Nov evening). The email goes after the answer, so
    a slow email service never keeps the student waiting.
    """
    check_site_url(request)
    try:
        link = password_links.ask_for_a_link(
            db, details.id_number.get_secret_value(), details.mcp.get_secret_value(), link2feed, client_ip(request), now
        )
    finally:
        db.commit()  # a wrong try counts even though the answer is a refusal
    if link is None:
        return PasswordLinkOut(message=password_links.SENT_ALREADY)
    subject, body = password_links.the_email(link, config.site_url)
    background.add_task(mailer.send, Email(to=link.to, subject=subject, body=body, sent_at=now))
    return PasswordLinkOut(message=password_links.SENT)


class ChoosePassword(BaseModel):
    # The secret at the end of the emailed link, after the #.
    link: SecretStr
    new_password: NewPassword


@router.post("/set-password")
def choose_a_password(details: ChoosePassword, db: DB, now: Now, response: Response) -> StudentMe:
    """The emailed link was tapped: the new password, and they're logged in."""
    secret = details.link.get_secret_value()
    if len(secret) > 200:
        raise password_links.LinkGone(password_links.LINK_GONE)
    student = password_links.choose_password(db, secret, details.new_password.get_secret_value(), now)
    return logged_in(db, response, student, student.id_hash, now)  # type: ignore[return-value]


@router.post("/staff/login")
def staff_login(
    details: StaffLogin, db: DB, now: Now, request: Request, response: Response, device: DeviceCookie = None
) -> StaffMe:
    staff = accounts.log_in_staff(
        db, details.username, details.password.get_secret_value(), device, now, client_ip=client_ip(request)
    )
    return logged_in(db, response, staff, username_hash(details.username), now)  # type: ignore[return-value]


@router.post("/staff/setup")
def staff_setup(
    details: StaffSetup, db: DB, now: Now, request: Request, response: Response, device: DeviceCookie = None
) -> StaffMe:
    staff = accounts.set_staff_password(
        db,
        details.username,
        details.setup_code.get_secret_value(),
        details.new_password.get_secret_value(),
        device,
        now,
        client_ip=client_ip(request),
    )
    return logged_in(db, response, staff, username_hash(details.username), now)  # type: ignore[return-value]


@router.post("/logout", status_code=204)
def log_out(db: DB, response: Response, ticket: LoginTicket = None) -> None:
    """Ends this login only. The trusted-device cookie stays: it isn't a login.

    The Link2Feed pass goes too (L10). It's only good for its own student anyway,
    but on a shared computer it shouldn't outlive the login.
    """
    if ticket is not None:
        end_session(db, ticket)
        db.commit()
    clear_login_cookie(response)
    clear_pass_cookie(response)


@router.get("/me")
def who_am_i(login: Login, db: DB) -> Me | None:
    """Who is logged in on this browser, or null if nobody is."""
    if login is None:
        return None
    account = db.get(Student, login.student_id) if login.student_id else db.get(Staff, login.staff_id)
    if account is None or (isinstance(account, Staff) and account.disabled_at is not None):
        return None
    return about(account)
