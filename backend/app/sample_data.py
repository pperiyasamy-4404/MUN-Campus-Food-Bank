"""Fill an empty working database with the sample settings, food and pickup days.

Run from backend/:  .venv\\Scripts\\python -m app.sample_data

Everything here is made up. The real items and rules come from the Campus Food Bank later.
"""

from datetime import UTC, datetime, time

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Category, Item, PickupHours, Settings, Tag, Variety, VarietyTag
from app.services.photos import add_sample_photos
from app.services.pickup_days import make_days_ahead

# The sample values from CONSTRAINTS.md.
SAMPLE_SETTINGS = dict(
    pickup_gap_days=30,
    slot_minutes=10,
    slot_capacity=1,
    hold_minutes=10,
    # Let go after 3 minutes of nothing done on the page (idle release, 18 Nov,
    # Prakash's "let's say 3 minutes"), like a bank app.
    idle_minutes=3,
    item_limit=13,
    max_per_item=1,
    substitute_limit=5,
    # 2 days before at 5 pm (decided 15 Nov): Saturday 5 pm for Monday, Tuesday 5 pm
    # for Thursday. Two days to book, and still after classes on a weekday.
    booking_opens_days_before=2,
    booking_opens_time=time(17, 0),
    booking_closes_time=time(12, 0),
    # Half an hour after pickup ends at 7 pm (19 Nov: the food bank closes at 7, not 7:30).
    no_show_time=time(19, 30),
    no_shows_count=False,
    # 3 missed pickups in a year pause online booking (the president's ask, 18 Nov).
    # Each counts for 365 days after it, rolling. Walk-ins still work.
    no_show_limit=3,
    no_show_window_days=365,
    retention_days=90,
    setup_code_days=7,
    login_tries=5,
    login_window_minutes=15,
)

# Monday and Thursday, 3:30 to 7 pm: the food bank's real hours (13 Nov; it closes at
# 7, not 7:30, Prakash said on 19 Nov).
SAMPLE_PICKUP_HOURS = [(1, time(15, 30), time(19, 0)), (4, time(15, 30), time(19, 0))]

# "Canned" (14 Nov, Prakash's choice): not a diet, but a filter on the food pages, so a
# student can see only canned food (chicken, tuna, beans, vegetables). Not on pasta sauce: it comes in a jar.
TAGS = ["Vegetarian", "Halal", "Gluten-free", "Contains nuts", "Canned"]

# category -> item -> [(variety, stock, tags)]
# Most food has no number (None): it's in stock, and nobody counts it (decided 12 Nov).
# "few" is in stock with no number, marked "few left". Only food worth sharing out
# exactly has a number, like one donation of gluten-free food.
SAMPLE_FOOD = {
    "Breakfast": {
        "Oats": [("Quick oats", None, ["Vegetarian"]), ("Steel-cut oats", "few", ["Vegetarian"])],
        "Cereal": [
            ("Corn flakes", None, ["Vegetarian"]),
            ("Bran flakes", None, ["Vegetarian"]),
            ("Toasted oat rings", None, ["Vegetarian"]),
            # Not gluten-free: rice crisps usually have barley malt. "Gluten-free" only
            # goes on food that really is (decided 13 Nov).
            ("Rice crisps", "few", ["Vegetarian"]),
            ("Gluten-free cereal", 4, ["Vegetarian", "Gluten-free"]),
        ],
        "Peanut butter": [("Smooth peanut butter", 8, ["Vegetarian", "Contains nuts"])],
        # Fruit, sugar and pectin only, so it really is gluten-free.
        "Jam": [
            ("Strawberry jam", None, ["Vegetarian", "Gluten-free"]),
            ("Raspberry jam", None, ["Vegetarian", "Gluten-free"]),
        ],
    },
    "Grains": {
        "Pasta": [("Spaghetti", None, ["Vegetarian"]), ("Gluten-free pasta", 5, ["Vegetarian", "Gluten-free"])],
        "Rice": [("White rice", None, ["Vegetarian", "Gluten-free"]), ("Brown rice", "few", ["Vegetarian", "Gluten-free"])],
        "Instant noodles": [
            ("Ramen cups (vegetable)", None, ["Vegetarian"]),
            ("Rice noodles", "few", ["Vegetarian", "Gluten-free"]),
        ],
    },
    # All the canned food in one category (15 Nov, Prakash: "all canned items go together").
    # One item each for the vegetables, so a student can take a can of each (one of each item, I3).
    "Canned": {
        "Baked beans": [("Beans in tomato sauce", None, ["Vegetarian", "Canned"])],  # a sauce can hide wheat
        "Canned beans": [
            ("Black beans", None, ["Vegetarian", "Halal", "Gluten-free", "Canned"]),
            ("Kidney beans", None, ["Vegetarian", "Halal", "Gluten-free", "Canned"]),
        ],
        "Canned chicken": [("Chunk chicken", 6, ["Halal", "Canned"])],
        "Canned corn": [("Whole kernel corn", None, ["Vegetarian", "Halal", "Gluten-free", "Canned"])],
        "Canned peas": [("Green peas", None, ["Vegetarian", "Halal", "Gluten-free", "Canned"])],
        "Canned tomatoes": [("Diced tomatoes", None, ["Vegetarian", "Halal", "Gluten-free", "Canned"])],
        "Canned tuna": [("Tuna in water", None, ["Canned"])],
        "Chickpeas": [("Chickpeas (canned)", 1, ["Vegetarian", "Halal", "Gluten-free", "Canned"])],
    },
    "Cooking": {
        "Cooking oil": [("Sunflower oil", None, ["Vegetarian"]), ("Vegetable oil", None, ["Vegetarian"])],
        "Pasta sauce": [("Tomato and basil", None, ["Vegetarian"])],
    },
    "Drinks": {
        "Coffee": [("Instant coffee", 10, ["Vegetarian", "Gluten-free"])],
    },
}

# Extras are booked too since 15 Nov, one of each, on top of the item limit (E1, E3).
SAMPLE_EXTRAS = {
    "Bakery": {"Bread": [("White bread", None, ["Vegetarian"]), ("Whole wheat bread", 8, ["Vegetarian"])]},
    "Dairy and eggs": {"Eggs": [("Dozen eggs", 6, ["Vegetarian", "Gluten-free"])]},
    # Chips (15 Nov, Prakash): an extra, like bread and eggs. Not tagged Gluten-free: chips are
    # often made alongside wheat, and that tag goes only on food that really is.
    "Snacks": {"Chips": [("Potato chips", None, ["Vegetarian"])]},
}


def add_food(db, food: dict, is_extra: bool, tags: dict[str, Tag]) -> list[str]:
    """Add the food, reusing any category, item or variety with that name already there.

    So it fills an empty database, and also adds only what's missing to one that
    has food already (app.add_sample_food). Food that's there is never changed:
    its stock and tags may be the food bank's own by now. Returns what was added.
    """
    added = []
    for category_name, items in food.items():
        category = db.scalar(select(Category).where(func.lower(Category.name) == category_name.lower()))
        if category is None:
            category = Category(name=category_name)
            db.add(category)
            db.flush()
        for item_name, varieties in items.items():
            item = db.scalar(select(Item).where(func.lower(Item.name) == item_name.lower()))
            if item is None:
                item = Item(name=item_name, category_id=category.id, is_extra=is_extra)
                db.add(item)
                db.flush()
            for variety_name, stock, tag_names in varieties:
                there = db.scalar(
                    select(Variety).where(Variety.item_id == item.id, func.lower(Variety.name) == variety_name.lower())
                )
                if there is not None:
                    continue
                if stock == "few":
                    variety = Variety(item_id=item.id, name=variety_name, stock=None, few_left=True)
                else:
                    variety = Variety(item_id=item.id, name=variety_name, stock=stock)
                db.add(variety)
                db.flush()
                for tag_name in tag_names:
                    db.add(VarietyTag(variety_id=variety.id, tag_id=tags[tag_name].id))
                added.append(variety_name)
    return added


def add_sample_data(db, now: datetime) -> None:
    """The sample settings, pickup hours, tags, food and photos, without any pickup days.

    The demo (app.demo) uses this too, with its own clock.
    """
    db.add(Settings(**SAMPLE_SETTINGS))
    for weekday, starts_at, ends_at in SAMPLE_PICKUP_HOURS:
        db.add(PickupHours(weekday=weekday, starts_at=starts_at, ends_at=ends_at))
    tags = {name: Tag(name=name) for name in TAGS}
    db.add_all(tags.values())
    db.flush()

    add_food(db, SAMPLE_FOOD, is_extra=False, tags=tags)
    add_food(db, SAMPLE_EXTRAS, is_extra=True, tags=tags)
    add_sample_photos(db, now)


def main() -> None:
    now = datetime.now(UTC)
    with SessionLocal.begin() as db:
        if db.scalar(select(Settings)) is not None:
            raise SystemExit("The database already has data. Sample data goes into an empty database only.")
        add_sample_data(db, now)
        # The same week of pickup days the jobs script makes (S1).
        dates = [day.pickup_date for day in make_days_ahead(db, now)]

    print("Sample data added. Pickup days:", ", ".join(f"{d:%a %d %b}" for d in dates))


if __name__ == "__main__":
    main()
