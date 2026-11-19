"""Every table. Importing this package registers them all with Base.metadata, which Alembic reads.

The design, and the reason for each rule, is in docs/explainers/tables.html.
"""

from app.models.bookings import Booking, BookingItem, BookingSubstitute, Hold, MissedPickup
from app.models.counter import CounterItem, WalkIn
from app.models.days import JobsRun, PickupDay, PickupHours, Settings, Slot
from app.models.food import Category, Item, ItemPhoto, Tag, Variety, VarietyTag
from app.models.people import AuditLog, LoginFailure, LoginSession, SetupCode, Staff, Student
from app.models.totals import WeeklyItemTotal, WeeklyTotal

__all__ = [
    "AuditLog",
    "Booking",
    "BookingItem",
    "BookingSubstitute",
    "Category",
    "CounterItem",
    "Hold",
    "Item",
    "ItemPhoto",
    "JobsRun",
    "LoginFailure",
    "LoginSession",
    "MissedPickup",
    "PickupDay",
    "PickupHours",
    "Settings",
    "SetupCode",
    "Slot",
    "Staff",
    "Student",
    "Tag",
    "Variety",
    "VarietyTag",
    "WalkIn",
    "WeeklyItemTotal",
    "WeeklyTotal",
]
