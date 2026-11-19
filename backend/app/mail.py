"""Sending email, in one file, like Link2Feed (app/link2feed.py). Called mail.py, not email.py: that is a part of Python itself.

Only one email for now: the link to choose a password (L7). Until the food bank
has an email service (question P9: which address it comes from), a pretend one
"sends" it into a JSON file instead (backend/pretend_inbox.json, never
committed), and the Pretend inbox page shows it. That file stands for the
students' own inboxes, outside our system: our database never keeps an email
address (P3, L2).

When there's a real service, a real Mailer with the same send() goes here, and
the pretend inbox page goes away.
"""

import json
import os
import threading
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Annotated, Protocol

from fastapi import Depends

from app.config import config

# The pretend inbox keeps the newest few, like a demo would need.
KEEP = 50


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str
    sent_at: datetime


class Mailer(Protocol):
    def send(self, email: Email) -> None: ...


class PretendMailer:
    """Puts each email in a file instead of sending it. Memory only with no file (the tests)."""

    def __init__(self, file: Path | None = None):
        self.file = file
        self._sent: list[dict] = []
        self._lock = threading.Lock()

    def send(self, email: Email) -> None:
        with self._lock:
            sent = self._read()
            sent.insert(0, asdict(email) | {"sent_at": email.sent_at.isoformat()})
            self._write(sent[:KEEP])

    def inbox(self) -> list[Email]:
        """Newest first."""
        with self._lock:
            return [Email(**(one | {"sent_at": datetime.fromisoformat(one["sent_at"])})) for one in self._read()]

    def start_empty(self) -> None:
        with self._lock:
            self._write([])

    def _read(self) -> list[dict]:
        if self.file is None:
            return self._sent
        try:
            return json.loads(self.file.read_text(encoding="utf-8"))["sent"]
        except FileNotFoundError:
            return []

    def _write(self, sent: list[dict]) -> None:
        if self.file is None:
            self._sent = sent
            return
        partly = self.file.with_suffix(".tmp")
        partly.write_text(json.dumps({"sent": sent}, indent=2), encoding="utf-8")
        os.replace(partly, self.file)


def get_mailer() -> PretendMailer:
    """The email service routes use. A function, so a test can swap in its own. Pretend, for now."""
    return PretendMailer(Path(config.pretend_inbox_file))


MailerToUse = Annotated[PretendMailer, Depends(get_mailer)]
