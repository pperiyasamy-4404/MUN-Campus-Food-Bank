"""The one lock order (review M1, app/services/locks.py), and the check that keeps it.

Every other test runs with the check on (conftest.py), so a service that locks out
of order fails there. These show the check itself catches what it should.
"""

import pytest

from app.services import locks


@pytest.fixture
def checked(db):
    """A session checked like one request: the lock order inside one transaction."""
    locks.forget(db)
    db.info["check_locks"] = True
    yield db
    db.info["check_locks"] = False
    locks.forget(db)


def test_the_check_is_on_in_every_test():
    assert locks.check_order is True


def test_the_order_student_day_slot_booking_food_is_fine(checked):
    locks.student(checked, 1)
    locks.day(checked, 1)
    locks.slot(checked, 1)
    locks.slot(checked, 2)
    locks.booking(checked, 1)
    locks.food(checked, [3, 1, 2])  # sorted inside: lowest id first


def test_a_lower_level_after_a_higher_one_is_refused(checked):
    """Like cancelling locking the booking, then the slot."""
    locks.booking(checked, 1)

    with pytest.raises(locks.LockOrderBroken, match="Locked a slot after a hold or booking"):
        locks.slot(checked, 1)


def test_food_out_of_id_order_is_refused(checked):
    """The 13 November deadlock: Ana's booking locked oats (id 5), then her
    substitute peanut butter (id 3) last, while Ben did the opposite."""
    locks.food(checked, [5])

    with pytest.raises(locks.LockOrderBroken, match="varieties 3 after varieties 5"):
        locks.food(checked, [], only_kept=[3])


def test_food_and_its_substitutes_together_go_lowest_id_first(checked):
    """book() locks the booked food and the substitutes in one walk, so it's fine."""
    locks.food(checked, [5], only_kept=[3])


def test_slots_out_of_id_order_are_refused(checked):
    locks.slot(checked, 7)

    with pytest.raises(locks.LockOrderBroken, match="slots 2 after slots 7"):
        locks.slot(checked, 2)


def test_locking_a_row_again_is_always_fine(checked):
    """book() after hold_slot() in one transaction locks the student and the slot
    again: they're held already, so nothing new can wait."""
    locks.student(checked, 1)
    locks.slot(checked, 4)
    locks.hold(checked, 1)

    locks.student(checked, 1)
    locks.slot(checked, 4)


def test_a_new_transaction_starts_again(checked):
    locks.food(checked, [1])
    checked.commit()

    locks.student(checked, 1)  # a new transaction: the student first is right again


def test_without_the_check_nothing_is_refused(db):
    """Plain service tests play several people in one transaction, so they're not checked."""
    locks.food(db, [1])
    locks.student(db, 1)
