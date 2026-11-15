from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Identity, Index, LargeBinary, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Category(Base):
    """Breakfast, Protein, Bakery... Each item has one (I2)."""

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str]
    # Deleted on the Stock page (15 Nov). Removed for good when nothing points to it;
    # kept, but gone from the app, when deleted food in it still has history.
    deleted_at: Mapped[datetime | None]

    __table_args__ = (
        # A deleted name can be used again.
        Index("uq_categories_name_lower", text("lower(name)"), unique=True, postgresql_where=text("deleted_at IS NULL")),
    )


class Item(Base):
    """A kind of food, like oats or canned chicken (I1).

    The category is here, not on each variety, so quick oats and steel-cut oats
    can never end up in different categories (I2).
    """

    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str]
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    # Extras like bread aren't booked online and don't count toward the item limit (E1).
    is_extra: Mapped[bool] = mapped_column(server_default=text("false"))
    # Deleted on the Stock page (15 Nov). Food that was never booked or given out is
    # removed for good; food with history is kept for old bookings and the weekly
    # totals, but is gone from the app.
    deleted_at: Mapped[datetime | None]

    __table_args__ = (
        # A deleted name can be used again.
        Index("uq_items_name_lower", text("lower(name)"), unique=True, postgresql_where=text("deleted_at IS NULL")),
        # Lets counter_items link to the pair (item, is_extra), so its copy of is_extra is always right.
        UniqueConstraint("id", "is_extra"),
    )


class Variety(Base):
    """What's on the shelf, like quick oats. Stock is kept here (I1).

    The number is optional (decided 12 Nov). Most food has no number: it's
    "in stock" until a volunteer finds none while packing. Only food worth
    sharing out exactly, like 6 jars of peanut butter, gets a number.
    """

    __tablename__ = "varieties"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id"))
    name: Mapped[str]
    # How many more students can book it. Booking takes one off (I5),
    # cancelling or a no-show puts it back (I6).
    # Empty (NULL) means nobody counts it: any number of students can book it,
    # and nothing is taken off or put back. 0 means out of stock.
    # No default: food added without a number has none, like most food.
    stock: Mapped[int | None]
    # A volunteer saw the shelf getting low. Students see "Few left".
    # Only for food without a number: with one, students see "3 left" anyway.
    few_left: Mapped[bool] = mapped_column(server_default=text("false"))
    # Hidden, not deleted, when the food bank stops getting it: old bookings still point here.
    active: Mapped[bool] = mapped_column(server_default=text("true"))
    # When the shelf was last checked (counted, or marked in stock or few left),
    # and by whom (I8). Empty until the first check.
    counted_at: Mapped[datetime | None]
    counted_by_staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"))
    # A volunteer packing a bag found none on the shelf (U7). Every bag still to
    # pack with this food is flagged until someone checks the shelf again.
    ran_out_at: Mapped[datetime | None]
    # Then a volunteer packing another bag found some after all, and tapped Found
    # it (decided 12 Nov): the flag comes off every bag. It stays at 0, so
    # students can't book it until someone checks the shelf; the Stock page asks.
    found_at: Mapped[datetime | None]
    # Deleted on the Stock page (15 Nov), but kept because old bookings point here.
    # Always hidden too, so every page that leaves out hidden food leaves it out.
    deleted_at: Mapped[datetime | None]

    def has(self, quantity: int) -> bool:
        """Can this many more be taken? Food with no number always can."""
        return self.stock is None or self.stock >= quantity

    def take(self, quantity: int) -> None:
        """Booked, or taken from the shelf. Food with no number keeps no number."""
        if self.stock is not None:
            self.stock -= quantity

    def put_back(self, quantity: int) -> None:
        """Cancelled, a no-show, or taken out of a bag. Food with no number keeps no number.

        Nothing goes back while the food is marked out of stock (or found while
        packing): a packer found the shelf empty, so a bag cancelled later has
        nothing to give back. Adding 1 would show "1 left" of food that isn't
        there (review C2, 14 Nov). It stays at 0 until someone checks the shelf.
        """
        if self.stock is not None and self.ran_out_at is None and self.found_at is None:
            self.stock += quantity

    __table_args__ = (
        # Even when two students take the last one at the same moment (I4).
        CheckConstraint("stock >= 0", name="stock_not_negative"),
        CheckConstraint("NOT few_left OR stock IS NULL", name="few_left_only_without_a_number"),
        # A count always says who made it.
        CheckConstraint("(counted_at IS NULL) = (counted_by_staff_id IS NULL)", name="count_has_a_counter"),
        CheckConstraint("deleted_at IS NULL OR NOT active", name="deleted_is_hidden"),
        Index(
            "uq_varieties_item_id_name_lower",
            "item_id",
            text("lower(name)"),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        # Lets counter_items link to the pair (variety, item), so its copy of the item is always right.
        UniqueConstraint("id", "item_id"),
    )


class ItemPhoto(Base):
    """One photo for an item, like a bowl of oats, shared by all its varieties.

    Students see it on the food cards. Any staff member can add or change it on
    the Stock page. In its own table, so reading the food list never loads the pictures.
    """

    __tablename__ = "item_photos"

    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), primary_key=True)
    content_type: Mapped[str]
    data: Mapped[bytes] = mapped_column(LargeBinary)
    # Goes in the photo's web address, so a browser fetches a changed photo again.
    updated_at: Mapped[datetime]

    __table_args__ = (
        CheckConstraint("content_type IN ('image/jpeg', 'image/png', 'image/webp')", name="content_type_is_known"),
        # 2 MB at most: a phone photo should be shrunk first. Keeps the database small.
        CheckConstraint("octet_length(data) BETWEEN 1 AND 2097152", name="small_enough"),
    )


class Tag(Base):
    """Dietary tags: vegetarian, halal, gluten-free, contains nuts (I2).

    A table, not yes/no columns, so the coordinator can add one without a code change.
    """

    __tablename__ = "tags"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    name: Mapped[str]

    __table_args__ = (Index("uq_tags_name_lower", text("lower(name)"), unique=True),)


class VarietyTag(Base):
    """Says "this variety has this tag". The pair is the primary key, so each pair appears once."""

    __tablename__ = "variety_tags"

    variety_id: Mapped[int] = mapped_column(
        ForeignKey("varieties.id", ondelete="CASCADE"), primary_key=True
    )
    tag_id: Mapped[int] = mapped_column(ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True)
