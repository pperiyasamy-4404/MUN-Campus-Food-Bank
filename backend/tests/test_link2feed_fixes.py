"""Fixing a pickup after the day, with Link2Feed (rule L14).

A bag fixed to picked up has no MCP to hand, so its visit waits, and is saved in
Link2Feed the next time the student types their MCP. Until then it can be fixed
back. A bag handed over with both cards checked is in Link2Feed, and can't.
"""

from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.deps import get_link2feed_allows
from app.link2feed import CAMPUS_FOOD_BANK
from app.main import app
from app.models import Booking, Category, Item, Slot, Student, Variety
from app.security.keyed_hash import id_hash
from app.services import booking as booking_rules
from app.services import no_shows, packing
from app.services.booking import Choice
from app.services.pickup_days import make_pickup_day
from tests.helpers import ID_NUMBER, MONDAY, OTHER_ID_NUMBER, THURSDAY, add, log_in, make_staff, mcp_of, sign_up, stop_the_clock_at

OPEN = datetime(2026, 11, 8, 21, 0, tzinfo=UTC)  # Sunday 5:30 pm
PACKING = datetime(2026, 11, 9, 16, 0, tzinfo=UTC)  # Monday 12:30 pm
COUNTER = datetime(2026, 11, 9, 19, 10, tzinfo=UTC)  # Monday 3:40 pm
NO_SHOW = datetime(2026, 11, 9, 21, 30, tzinfo=UTC)  # Monday 6:00 pm
AFTER = datetime(2026, 11, 9, 21, 45, tzinfo=UTC)  # Monday 6:15 pm
THURSDAY_COUNTER = datetime(2026, 11, 12, 19, 10, tzinfo=UTC)  # Thursday 3:40 pm


@pytest.fixture
def setup(client, db_with_sample_week, link2feed):
    """Monday is over. ID_NUMBER's bag was handed over at the counter with both cards;
    OTHER_ID_NUMBER's is a no-show. Both are signed up in Link2Feed. Lee is logged in."""
    db = db_with_sample_week
    monday = make_pickup_day(db, MONDAY)
    make_pickup_day(db, THURSDAY)
    pantry = add(db, Category(name="Pantry"))
    oats = add(db, Variety(item_id=add(db, Item(name="Oats", category_id=pantry.id)).id, name="Quick oats", stock=5))
    sam = make_staff(db, "Sam")
    bags = {}
    for card in [ID_NUMBER, OTHER_ID_NUMBER]:
        sign_up(link2feed, card)
        student = add(db, Student(id_hash=id_hash(card), created_by_staff_id=sam.id))
        free = db.scalars(select(Slot).where(Slot.pickup_day_id == monday.id, Slot.booked_count == 0).order_by(Slot.starts_at)).first()
        booking_rules.hold_slot(db, student, free.id, OPEN)
        bags[card] = booking_rules.book(db, student, [Choice(oats.id)], [], OPEN)
        packing.pack(db, bags[card].id, [], [], [], sam, PACKING)
    log_in(client, db, sam, COUNTER)
    stop_the_clock_at(COUNTER)
    handed = client.post("/api/counter/pickups", json={"code": bags[ID_NUMBER].code, "id_number": ID_NUMBER, "mcp": mcp_of(ID_NUMBER)})
    assert handed.status_code == 201
    no_shows.mark_no_show(db, bags[OTHER_ID_NUMBER].id, NO_SHOW)
    log_in(client, db, make_staff(db, "Lee"), AFTER)
    stop_the_clock_at(AFTER)
    return {"handed_over": bags[ID_NUMBER], "no_show": bags[OTHER_ID_NUMBER], "db": db}


def on_thursday(client, setup):
    """Thursday at the counter. A staff login lasts 12 hours, so Lee logs in again."""
    log_in(client, setup["db"], make_staff(setup["db"], "Kim"), THURSDAY_COUNTER)
    stop_the_clock_at(THURSDAY_COUNTER)


def visits(link2feed, card):
    return link2feed.visits_of(link2feed.find_by_mcp(mcp_of(card)).client_id)


def bag_on_fix_page(client, booking):
    return next(bag for bag in client.get("/api/fixes").json()["bags"] if bag["id"] == booking.id)


def test_a_hand_over_is_marked_saved_in_link2feed(client, setup, link2feed):
    assert setup["handed_over"].link2feed_visit == "saved"
    assert visits(link2feed, ID_NUMBER) == [(MONDAY, CAMPUS_FOOD_BANK)]
    assert bag_on_fix_page(client, setup["handed_over"])["link2feed"] == "saved"


def test_a_real_hand_over_cant_be_fixed_back(client, setup, link2feed):
    """L14: it's in Link2Feed, and both cards were checked, so a wrong bag is almost impossible."""
    code = setup["handed_over"].code
    said = f"Bag {code} was handed over with both cards checked, and the visit is in Link2Feed, so it can't be changed here."

    response = client.post(f"/api/fixes/{setup['handed_over'].id}/no-show")

    assert (response.status_code, response.json()) == (400, {"detail": said})
    assert bag_on_fix_page(client, setup["handed_over"])["why_not"] == said
    assert visits(link2feed, ID_NUMBER) == [(MONDAY, CAMPUS_FOOD_BANK)]


def test_a_fix_to_picked_up_waits_for_their_mcp(client, setup, link2feed):
    fixed = client.post(f"/api/fixes/{setup['no_show'].id}/picked-up").json()

    assert (fixed["status"], fixed["link2feed"], fixed["why_not"]) == ("picked_up", "waiting", None)
    assert visits(link2feed, OTHER_ID_NUMBER) == []


def test_a_waiting_visit_can_be_fixed_back(client, setup, link2feed):
    """Link2Feed hasn't heard of it yet, so nothing there needs undoing."""
    client.post(f"/api/fixes/{setup['no_show'].id}/picked-up")

    fixed = client.post(f"/api/fixes/{setup['no_show'].id}/no-show").json()

    assert (fixed["status"], fixed["link2feed"]) == ("no_show", None)
    assert visits(link2feed, OTHER_ID_NUMBER) == []


def test_the_waiting_visit_is_saved_when_they_next_book(client, setup, link2feed):
    """With its real date, Monday, and the 30 days count from it everywhere (L11)."""
    client.post(f"/api/fixes/{setup['no_show'].id}/picked-up")
    app.dependency_overrides.pop(get_link2feed_allows)
    student = setup["db"].scalar(select(Student).where(Student.id_hash == id_hash(OTHER_ID_NUMBER)))
    log_in(client, setup["db"], student, AFTER)

    checked = client.post("/api/link2feed-check", json={"mcp": mcp_of(OTHER_ID_NUMBER)})

    assert checked.status_code == 200
    assert visits(link2feed, OTHER_ID_NUMBER) == [(MONDAY, CAMPUS_FOOD_BANK)]
    assert setup["db"].get(Booking, setup["no_show"].id).link2feed_visit == "saved"
    assert checked.json()["next_pickup_allowed_on"] == "2026-12-10"


def test_once_saved_it_cant_be_fixed_back(client, setup):
    client.post(f"/api/fixes/{setup['no_show'].id}/picked-up")
    setup["db"].get(Booking, setup["no_show"].id).link2feed_visit = "saved"  # as their next MCP would
    setup["db"].flush()

    response = client.post(f"/api/fixes/{setup['no_show'].id}/no-show")

    assert response.status_code == 400


def test_the_waiting_visit_is_saved_at_the_walk_in_desk_too(client, setup, link2feed):
    """They come back on Thursday: too soon for food, but their MCP matched, so Monday goes to Link2Feed."""
    client.post(f"/api/fixes/{setup['no_show'].id}/picked-up")
    on_thursday(client, setup)

    checked = client.post("/api/walk-ins/check", json={"id_number": OTHER_ID_NUMBER, "mcp": mcp_of(OTHER_ID_NUMBER)}).json()

    assert checked["can_serve"] is False
    assert visits(link2feed, OTHER_ID_NUMBER) == [(MONDAY, CAMPUS_FOOD_BANK)]


def test_saving_it_twice_is_still_one_visit(client, setup, link2feed):
    client.post(f"/api/fixes/{setup['no_show'].id}/picked-up")
    on_thursday(client, setup)
    for _ in range(2):
        client.post("/api/walk-ins/check", json={"id_number": OTHER_ID_NUMBER, "mcp": mcp_of(OTHER_ID_NUMBER)})

    assert visits(link2feed, OTHER_ID_NUMBER) == [(MONDAY, CAMPUS_FOOD_BANK)]
