"""The numbers on the students' Privacy page (review A2, 15 Nov). Anyone can read them.

From the settings and the rules themselves, so the page never says 90 days after
the coordinator has changed it to 120.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from app.deps import DB
from app.services.retention import A_YEAR
from app.services.settings import food_bank_settings

router = APIRouter(prefix="/api")


class PrivacyNumbers(BaseModel):
    # Booking details (the day, the food, picked up or not) are deleted this long after the pickup day (P7).
    booking_details_kept_days: int
    # An account with no pickup for this long is deleted (P13).
    quiet_account_deleted_after_days: int


@router.get("/privacy")
def privacy_numbers(db: DB) -> PrivacyNumbers:
    return PrivacyNumbers(
        booking_details_kept_days=food_bank_settings(db).retention_days,
        quiet_account_deleted_after_days=A_YEAR.days,
    )
