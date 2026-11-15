"""The numbers on the students' Privacy page come from the server (review A2, 15 Nov),
so the page stays true when the coordinator changes how long details are kept."""

from app.models import Settings


def test_anyone_can_read_how_long_things_are_kept(client, db_with_settings):
    answer = client.get("/api/privacy")

    assert answer.status_code == 200
    assert answer.json() == {"booking_details_kept_days": 90, "quiet_account_deleted_after_days": 365}


def test_a_changed_setting_shows_on_the_page(client, db_with_settings):
    db_with_settings.get(Settings, 1).retention_days = 120
    db_with_settings.flush()

    assert client.get("/api/privacy").json()["booking_details_kept_days"] == 120
