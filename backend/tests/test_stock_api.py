"""The staff stock page and its changes, used the way the browser uses them.

The counting and naming rules are in test_stock.py. These check who may use
which address, and what the page gets back.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import BookingItem, Category, Item, Tag, Variety
from tests.helpers import MONDAY, add, log_in, make_booking, make_day, make_staff, make_variety, stop_the_clock_at

NOW = datetime(2026, 11, 8, 18, 0, tzinfo=UTC)  # Sunday 2:30 pm in St. John's


@pytest.fixture
def sam(client, db):
    """Sam, a volunteer, logged in on the test's browser."""
    stop_the_clock_at(NOW)
    sam = make_staff(db, "Sam")
    log_in(client, db, sam, NOW)
    return sam


@pytest.fixture
def alex(client, db):
    """Alex, the coordinator, logged in on the test's browser."""
    stop_the_clock_at(NOW)
    alex = make_staff(db, "Alex", role="coordinator")
    log_in(client, db, alex, NOW)
    return alex


@pytest.fixture
def protein(db):
    return add(db, Category(name="Protein"))


def the_page(client):
    response = client.get("/api/stock")
    assert response.status_code == 200
    return response.json()


# ---------- the page ----------


def test_only_staff_see_the_stock_page(client, db):
    stop_the_clock_at(NOW)
    assert client.get("/api/stock").status_code == 401


def test_the_page_lists_hidden_food_and_what_is_booked(client, db, sam):
    oats = make_variety(db, stock=6)
    oats.active = False
    vegetarian = add(db, Tag(name="Vegetarian"))
    client.put(f"/api/varieties/{oats.id}/tags", json={"tag_ids": [vegetarian.id]})

    [category] = the_page(client)["categories"]
    [item] = category["items"]

    assert item["varieties"] == [
        {
            "id": oats.id,
            "name": oats.name,
            "shown": False,
            "stock": 6,
            "few_left": False,
            "booked_not_packed": 0,
            "tag_ids": [vegetarian.id],
            "counted_at": None,
            "counted_by": None,
            "ran_out_at": None,
            "found_at": None,
        }
    ]
    assert the_page(client)["tags"] == [{"id": vegetarian.id, "name": "Vegetarian"}]


def test_empty_categories_are_listed_so_food_can_be_added_to_them(client, db, sam, protein):
    assert the_page(client)["categories"] == [{"id": protein.id, "name": "Protein", "items": []}]


def test_the_page_says_when_booking_opens_and_when_the_last_pickup_ended(client, db, sam):
    make_day(db, MONDAY - timedelta(days=7))  # last Monday: done
    make_day(db, MONDAY)  # tomorrow: booking opens at 5 pm today

    page = the_page(client)

    assert page["next_booking"] == {
        "pickup_date": "2026-11-09",
        "booking_opens_at": "2026-11-08T17:00:00-03:30",
        "booking_closes_at": "2026-11-09T12:00:00-03:30",
        "booking_status": "not_open_yet",
    }
    # Last Monday's no-show time, 6 pm: after that, counts are up to date.
    assert page["last_pickup_ended_at"] == "2026-11-02T18:00:00-03:30"


# ---------- counting (any staff) ----------


def test_a_volunteer_saves_a_count(client, db, sam):
    oats = make_variety(db, stock=3)

    response = client.post(f"/api/varieties/{oats.id}/count", json={"on_shelf": 14})

    assert response.status_code == 200
    counted = response.json()
    assert counted["short_by"] == 0
    assert counted["being_packed_by"] == []
    assert counted["variety"]["stock"] == 14
    assert counted["variety"]["counted_by"] == "Sam"
    assert counted["variety"]["counted_at"] == "2026-11-08T14:30:00-03:30"


@pytest.mark.parametrize(
    "on_shelf, message",
    [
        (-1, "Enter a number from 0 to 999."),
        (1000, "Enter a number from 0 to 999."),
        # UX review B4 (15 Nov): was "Input should be a valid integer, got a number with a fractional part".
        (2.5, "Enter a whole number."),
        ("lots", "Enter a whole number."),
    ],
)
def test_a_count_must_be_a_sensible_number(client, db, sam, on_shelf, message):
    oats = make_variety(db, stock=3)

    response = client.post(f"/api/varieties/{oats.id}/count", json={"on_shelf": on_shelf})

    assert response.status_code == 422
    [problem] = response.json()["detail"]
    assert (problem["loc"], problem["msg"]) == (["body", "on_shelf"], message)


# ---------- adding food (any staff) ----------


def test_a_volunteer_adds_a_donation_of_something_new(client, db, sam, protein):
    halal = add(db, Tag(name="Halal"))

    response = client.post(
        "/api/items",
        json={
            "category_id": protein.id,
            "name": "  Canned   lentils ",
            "is_extra": False,
            "first_variety": {"name": "Red lentils", "tag_ids": [halal.id], "on_shelf": 12},
        },
    )

    assert response.status_code == 201
    [item] = the_page(client)["categories"][0]["items"]
    assert item["name"] == "Canned lentils"
    assert item["varieties"][0]["counted_by"] == "Sam"
    # Students see it straight away.
    food = client.get("/api/food").json()
    [lentils] = food["bookable"][0]["items"][0]["varieties"]
    assert (lentils["name"], lentils["stock"], lentils["tags"]) == ("Red lentils", 12, ["Halal"])


def test_adding_a_variety_and_a_taken_name(client, db, sam):
    oats = make_variety(db)

    added = client.post(f"/api/items/{oats.item_id}/varieties", json={"name": "Steel-cut", "on_shelf": 4})
    again = client.post(f"/api/items/{oats.item_id}/varieties", json={"name": "STEEL-CUT", "on_shelf": 4})

    assert added.status_code == 201
    assert again.status_code == 409
    assert "already has a variety called STEEL-CUT" in again.json()["detail"]


def test_a_volunteer_hides_and_shows_food(client, db, sam):
    oats = make_variety(db, stock=5)

    assert client.post(f"/api/varieties/{oats.id}/hide").status_code == 204
    assert client.get("/api/food").json()["bookable"] == []
    assert client.post(f"/api/varieties/{oats.id}/show").status_code == 204
    assert len(client.get("/api/food").json()["bookable"]) == 1


def test_a_name_needs_some_letters(client, db, sam, protein):
    response = client.post(
        "/api/items",
        json={
            "category_id": protein.id,
            "name": "   ",
            "is_extra": False,
            "first_variety": {"name": "x" * 61, "on_shelf": 1},
        },
    )

    assert response.status_code == 422
    messages = {tuple(problem["loc"]): problem["msg"] for problem in response.json()["detail"]}
    assert messages == {
        ("body", "name"): "Use 1 to 60 characters.",
        ("body", "first_variety", "name"): "Use 1 to 60 characters.",
    }


# ---------- categories, tags and names (any staff, decided 7 Nov) ----------


def test_a_volunteer_adds_a_category_and_a_tag(client, db, sam):
    assert client.post("/api/categories", json={"name": "Snacks"}).status_code == 201
    assert client.post("/api/tags", json={"name": "Vegan"}).status_code == 201

    taken = client.post("/api/tags", json={"name": "vegan"})
    assert taken.status_code == 409
    assert taken.json() == {"detail": "There's already a tag called vegan."}
    assert db.scalar(select(Tag.name)) == "Vegan"


def test_a_volunteer_fixes_names(client, db, sam):
    oats = make_variety(db)
    item = db.get(Item, oats.item_id)
    category = db.get(Category, item.category_id)

    assert client.patch(f"/api/varieties/{oats.id}", json={"name": "Quick oats"}).status_code == 204
    assert client.patch(f"/api/items/{item.id}", json={"name": "Oats"}).status_code == 204
    assert client.patch(f"/api/categories/{category.id}", json={"name": "Breakfast"}).status_code == 204

    assert db.scalar(select(Variety.name).where(Variety.id == oats.id)) == "Quick oats"
    assert db.scalar(select(Item.name).where(Item.id == item.id)) == "Oats"
    assert db.scalar(select(Category.name).where(Category.id == category.id)) == "Breakfast"


def test_the_coordinator_fixes_a_name(client, db, alex):
    oats = make_variety(db)

    assert client.patch(f"/api/varieties/{oats.id}", json={"name": "Quick oats"}).status_code == 204

    assert db.scalar(select(Variety.name).where(Variety.id == oats.id)) == "Quick oats"
    assert client.patch("/api/varieties/999999", json={"name": "Quick oats"}).status_code == 404


# ---------- moving food between categories, removing empty ones (15 Nov) ----------


def test_a_volunteer_moves_food_into_another_category(client, db, sam):
    """Prakash's Canned: canned corn moves from Vegetables into Canned, and keeps its varieties."""
    corn = make_variety(db)
    item = db.get(Item, corn.item_id)
    vegetables = db.get(Category, item.category_id)
    canned = add(db, Category(name="Canned"))

    assert client.put(f"/api/items/{item.id}/category", json={"category_id": canned.id}).status_code == 204

    db.expire_all()
    assert db.get(Item, item.id).category_id == canned.id
    assert db.get(Variety, corn.id).item_id == item.id
    page = {category["name"]: category["items"] for category in the_page(client)["categories"]}
    assert [food["name"] for food in page["Canned"]] == [item.name]
    assert page[vegetables.name] == []


def test_moving_food_needs_a_real_food_and_category(client, db, sam, protein):
    item_id = make_variety(db).item_id

    assert client.put("/api/items/999999/category", json={"category_id": protein.id}).status_code == 404
    gone = client.put(f"/api/items/{item_id}/category", json={"category_id": 999999})
    assert gone.status_code == 404
    assert gone.json() == {"detail": "That category is no longer available. Please reload the page."}


def test_moving_food_and_removing_a_category_need_a_login(client, db, protein):
    stop_the_clock_at(NOW)
    item_id = make_variety(db).item_id
    assert client.put(f"/api/items/{item_id}/category", json={"category_id": protein.id}).status_code == 401
    assert client.delete(f"/api/categories/{protein.id}").status_code == 401


def test_an_empty_category_can_be_removed(client, db, sam, protein):
    assert client.delete(f"/api/categories/{protein.id}").status_code == 204

    assert db.scalar(select(Category).where(Category.name == "Protein")) is None
    assert client.delete(f"/api/categories/{protein.id}").status_code == 404


def test_a_category_with_food_in_it_stays(client, db, sam):
    """The database refuses: the food still points to it. Nothing is lost."""
    item = db.get(Item, make_variety(db).item_id)
    category = db.get(Category, item.category_id)

    refused = client.delete(f"/api/categories/{category.id}")

    assert refused.status_code == 400
    assert refused.json() == {
        "detail": f"{category.name} still has food in it. Move the food to another category first."
    }
    assert db.get(Category, category.id) is not None


# ---------- no number: in stock, or few left (decided 12 Nov) ----------


def test_a_volunteer_marks_food_few_left_with_no_number(client, db, sam):
    oats = make_variety(db, stock=3)

    response = client.post(f"/api/varieties/{oats.id}/in-stock", json={"few_left": True})

    assert response.status_code == 200
    row = response.json()
    assert (row["stock"], row["few_left"], row["counted_by"]) == (None, True, "Sam")
    assert row["counted_at"] == "2026-11-08T14:30:00-03:30"


def test_marking_in_stock_needs_a_login(client, db):
    stop_the_clock_at(NOW)
    oats = make_variety(db, stock=3)

    assert client.post(f"/api/varieties/{oats.id}/in-stock", json={"few_left": False}).status_code == 401
    assert oats.stock == 3


def test_new_food_can_be_added_with_no_number(client, db, sam, protein):
    response = client.post(
        "/api/items",
        json={"category_id": protein.id, "name": "Lentils", "is_extra": False, "first_variety": {"name": "Red lentils"}},
    )

    assert response.status_code == 201
    lentils = db.scalars(select(Variety).where(Variety.name == "Red lentils")).one()
    assert (lentils.stock, lentils.few_left) == (None, False)


# ---------- deleting food, a variety, a category (15 Nov, Prakash) ----------


def booked_once(db, variety: Variety) -> None:
    """An old booking with this food, so it has history."""
    add(db, BookingItem(booking_id=make_booking(db).id, variety_id=variety.id, quantity=1))


def test_food_added_by_mistake_is_deleted_for_good(client, db, sam, protein):
    added = client.post(
        "/api/items",
        json={"category_id": protein.id, "name": "Bakd beans", "is_extra": False, "first_variety": {"name": "Beans", "tag_ids": []}},
    )
    item_id = db.scalar(select(Item.id).where(Item.name == "Bakd beans"))
    assert added.status_code == 201

    deleted = client.delete(f"/api/items/{item_id}")

    assert deleted.status_code == 200
    assert deleted.json() == {"for_good": True}
    assert db.get(Item, item_id) is None
    assert db.scalar(select(Variety).where(Variety.item_id == item_id)) is None


def test_food_with_history_is_kept_for_the_records_but_gone_from_the_app(client, db, sam):
    beans = make_variety(db)
    item = db.get(Item, beans.item_id)
    booked_once(db, beans)

    deleted = client.delete(f"/api/items/{item.id}")

    assert deleted.json() == {"for_good": False}
    db.expire_all()
    assert db.get(Item, item.id).deleted_at == NOW
    assert (db.get(Variety, beans.id).active, db.get(Variety, beans.id).deleted_at) == (False, NOW)
    page_items = [food["name"] for category in the_page(client)["categories"] for food in category["items"]]
    assert item.name not in page_items
    students = [food["name"] for category in client.get("/api/food").json()["bookable"] for food in category["items"]]
    assert item.name not in students
    # The name can be used again, and the old booking still points to the old row.
    category_id = db.get(Item, item.id).category_id
    again = client.post(
        "/api/items",
        json={"category_id": category_id, "name": item.name, "is_extra": False, "first_variety": {"name": "Beans", "tag_ids": []}},
    )
    assert again.status_code == 201
    assert db.scalar(select(BookingItem.variety_id)) == beans.id


def test_a_deleted_food_cant_be_changed_or_deleted_again(client, db, sam):
    beans = make_variety(db)
    booked_once(db, beans)
    client.delete(f"/api/items/{beans.item_id}")

    assert client.post(f"/api/varieties/{beans.id}/count", json={"on_shelf": 3}).status_code == 404
    assert client.post(f"/api/varieties/{beans.id}/show").status_code == 404
    assert client.patch(f"/api/varieties/{beans.id}", json={"name": "Beans"}).status_code == 404
    assert client.patch(f"/api/items/{beans.item_id}", json={"name": "Beans"}).status_code == 404
    assert client.post(f"/api/items/{beans.item_id}/varieties", json={"name": "More beans", "tag_ids": []}).status_code == 404
    assert client.delete(f"/api/items/{beans.item_id}").status_code == 404


def test_one_variety_can_be_deleted_but_not_the_last(client, db, sam):
    oats = make_variety(db)
    item = db.get(Item, oats.item_id)
    typo = add(db, Variety(item_id=item.id, name="Quik oats"))
    used = add(db, Variety(item_id=item.id, name="Steel-cut oats"))
    booked_once(db, used)

    assert client.delete(f"/api/varieties/{typo.id}").json() == {"for_good": True}
    assert client.delete(f"/api/varieties/{used.id}").json() == {"for_good": False}
    last = client.delete(f"/api/varieties/{oats.id}")

    assert last.status_code == 400
    assert last.json() == {"detail": f"{oats.name} is the only variety of {item.name}. To remove it, delete {item.name}."}
    db.expire_all()
    assert db.get(Variety, typo.id) is None
    assert db.get(Variety, used.id).deleted_at == NOW
    assert db.get(Variety, oats.id).deleted_at is None


def test_a_category_left_with_only_deleted_food_can_be_removed(client, db, sam):
    beans = make_variety(db)
    category_id = db.get(Item, beans.item_id).category_id
    booked_once(db, beans)
    client.delete(f"/api/items/{beans.item_id}")

    assert client.delete(f"/api/categories/{category_id}").status_code == 204

    db.expire_all()
    assert db.get(Category, category_id).deleted_at == NOW  # kept: the deleted food points to it
    assert category_id not in [category["id"] for category in the_page(client)["categories"]]
    assert client.post("/api/categories", json={"name": db.get(Category, category_id).name}).status_code == 201
    gone = client.post(
        "/api/items",
        json={"category_id": category_id, "name": "Lentils", "is_extra": False, "first_variety": {"name": "Red lentils", "tag_ids": []}},
    )
    assert gone.status_code == 404


def test_deleting_needs_a_login(client, db):
    stop_the_clock_at(NOW)
    beans = make_variety(db)
    assert client.delete(f"/api/items/{beans.item_id}").status_code == 401
    assert client.delete(f"/api/varieties/{beans.id}").status_code == 401
