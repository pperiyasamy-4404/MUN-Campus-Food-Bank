"""/api/health, for an uptime monitor on the live server (review H4a, 15 Nov)."""

from datetime import UTC, datetime, timedelta

from app.models import JobsRun
from tests.helpers import add, stop_the_clock_at

NOW = datetime(2026, 11, 16, 20, 0, tzinfo=UTC)


def test_all_well_when_the_jobs_ran_in_the_last_30_minutes(client, db):
    stop_the_clock_at(NOW)
    add(db, JobsRun(finished_at=NOW - timedelta(minutes=14), problems=0))

    answer = client.get("/api/health")

    assert answer.status_code == 200
    assert answer.json() == {
        "database": "ok",
        "jobs_last_finished_at": "2026-11-16T16:16:00-03:30",  # Newfoundland time (T1)
        "jobs_on_time": True,
        "jobs_problems": 0,
    }
    assert answer.headers["cache-control"] == "no-store"


def test_late_jobs_are_a_503_so_the_monitor_raises_the_alarm(client, db):
    stop_the_clock_at(NOW)
    add(db, JobsRun(finished_at=NOW - timedelta(minutes=31), problems=0))

    answer = client.get("/api/health")

    assert answer.status_code == 503
    assert answer.json()["jobs_on_time"] is False


def test_a_run_with_a_failed_job_is_a_503_too(client, db):
    stop_the_clock_at(NOW)
    add(db, JobsRun(finished_at=NOW - timedelta(minutes=5), problems=2))

    assert client.get("/api/health").status_code == 503


def test_jobs_that_never_ran_here_are_a_503(client, db):
    stop_the_clock_at(NOW)

    answer = client.get("/api/health")

    assert answer.status_code == 503
    assert (answer.json()["jobs_last_finished_at"], answer.json()["jobs_problems"]) == (None, None)
