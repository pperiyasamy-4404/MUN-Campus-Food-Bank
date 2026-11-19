"""A demo of the whole system, with made-up students, on a busy pickup afternoon.

Run from backend/:

    .venv\\Scripts\\python -m app.demo

then open http://localhost:8000 and log in with one of the accounts it prints.

What it does:
1. Empties the TEST database and builds the tables again. The tests empty that
   database every run anyway, so nothing real is ever lost. The working
   database is never touched.
2. Fills it with the sample food and settings, and a few made-up students.
3. Sets the server's clock to the next Thursday at 4:00 pm, St. John's time,
   and lets it run on from there. At that moment packing, the counter and
   walk-ins are all open, so every page has something on it.
4. Serves the website (frontend/dist) and the server together on port 8000.

The story it sets up (16 Nov: everything the pages can show, for a demo video):
- Staff: Admin (coordinator, Admin123) and Staff (volunteer, Staff123). Jordan has a
  setup code and no password yet; Riley left and is switched off.
- Every student's password is Student123.
- Last Monday is over: three picked up, 202300006 didn't come (fixable on Fix a pickup).
- Today, Thursday 4 pm, ten bags from 3:30: two picked up, four packed (one short, with
  no sunflower oil; one with rice noodles swapped for its backup), and four to pack
  (the 3:50 one is late and flagged, and Admin is packing one). A first-time walk-in
  came at 3:40.
- Stock: some checked this morning, kidney beans out of stock, chickpeas booked out,
  sunflower oil and rice noodles to check, rice crisps hidden.
- Next Monday: booking opened early, three students booked, 202300005 can book.
- Missed pickups (18 Nov): 202300006 has 2 this year, so the booking page warns that one
  more pauses online booking. 202300020 has 3, so online booking is paused: a volunteer
  can turn it back on from the Walk-in page.
  The next Thursday opens on Tuesday. The Christmas break is closed ahead.
- Weekly totals: six made-up past weeks, so the page has numbers (demo only).
- Link2Feed (19 Nov): every student is in a pretend Link2Feed, with the MCP the last
  3 digits of their ID number, 4 times. Booking asks for it first (L10). 202300021 had
  food at another food bank 10 days ago, so Link2Feed's visit says too soon (L11).
  202300022 to 202300025 are in Link2Feed only, never here yet: first walk-ins, or a
  first password by email (L7), which lands in the demo's pretend inbox.

Nothing runs the jobs script here, so the 6 pm no-show stays undone unless you
run it yourself. Stop the demo with Ctrl+C. Run it again for a fresh start.
"""

import os
import sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

from app.config import BACKEND_DIR, config

if config.test_database_url == config.database_url:
    sys.exit("TEST_DATABASE_URL must point to a different database than DATABASE_URL, or the demo would empty it.")
# Before app.db is imported, so every session the demo and the server open uses the test database.
config.database_url = config.test_database_url
# The demo is plain http on this computer. Browsers allow that for localhost even
# with secure cookies, but this keeps the login working on 127.0.0.1 too.
config.cookie_secure = False
# The demo's own pretend Link2Feed, made fresh each run (fill_link2feed below).
config.pretend_link2feed_file = str(BACKEND_DIR / "pretend_link2feed_demo.json")
# And its own pretend inbox, emptied each run, for the password emails (L7).
config.pretend_inbox_file = str(BACKEND_DIR / "pretend_inbox_demo.json")

from alembic import command  # noqa: E402
from alembic.config import Config as AlembicConfig  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402
from sqlalchemy import create_engine, select, text  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.deps import get_now  # noqa: E402
from app.link2feed import CAMPUS_FOOD_BANK, PretendLink2Feed  # noqa: E402
from app.mail import PretendMailer  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Item, MissedPickup, PickupDay, Slot, Student, Variety, WeeklyItemTotal, WeeklyTotal  # noqa: E402
from app.sample_data import add_sample_data  # noqa: E402
from app.services import accounts, counter, day_changes, no_shows, packing, stock  # noqa: E402
from app.services import booking as booking_rules  # noqa: E402
from app.services.booking import Choice  # noqa: E402
from app.services.packing import Missing  # noqa: E402
from app.services.pickup_days import NEWFOUNDLAND, make_days_ahead, make_pickup_day  # noqa: E402

STAFF_PASSWORDS = {"Admin": "Admin123", "Staff": "Staff123"}
STUDENT_PASSWORD = "Student123"
FRONTEND = BACKEND_DIR.parent / "frontend" / "dist"
THURSDAY = 4  # isoweekday


def next_thursday_4pm(now: datetime) -> datetime:
    """The coming Thursday at 4:00 pm in St. John's (today, if today is a Thursday)."""
    today = now.astimezone(NEWFOUNDLAND).date()
    thursday = today + timedelta(days=(THURSDAY - today.isoweekday()) % 7)
    return datetime.combine(thursday, time(16, 0), tzinfo=NEWFOUNDLAND)


def empty_test_database() -> None:
    """Drop every table in the test database and build them again from the migrations."""
    engine = create_engine(config.test_database_url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    alembic_config = AlembicConfig(BACKEND_DIR / "alembic.ini")
    alembic_config.set_main_option("sqlalchemy.url", config.test_database_url)
    command.upgrade(alembic_config, "head")


# Six weeks before last Monday's: made-up totals, so Weekly totals has real numbers to
# show (16 Nov, for the demo video). Demo only: the real page shows only real pickups.
PAST_WEEKS = [
    # picked up, walk-ins, no-shows, cancelled, and what went out (item, how many)
    (41, 9, 3, 6, {"Oats": 22, "Rice": 30, "Pasta": 27, "Canned beans": 25, "Cooking oil": 12, "Bread": 18}),
    (38, 11, 5, 4, {"Oats": 19, "Rice": 28, "Pasta": 24, "Canned beans": 21, "Cooking oil": 15, "Eggs": 9}),
    (45, 7, 2, 8, {"Oats": 25, "Rice": 33, "Pasta": 30, "Canned tuna": 20, "Cooking oil": 14, "Bread": 22}),
    (36, 12, 6, 3, {"Oats": 18, "Rice": 25, "Pasta": 22, "Canned beans": 19, "Coffee": 8, "Eggs": 11}),
    (43, 8, 4, 5, {"Oats": 24, "Rice": 31, "Pasta": 29, "Canned chicken": 12, "Cooking oil": 16, "Bread": 20}),
    (47, 10, 3, 7, {"Oats": 26, "Rice": 35, "Pasta": 31, "Canned beans": 27, "Jam": 13, "Eggs": 10}),
]


def fill(now: datetime) -> dict[str, str]:
    """Everything in the story above. Returns the codes of today's bags, by ID number."""
    thursday = now.astimezone(NEWFOUNDLAND).date()
    last_monday = thursday - timedelta(days=3)
    week_ago = now - timedelta(days=7)

    def at(day: date, hour: int, minute: int = 0) -> datetime:
        """A time on a day, in St. John's."""
        return datetime.combine(day, time(hour, minute), tzinfo=NEWFOUNDLAND)

    with SessionLocal.begin() as db:
        add_sample_data(db, week_ago)

        # Staff: Admin the coordinator, Staff a volunteer, Jordan still to choose a
        # password, and Riley switched off after leaving.
        issued = accounts.set_up_first_coordinator(db, "Admin", week_ago)
        admin = accounts.set_staff_password(db, "Admin", issued.code, STAFF_PASSWORDS["Admin"], None, week_ago)
        staff, issued = accounts.add_volunteer(db, "Staff", admin, week_ago)
        accounts.set_staff_password(db, "Staff", issued.code, STAFF_PASSWORDS["Staff"], None, week_ago)
        riley, issued = accounts.add_volunteer(db, "Riley", admin, week_ago)
        accounts.set_staff_password(db, "Riley", issued.code, "Riley-pass-123", None, week_ago)
        accounts.switch_off_volunteer(db, riley, admin, now - timedelta(days=2))
        accounts.add_volunteer(db, "Jordan", admin, now - timedelta(hours=20))

        variety = {v.name: v.id for v in db.scalars(select(Variety))}

        def student(id_number: str) -> Student:
            """A student whose ID card Staff checked a week ago (R1)."""
            issued = accounts.give_student_setup_code(db, id_number, staff, week_ago)
            return accounts.set_student_password(db, id_number, issued.code, STUDENT_PASSWORD, None, week_ago)

        def book(who: Student, day, food: list[str], substitutes: tuple[str, ...] = (), when: datetime | None = None):
            """Book the first free slot, 5 minutes after booking opened."""
            free = db.scalars(
                select(Slot).where(Slot.pickup_day_id == day.id, Slot.booked_count == 0).order_by(Slot.starts_at)
            ).first()
            when = when or day.booking_opens_at + timedelta(minutes=5)
            booking_rules.hold_slot(db, who, free.id, when)
            return booking_rules.book(db, who, [Choice(variety[n]) for n in food], [variety[n] for n in substitutes], when)

        def pack(bag, by, when, missing: tuple[str, ...] = ()):
            """Pack a bag, with any food not on the shelf, using the backups the plan picks."""
            gone = [Missing(variety[name]) for name in missing]
            plan = packing.plan(db, bag.id, gone, [], when)
            packing.pack(db, bag.id, gone, [], plan.refill.used, by, when)

        # Last Monday, over: three picked up, one didn't come (it can be fixed on Fix a pickup).
        monday = make_pickup_day(db, last_monday)
        came = book(student("202300004"), monday, ["Smooth peanut butter", "Brown rice"])
        stayed_away = book(student("202300006"), monday, ["Corn flakes"])
        others = [
            book(student("202300018"), monday, ["Quick oats", "Spaghetti", "Green peas"]),
            book(student("202300019"), monday, ["White rice", "Black beans", "Strawberry jam"]),
        ]
        for bag in (came, stayed_away, *others):
            pack(bag, staff, monday.booking_closes_at + timedelta(minutes=10))
        for minutes, (bag, id_number) in enumerate([(came, "202300004"), (others[0], "202300018"), (others[1], "202300019")]):
            counter.hand_over(db, bag.code, id_number, [], [], staff, monday.pickup_starts_at + timedelta(minutes=5 + 20 * minutes))
        no_shows.mark_no_show(db, stayed_away.id, monday.no_show_at)

        # Missed pickups from before, kept as dates only, like misses whose booking
        # details are already deleted (18 Nov). 202300006: one more, 13 weeks before last
        # Monday's, so 2. 202300020: 3 Thursdays this year, so online booking is paused.
        db.add(MissedPickup(student_id=stayed_away.student_id, missed_on=last_monday - timedelta(days=95)))
        paused = student("202300020")
        for weeks_ago in (36, 17, 6):
            db.add(MissedPickup(student_id=paused.id, missed_on=thursday - timedelta(weeks=weeks_ago)))

        # Today, Thursday at 4 pm: ten bags, one 10-minute time each from 3:30.
        today = make_pickup_day(db, thursday)
        early = book(student("202300007"), today, ["Bran flakes", "White rice", "Kidney beans", "Tomato and basil"])
        early2 = book(
            student("202300008"),
            today,
            ["Toasted oat rings", "Spaghetti", "Diced tomatoes", "Instant coffee", "Whole wheat bread"],
        )
        late = book(student("202300009"), today, ["Strawberry jam", "Ramen cups (vegetable)", "Whole kernel corn", "Sunflower oil"])
        ready = book(
            student("202300001"),
            today,
            ["Quick oats", "Spaghetti", "Chunk chicken", "Corn flakes", "White bread"],
            ("White rice",),
        )
        short = book(student("202300002"), today, ["Steel-cut oats", "Sunflower oil", "Tuna in water"])
        to_pack = book(student("202300003"), today, ["Gluten-free pasta", "Vegetable oil", "Dozen eggs"], ("White rice",))
        packed = book(student("202300010"), today, ["Raspberry jam", "Brown rice", "Green peas", "Tuna in water"], ("Black beans",))
        swapped = book(
            student("202300011"),
            today,
            ["Rice noodles", "Corn flakes", "Beans in tomato sauce", "Chickpeas (canned)"],
            ("White rice",),
        )
        being_packed = book(student("202300012"), today, ["Quick oats", "Smooth peanut butter", "Black beans"])
        book(student("202300013"), today, ["Chunk chicken", "Gluten-free cereal", "Diced tomatoes", "Potato chips"])

        # Packing since booking closed at noon.
        for minutes, bag in enumerate([early, early2, ready, packed]):
            pack(bag, staff, at(thursday, 12, 15 + 5 * minutes))
        # No sunflower oil on the shelf: this bag goes one short, and the 3:50 bag, still to
        # pack, gets the "ran out" flag. Rice noodles gone too: White rice, the backup, goes in.
        pack(short, staff, at(thursday, 12, 40), missing=("Sunflower oil",))
        pack(swapped, admin, at(thursday, 12, 50), missing=("Rice noodles",))
        packing.start_packing(db, being_packed.id, admin, now - timedelta(minutes=4))
        # Handed over already.
        counter.hand_over(db, early.code, "202300007", [], [], staff, at(thursday, 15, 34))
        counter.hand_over(db, early2.code, "202300008", [], [], admin, at(thursday, 15, 46))

        # A first-time walk-in at 3:40, with no pickup in the old system. They chose
        # from the shelf in person: what they took isn't recorded (19 Nov).
        counter.record_walk_in(db, "202300014", False, staff, at(thursday, 15, 40))

        # The shelf check before booking opens: some counted, some just marked.
        for name in ("Quick oats", "Corn flakes", "Spaghetti", "White rice"):
            stock.no_number(db, variety[name], False, staff, at(thursday, 11, 0))
        stock.no_number(db, variety["Bran flakes"], True, staff, at(thursday, 11, 5))
        stock.count_shelf(db, variety["Instant coffee"], 9, staff, at(thursday, 11, 10))
        stock.count_shelf(db, variety["Kidney beans"], 0, staff, at(thursday, 11, 15))
        # No longer donated: hidden from students, kept for old records.
        stock.show(db, variety["Rice crisps"], False)

        # The coming week, as the jobs script would make it, with Monday's booking opened
        # early (S9), and three students already booked for it.
        next_monday = thursday + timedelta(days=4)
        make_days_ahead(db, now)
        opened = now - timedelta(minutes=30)
        day_changes.move_booking_times(db, next_monday, opened, at(next_monday, 12), admin, opened)
        monday_next = db.scalar(select(PickupDay).where(PickupDay.pickup_date == next_monday))
        for id_number, food in [
            ("202300015", ["Corn flakes", "Spaghetti", "Green peas"]),
            ("202300016", ["Quick oats", "White rice", "Diced tomatoes", "Strawberry jam"]),
            ("202300017", ["Bran flakes", "Vegetable oil"]),
        ]:
            book(student(id_number), monday_next, food, when=now - timedelta(minutes=20))
        student("202300005")  # no booking yet: can book Monday
        student("202300021")  # had food at another food bank 10 days ago: Link2Feed says too soon (L11)

        # The Christmas break, closed ahead of time (S7).
        christmas = date(thursday.year, 12, 21)
        if christmas <= thursday + timedelta(days=7):
            christmas = thursday + timedelta(days=28)
        for ahead in range(4):
            on = christmas + timedelta(days=ahead)
            if on.isoweekday() in (1, 4):
                day_changes.close_day(db, on, "Christmas break", admin, now - timedelta(days=1))

        # Past weeks' totals (see PAST_WEEKS).
        items = {item.name: item.id for item in db.scalars(select(Item))}
        for weeks_back, (picked_up, walk_ins, no_show_count, cancelled, given) in enumerate(PAST_WEEKS, start=1):
            week = last_monday - timedelta(days=7 * weeks_back)
            db.add(WeeklyTotal(week_starts_on=week, picked_up=picked_up, walk_ins=walk_ins, no_shows=no_show_count, cancelled=cancelled))
            db.flush()
            for name, how_many in given.items():
                db.add(WeeklyItemTotal(week_starts_on=week, item_id=items[name], given_out=how_many))

        return {
            "202300001": ready.code,
            "202300002": short.code,
            "202300003": to_pack.code,
            "202300009": late.code,
        }


# Every demo student is in the pretend Link2Feed (19 Nov), with a made-up MCP: the
# last 3 digits of their ID number, 4 times. 202300005's is 005005005005.
DEMO_STUDENTS = [f"2023000{n:02d}" for n in range(1, 22)]
# Signed up in Link2Feed at the counter, never here yet: first walk-ins (L4, L15), or a
# first password by email (L7). The browser tests use one each.
LINK2FEED_ONLY = ["202300022", "202300023", "202300024", "202300025"]
ANOTHER_FOOD_BANK = "Another food bank (made up)"


def demo_mcp(id_number: str) -> str:
    return id_number[-3:] * 4


def fill_link2feed(now: datetime) -> None:
    """The pretend Link2Feed: every demo student signed up, with the visits it would know about.

    The pickups in the story above (last Monday's, today's, the walk-in), as our system
    will save them at the counter, and one at another food bank, for 202300021.
    """
    thursday = now.astimezone(NEWFOUNDLAND).date()
    last_monday = thursday - timedelta(days=3)
    ours = {
        "202300004": last_monday,
        "202300018": last_monday,
        "202300019": last_monday,
        "202300007": thursday,
        "202300008": thursday,
        "202300014": thursday,
    }
    elsewhere = {"202300021": thursday - timedelta(days=10)}
    link2feed = PretendLink2Feed(Path(config.pretend_link2feed_file))
    link2feed.start_empty()
    for id_number in DEMO_STUDENTS + LINK2FEED_ONLY:
        visits = [(ours[id_number], CAMPUS_FOOD_BANK)] if id_number in ours else []
        visits += [(elsewhere[id_number], ANOTHER_FOOD_BANK)] if id_number in elsewhere else []
        link2feed.add_person(demo_mcp(id_number), id_number, f"student{id_number[-3:]}@example.com", visits=tuple(visits))


def serve_the_website() -> None:
    """Send the built React pages for every address that isn't /api, like the dev server does."""
    if not (FRONTEND / "index.html").is_file():
        print("No built website in frontend/dist. Run 'npm run build' in frontend/, or 'npm run dev' and use port 5173.")
        return

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(status_code=404)
        file = (FRONTEND / path).resolve()
        if path and file.is_file() and FRONTEND in file.parents:
            return FileResponse(file)
        # /book, /packing and the rest are React pages: index.html shows the right one.
        return FileResponse(FRONTEND / "index.html")


def main() -> None:
    # Another port with DEMO_PORT=8002, say: the browser tests (frontend/e2e) use one of
    # their own, so they never meet a server already running on 8000.
    port = int(os.environ.get("DEMO_PORT", "8000"))
    sys.stdout.reconfigure(line_buffering=True)  # show each line at once, even when the output goes to a file
    start = next_thursday_4pm(datetime.now(UTC))
    shift = start - datetime.now(UTC)

    def demo_now() -> datetime:
        return datetime.now(UTC) + shift

    print("Emptying the test database and filling it with the demo...")
    empty_test_database()
    codes = fill(demo_now())
    fill_link2feed(demo_now())
    PretendMailer(Path(config.pretend_inbox_file)).start_empty()
    # The password emails link back to this demo (L7).
    config.site_url = f"http://localhost:{port}"

    app.dependency_overrides[get_now] = demo_now
    serve_the_website()

    print()
    print(f"The demo clock says {start:%A %d %B}, 4:00 pm in St. John's, and runs on from there.")
    print("  Admin       coordinator, password Admin123")
    print("  Staff       volunteer, password Staff123")
    print(f"Every student's password: {STUDENT_PASSWORD}")
    print(f"  202300001   bag packed, ready to hand over (code {codes['202300001']})")
    print(f"  202300002   bag packed one item short: they choose from the shelf (code {codes['202300002']})")
    print(f"  202300003   bag still to pack (code {codes['202300003']})")
    print(f"  202300009   bag still to pack, late, with food that ran out (code {codes['202300009']})")
    print("  202300005   can book next Monday")
    print("  202300004   picked up last Monday, so can't book (or walk in) for 30 days")
    print("  202300022   signed up in Link2Feed, never here: a first walk-in (also 023 to 025)")
    print("  202300021   had food at another food bank 10 days ago: Link2Feed says too soon")
    print("To book, each student's MCP (pretend Link2Feed): the last 3 digits of their ID, 4 times.")
    print(f"  202300005   MCP {demo_mcp('202300005')}")
    print("A first password by email: Log in > Get a password link, with 202300022 to 025 (no password yet).")
    print(f"  The email arrives in the pretend inbox: http://localhost:{port}/pretend-inbox")
    print()
    print(f"Open http://localhost:{port}   (Ctrl+C stops it)")

    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
