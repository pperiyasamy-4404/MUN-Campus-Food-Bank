"""Everything our system knows about talking to Link2Feed, in one file (rules L1 to L16).

Link2Feed is the record book the food banks in St. John's share: who each person
is, their email, their household, and every visit at every food bank (L1). Our
server asks it two things and tells it one:

- find_by_mcp(mcp): who has this MCP? Their Link2Feed number, MUN number and email.
- last_visit(client_id): the date of their last visit, at any food bank.
- save_visit(client_id, on): they got food from the campus food bank today (L13).

Until the food bank has an API key and Link2Feed's manual, this is a pretend
Link2Feed (PretendLink2Feed): made-up people in a small file on this computer.
When the key comes, a real one with the same three functions takes its place,
and nothing else in our system changes. The manual may name things differently,
or answer in another shape: that's fixed here too.

Nothing Link2Feed answers is saved in our database or written in a log (L2).
The answers' repr() leaves the MUN number and email out, so even a stray print
or a crash report can't show them.
"""

import json
import os
import threading
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Annotated, Protocol

from fastapi import Depends

from app.config import config

# How a visit from our system is named in Link2Feed. Until the manual says, a guess.
CAMPUS_FOOD_BANK = "MUN Campus Food Bank"


@dataclass(frozen=True)
class Client:
    """One person in Link2Feed, as much as we need of them for a moment."""

    # Link2Feed's own number for the person. Means nothing outside Link2Feed.
    client_id: str
    # The 9 digits on their MUN card, if their record has it (question P1).
    mun_number: str | None = field(repr=False)
    # Where a "choose your password" link goes (L7). Used once, never saved.
    email: str | None = field(repr=False)
    # How many live in their household, for the item limit later (L16).
    household_size: int | None = field(default=None, repr=False)


class Link2Feed(Protocol):
    """What our system needs from Link2Feed. The pretend one and, later, the real one."""

    def find_by_mcp(self, mcp: str) -> Client | None:
        """The person with this MCP (12 digits), or None if there's nobody."""
        ...

    def last_visit(self, client_id: str) -> date | None:
        """The day of their last visit at any food bank, or None if they've never had one."""
        ...

    def save_visit(self, client_id: str, on: date) -> None:
        """They got food from the campus food bank on this day (L13). Saving it twice is one visit."""
        ...


class PretendLink2Feed:
    """A Link2Feed with made-up people, for building and the demo, before the real key comes.

    It keeps its people in a JSON file (backend/pretend_link2feed.json, never
    committed), so the server, the demo and you can all see the same people, and a
    visit saved at the counter is still there after a restart. With no file, it
    keeps them in memory only, which is what the tests use.

    It's another system's records, not ours: the file stands for Link2Feed's own
    database, far away. Our database never gets a copy (L2).
    """

    def __init__(self, file: Path | None = None):
        self.file = file
        self._people: list[dict] = []
        # One change at a time: the server answers several requests at once.
        self._lock = threading.Lock()

    # ---------- what our system asks ----------

    def find_by_mcp(self, mcp: str) -> Client | None:
        with self._lock:
            person = next((p for p in self._read() if p["mcp"] == mcp), None)
        if person is None:
            return None
        return Client(
            client_id=person["client_id"],
            mun_number=person.get("mun_number"),
            email=person.get("email"),
            household_size=person.get("household_size"),
        )

    def last_visit(self, client_id: str) -> date | None:
        with self._lock:
            visits = self._person(self._read(), client_id)["visits"]
        return max((date.fromisoformat(visit["on"]) for visit in visits), default=None)

    def save_visit(self, client_id: str, on: date) -> None:
        with self._lock:
            people = self._read()
            visits = self._person(people, client_id)["visits"]
            visit = {"on": on.isoformat(), "food_bank": CAMPUS_FOOD_BANK}
            # Saved again (a volunteer trying again after our side failed) is still one visit that day.
            if visit not in visits:
                visits.append(visit)
                self._write(people)

    # ---------- for the demo and the tests: making up people ----------

    def add_person(
        self,
        mcp: str,
        mun_number: str | None,
        email: str | None,
        household_size: int = 1,
        visits: tuple[tuple[date, str], ...] = (),
    ) -> str:
        """A made-up person, signed up at a counter. Returns their Link2Feed number.

        visits: (day, which food bank), like (date(2026, 11, 5), "Another food bank").
        """
        with self._lock:
            people = self._read()
            client_id = f"L2F-{10001 + len(people)}"
            people.append(
                {
                    "client_id": client_id,
                    "mcp": mcp,
                    "mun_number": mun_number,
                    "email": email,
                    "household_size": household_size,
                    "visits": [{"on": day.isoformat(), "food_bank": food_bank} for day, food_bank in visits],
                }
            )
            self._write(people)
        return client_id

    def visits_of(self, client_id: str) -> list[tuple[date, str]]:
        """Every visit on their record, oldest first: what a volunteer sees in Link2Feed."""
        with self._lock:
            visits = self._person(self._read(), client_id)["visits"]
        return sorted((date.fromisoformat(visit["on"]), visit["food_bank"]) for visit in visits)

    def start_empty(self) -> None:
        """Nobody signed up yet: the demo starts from here each time it runs."""
        with self._lock:
            self._write([])

    # ---------- the file ----------

    def _read(self) -> list[dict]:
        if self.file is None:
            return self._people
        try:
            return json.loads(self.file.read_text(encoding="utf-8"))["people"]
        except FileNotFoundError:
            return []

    def _write(self, people: list[dict]) -> None:
        if self.file is None:
            self._people = people
            return
        # Written next to it, then swapped in: a crash halfway never leaves half a file.
        partly = self.file.with_suffix(".tmp")
        partly.write_text(json.dumps({"people": people}, indent=2), encoding="utf-8")
        os.replace(partly, self.file)

    @staticmethod
    def _person(people: list[dict], client_id: str) -> dict:
        person = next((p for p in people if p["client_id"] == client_id), None)
        if person is None:
            # Our system only uses numbers Link2Feed itself gave a moment ago.
            raise LookupError(f"Link2Feed has no client {client_id}")
        return person


def get_link2feed() -> Link2Feed:
    """The Link2Feed our routes talk to. A function, so a test can swap in its own.

    For now always the pretend one. The real one goes here when the key comes.
    """
    return PretendLink2Feed(Path(config.pretend_link2feed_file))


Link2FeedAnswers = Annotated[Link2Feed, Depends(get_link2feed)]
