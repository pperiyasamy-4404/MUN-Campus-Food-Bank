"""The refill rule (U4): what goes in a bag when booked food is gone, and the sticky note.

No database here, so it's tested with made-up numbers (tests/test_packing.py). Moved out of
services/packing.py (review M3, 15 Nov), so the file name says it: no database.
"""

from collections import Counter
from dataclasses import dataclass
from typing import Literal

# What happens to one substitute:
#   use               it goes in the bag
#   not_on_shelf      the volunteer looked and found none
#   none_left         the stock says none are left that nobody else booked (U3)
#   already_has_item  it would give the student a second of that item, like a second oats
#   not_needed        the bag is full again, or nothing was missing
Outcome = Literal["use", "not_on_shelf", "none_left", "already_has_item", "not_needed"]


@dataclass(frozen=True)
class BookedFood:
    variety_id: int
    item_id: int
    quantity: int


@dataclass(frozen=True)
class SubstituteFood:
    rank: int
    variety_id: int
    item_id: int
    # At least one left that no other bag is waiting for, and not hidden.
    can_take: bool


@dataclass
class Refill:
    # What happens to each substitute, by variety id, best first.
    outcomes: dict[int, Outcome]
    # Each missing thing, in the order the volunteer marked them, with what
    # replaces it. None if nothing could: the student chooses at the counter (U6).
    swaps: list[tuple[int, int | None]]

    @property
    def used(self) -> list[int]:
        """The substitutes that go in the bag, best first."""
        return [variety_id for variety_id, outcome in self.outcomes.items() if outcome == "use"]


def refill(
    booked: list[BookedFood],
    missing: list[tuple[int, int]],
    substitutes: list[SubstituteFood],
    not_on_shelf: set[int],
    max_per_item: int,
) -> Refill:
    """Which substitutes go in the bag (U4).

    missing is (variety id, how many) for the booked food that wasn't on the
    shelf, in the order the volunteer found out. Missing food is replaced from
    the substitutes, best first. A substitute is skipped if there's none of it,
    or if it would give the student more of an item than the per-item limit
    (with the sample limit of 1: a second oats). Refilling stops when the bag
    is back to the size that was booked.

    Any substitute can fill any gap, so it doesn't matter which food went
    missing first. Each substitute fills one gap.
    """
    how_many_missing = dict(missing)
    in_bag: Counter[int] = Counter()
    for food in booked:
        in_bag[food.item_id] += food.quantity - how_many_missing.get(food.variety_id, 0)
    gaps = [variety_id for variety_id, how_many in missing for _ in range(how_many)]

    outcomes: dict[int, Outcome] = {}
    used: list[int] = []
    for substitute in sorted(substitutes, key=lambda substitute: substitute.rank):
        if substitute.variety_id in not_on_shelf:
            outcome: Outcome = "not_on_shelf"
        elif len(used) == len(gaps):
            outcome = "not_needed"
        elif not substitute.can_take:
            outcome = "none_left"
        elif in_bag[substitute.item_id] >= max_per_item:
            outcome = "already_has_item"
        else:
            outcome = "use"
            used.append(substitute.variety_id)
            in_bag[substitute.item_id] += 1
        outcomes[substitute.variety_id] = outcome

    swaps = [(gap, used[n] if n < len(used) else None) for n, gap in enumerate(gaps)]
    return Refill(outcomes=outcomes, swaps=swaps)


def gone_extras_note(missing_extras: list[tuple[int, int]], names: dict[int, str]) -> list[str]:
    """Booked extras that weren't on the shelf, for the sticky note, like ["Dozen eggs → none left"].

    Extras have no backups (decided 15 Nov): the bag goes without them.
    """
    return [f"{names[variety_id]} → none left" for variety_id, how_many in missing_extras for _ in range(how_many)]


def sticky_note(swaps: list[tuple[int, int | None]], names: dict[int, str]) -> list[str]:
    """What to write on the sticky note on the bag (U8), like ["Sunflower oil → White rice"]."""
    return [
        f"{names[gap]} → {names[used]}" if used is not None else f"{names[gap]} → choose at the counter"
        for gap, used in swaps
    ]
