"""Food and stock, for the staff stock page: checking the shelf, and adding food (I1, I2, I4, I8).

The number is optional (decided 12 Nov). A volunteer can count the shelf and
type a number, or just say "in stock" or "few left" with no number.

Plain Python with a database session, like services/accounts.py. The routes in
app/routes/stock.py commit.

Who may do what: any staff member, volunteers and the coordinator alike, can
do everything here (I8, R2). On 6 Nov categories, tags and names were for the
coordinator only. The user decided on 7 Nov that volunteers can do those too.
"""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import refused_by
from app.models import Booking, BookingItem, Category, Item, Staff, Tag, Variety, VarietyTag
from app.problems import NameTaken, NotFound, Problem
from app.services import locks

# A typo like 1000 instead of 10 is refused, rather than letting 1000 students book it.
MOST_ON_A_SHELF = 999


# ---------- counting the shelf (I8) ----------


@dataclass
class Count:
    variety: Variety
    # Booked by students but not packed yet: still on the shelf, but already promised.
    booked_not_packed: int
    # How many booked ones are missing from the shelf. Those bookings will need a substitute.
    short_by: int
    # Who is packing a bag with this food right now. Some may already be in
    # their bag, not on the shelf, so the count comes out a little low.
    being_packed_by: list[str]


def count_shelf(db: Session, variety_id: int, on_shelf: int, staff: Staff, now: datetime) -> Count:
    """The volunteer counted the shelf. Work out how many more students can book it.

    Items booked but not packed yet are still on the shelf, but they're already
    promised, so they're taken off: 8 on the shelf with 2 booked leaves 6 to book.
    Packed items are in bags, not on the shelf, so they aren't counted either way.
    This makes a count right even while booking is open.

    The variety's row is locked first. A student booking it at the same moment
    waits until the count is saved, then takes their one off the new number.
    Without the lock, the count could overwrite their booking and promise the
    same tin twice.
    """
    if not 0 <= on_shelf <= MOST_ON_A_SHELF:
        raise Problem(f"Enter a number from 0 to {MOST_ON_A_SHELF}.")
    variety = _locked_variety(db, variety_id)
    promised = booked_not_packed(db, [variety.id]).get(variety.id, 0)
    variety.stock = max(0, on_shelf - promised)
    # With a number, students see "3 left", so "few left" isn't needed.
    variety.few_left = False
    _checked(variety, staff, now)
    return Count(
        variety=variety,
        booked_not_packed=promised,
        short_by=max(0, promised - on_shelf),
        being_packed_by=being_packed_by(db, variety.id),
    )


def no_number(db: Session, variety_id: int, few_left: bool, staff: Staff, now: datetime) -> Variety:
    """The volunteer didn't count: there's some on the shelf, maybe only a few (decided 12 Nov).

    Any number of students can book it from now on. Nothing is taken off or
    put back for it, so it can't be counted twice. If it runs out while
    packing, the packer taps Out of stock, which makes it 0 again.

    Locked like a count, so a student booking it at the same moment either
    books before (and takes one off the old number) or after (and takes nothing).
    """
    variety = _locked_variety(db, variety_id)
    variety.stock = None
    variety.few_left = few_left
    _checked(variety, staff, now)
    return variety


def _locked_variety(db: Session, variety_id: int) -> Variety:
    # Read again even if this session has it already: the lock is the point.
    variety = locks.food(db, [variety_id]).get(variety_id)
    if variety is None or variety.deleted_at is not None:
        raise NotFound("That food couldn't be found. Please reload the page.")
    return variety


def _checked(variety: Variety, staff: Staff, now: datetime) -> None:
    variety.counted_at = now
    variety.counted_by_staff_id = staff.id
    # Someone looked at the shelf, so a "none on the shelf" from packing no longer applies (U7).
    variety.ran_out_at = None
    variety.found_at = None


def being_packed_by(db: Session, variety_id: int) -> list[str]:
    """Who has a bag with this food open right now, A to Z (what-could-go-wrong, small things).

    Picked ticks stay on the volunteer's phone, so the server can't know how much
    is already in their bag. The count is still saved: the volunteer is told, and
    counts again once the bag is packed.
    """
    return list(
        db.scalars(
            select(Staff.username)
            .join(Booking, Booking.packing_by_staff_id == Staff.id)
            .join(BookingItem, BookingItem.booking_id == Booking.id)
            .where(Booking.status == "booked", BookingItem.variety_id == variety_id)
            .distinct()
            .order_by(Staff.username)
        )
    )


def booked_not_packed(db: Session, variety_ids: list[int]) -> dict[int, int]:
    """For each variety: how many are in bookings that haven't been packed yet."""
    rows = db.execute(
        select(BookingItem.variety_id, func.sum(BookingItem.quantity))
        .join(Booking, Booking.id == BookingItem.booking_id)
        .where(Booking.status == "booked", BookingItem.variety_id.in_(variety_ids))
        .group_by(BookingItem.variety_id)
    )
    return {variety_id: int(total) for variety_id, total in rows}


# ---------- adding food (I1, I2) ----------


def add_item(
    db: Session,
    category_id: int,
    name: str,
    is_extra: bool,
    first_variety: str,
    tag_ids: list[int],
    on_shelf: int | None,
    staff: Staff,
    now: datetime,
) -> Variety:
    """A new kind of food, with its first variety. An item with no varieties would show nothing."""
    if _live(db, Category, category_id) is None:
        raise NotFound("That category couldn't be found. Please reload the page.")
    item = Item(name=name, category_id=category_id, is_extra=is_extra)
    _save_name(db, item, f"There's already an item called {name}. Add a variety to it instead.")
    return add_variety(db, item.id, first_variety, tag_ids, on_shelf, staff, now)


def add_variety(
    db: Session, item_id: int, name: str, tag_ids: list[int], on_shelf: int | None, staff: Staff, now: datetime
) -> Variety:
    """A new kind of an item, like penne next to spaghetti.

    With a number, it's counted as it's added. With none (on_shelf is None),
    it's in stock with no number, like most food.
    """
    item = _live(db, Item, item_id)
    if item is None:
        raise NotFound("That item couldn't be found. Please reload the page.")
    if on_shelf is not None and not 0 <= on_shelf <= MOST_ON_A_SHELF:
        raise Problem(f"Enter a number from 0 to {MOST_ON_A_SHELF}.")
    tags = _tags_with_ids(db, tag_ids)
    variety = Variety(item_id=item.id, name=name, stock=on_shelf, counted_at=now, counted_by_staff_id=staff.id)
    _save_name(db, variety, f"{item.name} already has a variety called {name}.")
    db.add_all(VarietyTag(variety_id=variety.id, tag_id=tag.id) for tag in tags)
    return variety


def set_tags(db: Session, variety_id: int, tag_ids: list[int]) -> None:
    """Vegetarian, halal, gluten-free, contains nuts... (I2). Replaces the variety's tags."""
    variety = _variety(db, variety_id)
    tags = _tags_with_ids(db, tag_ids)
    db.execute(delete(VarietyTag).where(VarietyTag.variety_id == variety.id))
    db.add_all(VarietyTag(variety_id=variety.id, tag_id=tag.id) for tag in tags)


def show(db: Session, variety_id: int, shown: bool) -> None:
    """Hidden, not deleted, when the food bank stops getting it: old bookings still point to it.

    A hidden variety can't be booked. Bookings that have it already keep it (I8).
    """
    _variety(db, variety_id).active = shown


# ---------- categories, tags and names ----------


def add_category(db: Session, name: str) -> Category:
    category = Category(name=name)
    _save_name(db, category, f"There's already a category called {name}.")
    return category


def add_tag(db: Session, name: str) -> Tag:
    """Like "Vegan". A table, not a column, so this needs no code change (decided 3 Nov)."""
    tag = Tag(name=name)
    _save_name(db, tag, f"There's already a tag called {name}.")
    return tag


def rename(db: Session, kind: type[Category] | type[Item] | type[Variety], row_id: int, name: str) -> None:
    """Fix a name, like "Spagetti". Bookings point to the row, so they show the new name."""
    row = _live(db, kind, row_id)
    if row is None:
        raise NotFound("That couldn't be found. Please reload the page.")
    _save_name(db, row, f"That name is already used: {name}.", new_name=name)


def move_item(db: Session, item_id: int, category_id: int) -> None:
    """Put a food in another category, like Canned corn from Vegetables into Canned
    (15 Nov, Prakash). Bookings point to the item, so nothing else changes."""
    item = _live(db, Item, item_id)
    if item is None:
        raise NotFound("That couldn't be found. Please reload the page.")
    if _live(db, Category, category_id) is None:
        raise NotFound("That category is no longer available. Please reload the page.")
    item.category_id = category_id
    db.flush()


def remove_category(db: Session, category_id: int, now: datetime) -> None:
    """Remove a category with no food in it, like Vegetables once its food moved to Canned.

    Deleted food kept for its history (see delete_item) still points to its
    category, so then the category is kept too, marked deleted, and is gone from
    the app. Food added to it at the same moment can't be lost: adding food reads
    the category first, and a deleted one is refused.
    """
    category = _live(db, Category, category_id)
    if category is None:
        raise NotFound("That couldn't be found. Please reload the page.")
    if db.scalar(select(func.count()).select_from(Item).where(Item.category_id == category.id, Item.deleted_at.is_(None))):
        raise Problem(f"{category.name} still has food in it. Move the food to another category first.")
    if not _removed_for_good(db, category):
        category = db.get(Category, category_id)
        category.deleted_at = now
    db.flush()


def delete_item(db: Session, item_id: int, now: datetime) -> bool:
    """Delete a food, like one added by mistake (15 Nov, Prakash).

    Never booked or given out: removed for good, with its varieties, tags and photo.
    Otherwise old bookings and the weekly totals point to it, so it's kept, marked
    deleted, with every variety hidden: it's gone from the app, and the old records
    still show its name. Either way the name can be used again.
    Returns True if it was removed for good.
    """
    item = _live(db, Item, item_id)
    if item is None:
        raise NotFound("That couldn't be found. Please reload the page.")
    if _removed_for_good(db, item, varieties_of=item.id):
        return True
    item = db.get(Item, item_id)
    item.deleted_at = now
    for variety in db.scalars(select(Variety).where(Variety.item_id == item.id, Variety.deleted_at.is_(None))):
        variety.active = False
        variety.deleted_at = now
    db.flush()
    return False


def delete_variety(db: Session, variety_id: int, now: datetime) -> bool:
    """Delete one variety, like a second "Quick oats" typed by mistake.

    The last variety of a food can't go on its own: a food with no varieties shows
    nothing. Delete the food instead. Kept for history like delete_item.
    Returns True if it was removed for good.
    """
    variety = _variety(db, variety_id)
    item = db.get(Item, variety.item_id)
    others = db.scalar(
        select(func.count())
        .select_from(Variety)
        .where(Variety.item_id == item.id, Variety.id != variety.id, Variety.deleted_at.is_(None))
    )
    if not others:
        raise Problem(f"{variety.name} is the only variety of {item.name}. To remove it, delete {item.name}.")
    if _removed_for_good(db, variety):
        return True
    variety = db.get(Variety, variety_id)
    variety.active = False
    variety.deleted_at = now
    db.flush()
    return False


def _removed_for_good(db: Session, row: Category | Item | Variety, varieties_of: int | None = None) -> bool:
    """Try to remove the row (and an item's varieties first). The database refuses if
    anything still points to it, like an old booking: then nothing changes, and the
    caller keeps it, marked deleted. A savepoint, so a refusal leaves the request as it was."""
    try:
        with db.begin_nested():
            if varieties_of is not None:
                db.execute(delete(Variety).where(Variety.item_id == varieties_of))
            db.delete(row)
            db.flush()
        return True
    except IntegrityError as error:
        if refused_by(error).startswith("fk_"):
            return False
        raise


# ---------- shared steps ----------


def _save_name(
    db: Session, row: Category | Item | Variety | Tag, taken: str, new_name: str | None = None
) -> None:
    """Save the row (with its new name, for a rename). If the name is taken, say so in words.

    Names are unique ignoring capitals, by a database rule (uq_items_name_lower
    and the like), so the database decides, even if two people add "Pasta" at once.
    The savepoint means a refused name leaves the rest of the request as it was.
    The name changes inside the savepoint: opening one saves what's waiting
    first, so a change made before it would be saved outside it, and a refusal
    would break the whole request.
    """
    try:
        with db.begin_nested():
            if new_name is not None:
                row.name = new_name
            db.add(row)
            db.flush()
    except IntegrityError as error:
        if refused_by(error).startswith("uq_"):
            raise NameTaken(taken) from None
        raise


def _variety(db: Session, variety_id: int) -> Variety:
    """A variety that hasn't been deleted."""
    variety = db.get(Variety, variety_id)
    if variety is None or variety.deleted_at is not None:
        raise NotFound("That food couldn't be found. Please reload the page.")
    return variety


def _live(db: Session, kind: type[Category] | type[Item] | type[Variety], row_id: int) -> Category | Item | Variety | None:
    """The row, or None if it isn't there or was deleted."""
    row = db.get(kind, row_id)
    return row if row is not None and row.deleted_at is None else None


def _tags_with_ids(db: Session, tag_ids: list[int]) -> list[Tag]:
    wanted = set(tag_ids)
    tags = list(db.scalars(select(Tag).where(Tag.id.in_(wanted)))) if wanted else []
    if len(tags) != len(wanted):
        raise NotFound("One of those tags doesn't exist.")
    return tags
