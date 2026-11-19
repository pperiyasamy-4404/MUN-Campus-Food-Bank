"""The pretend inbox: what the pretend email service "sent" (app/mail.py). Demo and building only.

It stands for the students' own inboxes, so a demo can show the password email
arriving. It goes away with the pretend email service, when there's a real one.
"""

from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel

from app.mail import MailerToUse
from app.services.pickup_days import NEWFOUNDLAND

router = APIRouter(prefix="/api")


class InboxEmail(BaseModel):
    to: str
    subject: str
    body: str
    sent_at: datetime


@router.get("/pretend-inbox")
def pretend_inbox(mailer: MailerToUse) -> list[InboxEmail]:
    """Newest first."""
    return [
        InboxEmail(to=email.to, subject=email.subject, body=email.body, sent_at=email.sent_at.astimezone(NEWFOUNDLAND))
        for email in mailer.inbox()
    ]
