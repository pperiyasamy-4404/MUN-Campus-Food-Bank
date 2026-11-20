"""The counter addresses, used the way the counter pages use them.

The rules are tested in test_counter.py. These check the answers the pages
get, that only staff can use the counter, and that nothing about the student
comes back (P4).
"""

from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.link2feed import CAMPUS_FOOD_BANK
from app.models import AuditLog, Category, Item, Slot, Staff, Student, Variety
from app.security.keyed_hash import id_hash
from app.services import booking as booking_rules
from app.services import packing
from app.services.booking import Choice
from app.services.link2feed_check import COUNTER_NO_MATCH, HAND_OVER_NO_MATCH
from app.services.pickup_days import make_pickup_day
from tests.helpers import ID_NUMBER, MONDAY, OTHER_ID_NUMBER, add, log_in, make_staff, make_student, mcp_of, sign_up, stop_the_clock_at

OPEN = datetime(2026, 11, 8, 21, 0, tzinfo=UTC)  # Sunday 5:30 pm
MORNING = datetime(2026, 11, 9, 13, 0, tzinfo=UTC)  # Monday 9:30 am
PACKING = datetime(2026, 11, 9, 16, 0, tzinfo=UTC)  # Monday 12:30 pm
COUNTER = datetime(2026, 11, 9, 19, 10, tzinfo=UTC)  # Monday 3:40 pm


@pytest.fixture
def setup(client, db_with_sample_week, link2feed):
    """Monday, with a packed bag (quick oats) for the student whose card is ID_NUMBER,
    bread as an extra, and Sam logged in at the counter. Both test students are
    signed up in the pretend Link2Feed."""
    db = db_with_sample_week
    sign_up(link2feed, ID_NUMBER)
    sign_up(link2feed, OTHER_ID_NUMBER)
    day = make_pickup_day(db, MONDAY)
    pantry = add(db, Category(name="Pantry"))
    oats = add(db, Item(name="Oats", category_id=pantry.id))
    bread = add(db, Item(name="Bread", category_id=pantry.id, is_extra=True))
    food = {
        "quick oats": add(db, Variety(item_id=oats.id, name="Quick oats", stock=5)),
        "white bread": add(db, Variety(item_id=bread.id, name="White bread", stock=3)),
    }
    student = add(db, Student(id_hash=id_hash(ID_NUMBER), created_by_staff_id=make_staff(db).id))
    first = db.scalars(select(Slot).where(Slot.pickup_day_id == day.id).order_by(Slot.starts_at)).first()
    booking_rules.hold_slot(db, student, first.id, OPEN)
    bag = booking_rules.book(db, student, [Choice(food["quick oats"].id)], [], OPEN)
    packing.pack(db, bag.id, [], [], [], make_staff(db, "Lee"), PACKING)
    log_in(client, db, make_staff(db, "Sam"), COUNTER)
    stop_the_clock_at(COUNTER)
    return {"bag": bag, "student": student, "food": food}


@pytest.mark.parametrize(
    "method, address",
    [
        ("GET", "/api/counter"),
        ("POST", "/api/counter/find"),
        ("POST", "/api/counter/find-by-card"),
        ("POST", "/api/counter/pickups"),
        ("POST", "/api/walk-ins/check"),
        ("POST", "/api/walk-ins"),
    ],
)
def test_only_staff_use_the_counter(client, db_with_sample_week, method, address):
    db = db_with_sample_week
    stop_the_clock_at(COUNTER)
    assert client.request(method, address, json={}).status_code == 401
    log_in(client, db, make_student(db), COUNTER)
    assert client.request(method, address, json={}).status_code == 401


def test_the_counter_page_lists_the_shelf(client, setup):
    page = client.get("/api/counter").json()

    assert (page["pickup_date"], page["is_open"], page["why_not"]) == ("2026-11-09", True, None)
    assert (page["walk_ins_open"], page["walk_ins_why_not"]) == (True, None)
    assert page["limits"] == {"item_limit": 13, "max_per_item": 1}
    # Extras aren't listed: nothing at the counter picks them since walk-ins stopped (19 Nov).
    assert [line["variety"] for line in page["food"]] == ["Quick oats"]
    assert "extras" not in page


def test_the_counter_page_says_when_it_opens(client, setup):
    stop_the_clock_at(MORNING)

    page = client.get("/api/counter").json()

    assert (page["is_open"], page["why_not"]) == (False, "The counter opens when booking closes, at 12:00 p.m.")
    assert (page["walk_ins_open"], page["walk_ins_why_not"]) == (False, page["why_not"])


def test_the_counter_page_says_when_walk_ins_are_served(client, setup):
    """Bags are handed over from 12 pm, walk-ins only during pickup hours (W3)."""
    stop_the_clock_at(PACKING)

    page = client.get("/api/counter").json()

    assert (page["is_open"], page["walk_ins_open"]) == (True, False)
    assert page["walk_ins_why_not"] == "Walk-ins are served from 3:30 p.m. to 5:30 p.m., during pickup hours."


def test_handing_over_a_bag_from_start_to_end(client, setup):
    code = setup["bag"].code

    found = client.post("/api/counter/find", json={"code": code.lower()}).json()
    assert (found["code"], found["status"], found["why_not"], found["short"]) == (code, "packed", None, 0)
    assert found["packed_by"] == "Lee"
    assert [(thing["variety"], thing["quantity"]) for thing in found["contents"]] == [("Quick oats", 1)]

    response = client.post(
        "/api/counter/pickups",
        json={"code": code, "id_number": ID_NUMBER, "mcp": mcp_of(ID_NUMBER), "extras": [setup["food"]["white bread"].id]},
    )
    assert response.status_code == 201
    assert response.json() == {"code": code, "picked_up_at": "2026-11-09T15:40:00-03:30", "next_pickup_on": "2026-12-10"}

    again = client.post("/api/counter/find", json={"code": code}).json()
    assert (again["status"], again["picked_up_by"]) == ("picked_up", "Sam")
    assert again["given_at_counter"] == [{"variety": "White bread", "item": "Bread", "quantity": 1, "is_extra": True}]
    assert again["why_not"] == f"Bag {code} was picked up already, at 3:40 p.m."


def test_a_card_that_does_not_match_is_refused(client, setup):
    response = client.post(
        "/api/counter/pickups", json={"code": setup["bag"].code, "id_number": OTHER_ID_NUMBER, "mcp": mcp_of(OTHER_ID_NUMBER)}
    )

    assert response.status_code == 400
    assert response.json()["detail"].startswith("That card doesn't match bag")
    assert OTHER_ID_NUMBER not in response.text


# ---------- Link2Feed at the hand-over (L12, L13) ----------


def hand_over(client, setup, code=None, id_number=ID_NUMBER, mcp=None):
    body = {"code": code or setup["bag"].code, "id_number": id_number, "mcp": mcp or mcp_of(id_number)}
    return client.post("/api/counter/pickups", json=body)


def visits(link2feed, id_number):
    return link2feed.visits_of(link2feed.find_by_mcp(mcp_of(id_number)).client_id)


def test_handing_over_saves_the_visit_in_link2feed(client, setup, link2feed):
    """L13: volunteers stop typing each pickup into Link2Feed by hand."""
    assert hand_over(client, setup).status_code == 201

    assert visits(link2feed, ID_NUMBER) == [(MONDAY, CAMPUS_FOOD_BANK)]


def test_an_mcp_that_isnt_theirs_stops_the_hand_over(client, setup, link2feed):
    """L12: the MCP's Link2Feed record must have the number on their MUN card. Nothing is saved, here or there."""
    response = hand_over(client, setup, mcp=mcp_of(OTHER_ID_NUMBER))

    assert response.status_code == 400
    # Checked when they booked, so most likely a typo: no "register them first" (20 Nov).
    assert response.json() == {"detail": HAND_OVER_NO_MATCH}
    assert "register" not in HAND_OVER_NO_MATCH
    assert client.post("/api/counter/find", json={"code": setup["bag"].code}).json()["status"] == "packed"
    assert visits(link2feed, ID_NUMBER) == visits(link2feed, OTHER_ID_NUMBER) == []


def test_an_mcp_nobody_has_stops_it_too(client, setup):
    response = hand_over(client, setup, mcp="999999999999")

    assert response.json() == {"detail": HAND_OVER_NO_MATCH}


def test_the_mcp_is_needed(client, setup):
    response = client.post("/api/counter/pickups", json={"code": setup["bag"].code, "id_number": ID_NUMBER})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "mcp"]


def test_a_bag_not_handed_over_saves_no_visit(client, setup, link2feed):
    """Refused for our own reasons (here, a code with no bag): Link2Feed hears nothing."""
    response = hand_over(client, setup, code="ZZZ")

    assert response.status_code == 404
    assert visits(link2feed, ID_NUMBER) == []


def test_a_mistyped_card_number_answers_422(client, setup):
    response = client.post("/api/walk-ins/check", json={"id_number": "12345", "mcp": mcp_of(ID_NUMBER)})

    assert response.status_code == 422
    assert response.json()["detail"] == [
        {"loc": ["body", "id_number"], "msg": "Enter the 9-digit number from your MUN card.", "type": "id_number"}
    ]


def test_a_walk_in_from_start_to_end(client, setup):
    checked = walk_in_check(client, OTHER_ID_NUMBER).json()
    assert checked == {
        "can_serve": True,
        "why_not": None,
        "new_account": True,
        "cancels": None,
        "booking_paused": None,
        "next_pickup_on": "2026-12-10",
    }

    # No food list: they choose from the shelf in person (19 Nov).
    response = walk_in(client, OTHER_ID_NUMBER)

    assert response.status_code == 201
    done = response.json()
    assert (done["new_account"], done["cancelled"]) == (True, None)
    assert done["next_pickup_on"] == "2026-12-10"
    again = walk_in_check(client, OTHER_ID_NUMBER).json()
    assert (again["can_serve"], again["why_not"]) == (False, "Not eligible yet. Their next pickup can be on Thursday, December 10.")


def test_a_student_with_a_bag_today_is_sent_to_their_bag(client, setup):
    checked = walk_in_check(client, ID_NUMBER).json()

    assert checked["can_serve"] is False
    assert checked["why_not"] == f"They have a booking today: bag {setup['bag'].code}, at 3:30 p.m. Please hand over that bag instead."
    assert checked["next_pickup_on"] is None  # only said when they can be served


def test_counter_answers_show_nothing_about_the_student(client, setup):
    """P4: the code and the food, never the hash or the account."""
    answers = [
        client.get("/api/counter").text,
        client.post("/api/counter/find", json={"code": setup["bag"].code}).text,
        walk_in_check(client, ID_NUMBER).text,
        client.post("/api/counter/pickups", json={"code": setup["bag"].code, "id_number": ID_NUMBER, "mcp": mcp_of(ID_NUMBER)}).text,
    ]

    for answer in answers:
        assert setup["student"].id_hash not in answer
        assert "student" not in answer


# ---------- no code: find the bag by the MUN card (decided 12 Nov) ----------


def test_a_bag_can_be_found_by_the_mun_card(client, setup):
    """The phone is dead and the student doesn't remember the code."""
    response = client.post("/api/counter/find-by-card", json={"id_number": ID_NUMBER})

    assert response.status_code == 200
    assert response.json()["code"] == setup["bag"].code
    # Handing over still checks the card, as with a code.
    handed = client.post("/api/counter/pickups", json={"code": setup["bag"].code, "id_number": ID_NUMBER, "mcp": mcp_of(ID_NUMBER)})
    assert handed.status_code == 201


def test_a_card_with_no_booking_today(client, setup):
    response = client.post("/api/counter/find-by-card", json={"id_number": OTHER_ID_NUMBER})

    assert response.status_code == 404
    assert response.json()["detail"] == (
        "There's no booking today for that card. Check the number, or serve them as a walk-in."
    )


def test_looking_up_a_card_leaves_a_trace_without_saying_whose(client, setup, db):
    """X3b (review, 14 Nov): any volunteer can type any card number and learn whether it
    has an account and when it can next pick up. A line in the activity log, with who
    looked but not whose card, makes that visible without storing who was looked up."""
    walk_in_check(client, OTHER_ID_NUMBER)
    client.post("/api/counter/find-by-card", json={"id_number": OTHER_ID_NUMBER})  # no bag: still a look-up

    sam = db.scalar(select(Staff).where(Staff.username == "Sam"))
    rows = db.execute(
        select(AuditLog.action, AuditLog.staff_id, AuditLog.student_id, AuditLog.booking_id)
        .where(AuditLog.action.in_(["checked_walk_in", "found_bag_by_card"]))
        .order_by(AuditLog.id)
    ).all()
    assert [tuple(row) for row in rows] == [
        ("checked_walk_in", sam.id, None, None),
        ("found_bag_by_card", sam.id, None, None),
    ]


def test_a_card_number_must_look_like_one(client, setup):
    response = client.post("/api/counter/find-by-card", json={"id_number": "12"})

    assert response.status_code == 422
    [problem] = response.json()["detail"]
    assert problem["loc"] == ["body", "id_number"]


def test_finding_by_card_waits_for_the_counter_to_open(client, setup):
    stop_the_clock_at(MORNING)

    response = client.post("/api/counter/find-by-card", json={"id_number": ID_NUMBER})

    assert response.status_code == 400


# ---------- walk-ins with Link2Feed (L15, 19 Nov) ----------


def walk_in_check(client, id_number, mcp=None):
    return client.post("/api/walk-ins/check", json={"id_number": id_number, "mcp": mcp or mcp_of(id_number)})


def walk_in(client, id_number, mcp=None):
    return client.post("/api/walk-ins", json={"id_number": id_number, "mcp": mcp or mcp_of(id_number)})


def test_a_walk_in_is_saved_in_link2feed(client, setup, link2feed):
    """L13, L15: no typing the visit into Link2Feed by hand."""
    assert walk_in(client, OTHER_ID_NUMBER).status_code == 201

    assert visits(link2feed, OTHER_ID_NUMBER) == [(MONDAY, CAMPUS_FOOD_BANK)]


def test_a_visit_at_another_food_bank_counts_for_a_walk_in(client, setup, link2feed):
    """Food downtown on 1 November: with a 30-day gap, not before Thursday, December 3 (L11, L15)."""
    link2feed.save_visit(link2feed.find_by_mcp(mcp_of(OTHER_ID_NUMBER)).client_id, MONDAY.replace(day=1))

    checked = walk_in_check(client, OTHER_ID_NUMBER).json()
    recorded = walk_in(client, OTHER_ID_NUMBER)

    assert (checked["can_serve"], checked["why_not"]) == (False, "Not eligible yet. Their next pickup can be on Thursday, December 3.")
    assert recorded.status_code == 400
    assert visits(link2feed, OTHER_ID_NUMBER) == [(MONDAY.replace(day=1), CAMPUS_FOOD_BANK)]


def test_a_walk_in_whose_mcp_isnt_theirs_is_refused(client, setup, link2feed):
    """L15: the same check as a hand-over. Nothing is recorded, here or in Link2Feed."""
    checked = walk_in_check(client, OTHER_ID_NUMBER, mcp=mcp_of(ID_NUMBER))
    recorded = walk_in(client, OTHER_ID_NUMBER, mcp=mcp_of(ID_NUMBER))

    for response in (checked, recorded):
        assert (response.status_code, response.json()) == (400, {"detail": COUNTER_NO_MATCH})
    assert visits(link2feed, ID_NUMBER) == visits(link2feed, OTHER_ID_NUMBER) == []


def test_someone_not_in_link2feed_signs_up_there_first(client, setup):
    """L4: a first-timer signs up in Link2Feed at the counter, not here."""
    response = walk_in_check(client, "202355555")

    assert response.json() == {"detail": COUNTER_NO_MATCH}
    assert "register them first" in COUNTER_NO_MATCH
    assert "Link2Feed" not in COUNTER_NO_MATCH  # never named on the website (19 Nov)


def test_no_old_system_question_any_more(client, setup):
    """Link2Feed is the old system: a card new here is served without the question."""
    checked = walk_in_check(client, OTHER_ID_NUMBER)

    assert checked.status_code == 200
    assert checked.json()["new_account"] is True
