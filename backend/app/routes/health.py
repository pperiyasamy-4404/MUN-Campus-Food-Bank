"""Is the server well? For an uptime monitor on the live server (review H4a, 15 Nov).

200: the database answers, and the jobs script finished in the last 30 minutes
(it runs every 15). 503: the jobs are late, or have never run here. If the
database doesn't answer, it's a 500 like any other error. A monitor that checks
this every few minutes emails someone when it isn't 200.

Point the monitor here, not at /api/pickup-days: this costs one tiny query.
Anyone may read it. It says nothing about students.
"""

from datetime import datetime, timedelta

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from app.deps import DB, Now
from app.models import JobsRun
from app.services.pickup_days import NEWFOUNDLAND

router = APIRouter(prefix="/api")

# Two runs missed, then it's late. One missed run is caught up by the next.
JOBS_LATE_AFTER = timedelta(minutes=30)


class Health(BaseModel):
    database: str
    jobs_last_finished_at: datetime | None
    jobs_on_time: bool
    # Jobs that failed in the last run (0 is good).
    jobs_problems: int | None


@router.get("/health", response_model=Health)
def health(db: DB, now: Now) -> JSONResponse:
    db.execute(text("SELECT 1"))
    run = db.get(JobsRun, 1)
    on_time = run is not None and now - run.finished_at <= JOBS_LATE_AFTER and run.problems == 0
    answer = Health(
        database="ok",
        jobs_last_finished_at=run.finished_at.astimezone(NEWFOUNDLAND) if run else None,
        jobs_on_time=on_time,
        jobs_problems=run.problems if run else None,
    )
    return JSONResponse(answer.model_dump(mode="json"), status_code=200 if on_time else 503)
