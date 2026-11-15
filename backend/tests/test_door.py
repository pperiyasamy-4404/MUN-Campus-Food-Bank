"""The queue at the door (app/door.py): never more requests inside than there are connections."""

import asyncio

from app.config import config
from app.db import engine
from app.door import WaitAtTheDoor


def test_no_more_than_the_places_are_inside_at_once():
    inside = most = 0

    async def slow_app(scope, receive, send):
        nonlocal inside, most
        inside += 1
        most = max(most, inside)
        await asyncio.sleep(0.01)
        inside -= 1

    door = WaitAtTheDoor(slow_app, places=3)

    async def ten_at_once():
        await asyncio.gather(*(door({"type": "http"}, None, None) for _ in range(10)))

    asyncio.run(ten_at_once())
    assert most == 3  # all 10 got in, never more than 3 at a time


def test_other_kinds_of_connection_go_straight_in():
    seen = []

    async def app(scope, receive, send):
        seen.append(scope["type"])

    asyncio.run(WaitAtTheDoor(app, places=1)({"type": "lifespan"}, None, None))
    assert seen == ["lifespan"]


def test_the_door_lets_in_as_many_as_the_database_has_connections():
    """If the pool had fewer connections than the door has places, the 5 pm deadlock could come back."""
    assert engine.pool.size() == config.db_connections
    assert engine.pool._max_overflow == 0


def test_a_ready_answer_waits_its_turn_but_skips_the_app():
    """Review H1: a photo kept in memory is sent by the door itself, with no database
    or worker thread. But it still takes its turn: skipping the line let 7,000 photos
    at once keep Book waiting for the processor (load test, 15 Nov)."""
    inside = most = 0
    answered = []

    async def app(scope, receive, send):
        raise AssertionError("a ready answer never reaches the app")

    async def ready(scope, receive, send):
        nonlocal inside, most
        inside += 1
        most = max(most, inside)
        await asyncio.sleep(0.01)
        inside -= 1
        answered.append(scope["path"])

    door = WaitAtTheDoor(app, places=2, ready_answer=lambda scope: ready)

    async def five_at_once():
        await asyncio.gather(*(door({"type": "http", "path": "/photo"}, None, None) for _ in range(5)))

    asyncio.run(five_at_once())
    assert answered == ["/photo"] * 5
    assert most == 2
