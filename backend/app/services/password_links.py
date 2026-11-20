"""A first or forgotten password, by email (rules L7, L8).

1. On the website, the student types their MUN number and MCP.
2. Link2Feed finds the MCP. The MUN number on that record must be the one typed,
   and the record must have an email.
3. If so, our system makes their account (the first time), and emails a link to
   that address: one use, for an hour. The email address is used for that one
   email and never kept (L2).
4. The student taps the link, chooses a password, and is logged in.

Since 19 Nov evening the page says what happened (Prakash's choice, changing L8):
the link was sent, the numbers don't match, or the record has no email. The same
words for everything hid whether someone uses a food bank from anyone holding their
two cards, but confused real students. Wrong tries are still limited, and the link
only ever goes to the inbox on their Link2Feed record.

No setup codes, and no trip to the counter for a forgotten password.

The link's secret is kept like a setup code: only its keyed hash, in setup_codes
(one per account, so a new link replaces the old one).
"""

import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.link2feed import Link2Feed
from app.models import SetupCode, Student
from app.problems import Problem
from app.security.keyed_hash import id_hash, keyed_hash
from app.security.passwords import hash_password
from app.security.sessions import end_every_session
from app.security.wrong_tries import IP_TRIES, count_wrong_try, ip_counted_under, wait_until
from app.services import accounts
from app.services.accounts import TooManyTries
from app.services.settings import food_bank_settings

# What the page says (19 Nov evening: what happened, not the same words every time).
SENT = (
    "We've sent a link to the email address on your food bank record. It works once and expires in 1 hour. "
    "If it doesn't arrive within 10 minutes, please check your spam folder."
)
SENT_ALREADY = (
    "We sent you a link a moment ago. Please check your email, including your spam folder. "
    "You can request another link in 2 minutes."
)
NO_MATCH = "These numbers don't match our records. Please check your ID number and MCP number, and try again."
NO_EMAIL = "There's no email address on your food bank record. Please visit the counter to add one."
LINK_LIFETIME = timedelta(hours=1)
# At most one email every 2 minutes for an account, so nobody can fill someone's inbox.
ONE_EMAIL_EVERY = timedelta(minutes=2)
LINK_GONE = "This link has expired or has already been used. Please request a new one."


class LinkGone(Problem):
    """410: gone. The page offers to ask for a new link."""

    status_code = 410


@dataclass
class LinkToSend:
    to: str
    secret: str


def ask_for_a_link(
    db: Session, id_number: str, mcp: str, link2feed: Link2Feed, client_ip: str | None, now: datetime
) -> LinkToSend | None:
    """The link to email, or None if one was sent a moment ago (the page says SENT_ALREADY).

    Problem(NO_MATCH) if the numbers don't match, Problem(NO_EMAIL) if the record has no
    email. Wrong tries count, 5 per 15 minutes for a number and 50 for a computer, like
    passwords (P9), but on their own: someone trying numbers here never slows down the
    student's own logging in. The caller commits, even when this raises, so a wrong try counts.
    """
    settings = food_bank_settings(db)
    counted_under = keyed_hash("password-link-tries", id_number)
    computer = None if client_ip is None else ip_counted_under(client_ip)
    waits = [wait_until(db, counted_under, settings, now)]
    if computer is not None:
        waits.append(wait_until(db, computer, settings, now, tries=IP_TRIES))
    latest = max((moment for moment in waits if moment is not None), default=None)
    if latest is not None:
        raise TooManyTries(latest, now)

    client = link2feed.find_by_mcp(mcp)
    on_record = re.sub(r"\D", "", (client.mun_number if client else None) or "")
    if client is None or not hmac.compare_digest(on_record, id_number):
        count_wrong_try(db, counted_under, now, also_under=computer)
        raise Problem(NO_MATCH)
    if not client.email:
        raise Problem(NO_EMAIL)

    student, _ = accounts.find_or_make_student(db, id_hash(id_number), None, now, lock=True)
    earlier = db.scalar(select(SetupCode).where(SetupCode.student_id == student.id))
    if earlier is not None and earlier.issued_at > now - ONE_EMAIL_EVERY:
        return None
    secret = secrets.token_urlsafe(32)
    db.execute(delete(SetupCode).where(SetupCode.student_id == student.id))
    db.add(
        SetupCode(
            code_hash=_link_hash(secret),
            student_id=student.id,
            issued_by_staff_id=None,
            issued_at=now,
            expires_at=now + LINK_LIFETIME,
        )
    )
    accounts.log(db, None, "emailed_password_link", now, student=student)
    return LinkToSend(to=client.email, secret=secret)


def choose_password(db: Session, secret: str, new_password: str, now: datetime) -> Student:
    """The link was tapped: a new password, the link used up, and every other login ended.

    If they had a password before, it counts as a reset: they'll see "password reset on DATE" (R4).
    The caller commits and logs them in.
    """
    link = db.scalar(select(SetupCode).where(SetupCode.code_hash == _link_hash(secret), SetupCode.student_id.is_not(None)))
    if link is None or link.expires_at <= now:
        raise LinkGone(LINK_GONE)
    student = db.get(Student, link.student_id)
    db.delete(link)  # it works once
    end_every_session(db, student)
    if student.password_hash is not None:
        student.password_reset_at = now
    student.password_hash = hash_password(new_password)
    accounts.log(db, None, "set_password_by_email", now, student=student)
    return student


def the_email(link: LinkToSend, site_url: str) -> tuple[str, str]:
    """Subject and words. The secret goes after a #: browsers never send that part to a
    server, so it can't end up in a log on the way to our website."""
    address = f"{site_url.rstrip('/')}/set-password#{link.secret}"
    subject = "Set your Campus Food Bank password"
    body = (
        "Hello,\n\n"
        "We received a request to set the password for your MUN Campus Food Bank account.\n\n"
        f"Use this link to set it. The link works once and expires in 1 hour:\n{address}\n\n"
        "If you didn't request this, you can ignore this email. Your account won't change.\n\n"
        "MUN Campus Food Bank"
    )
    return subject, body


def _link_hash(secret: str) -> str:
    return keyed_hash("password-link", secret)
