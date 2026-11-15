"""A queue at the door: only as many requests inside at once as there are database connections.

Why: the routes are plain `def`, so FastAPI runs each one on a worker thread,
up to 40 at once. A request holds its database connection from its first query
until its session is closed, and that is AFTER FastAPI has checked the answer,
which needs a worker thread too.

The load test (loadtest/run.py) showed what happens at 5 pm, when hundreds of
students arrive at the same moment:

    40 threads are taken by new requests, all waiting for a connection.
    The 15 requests that HAVE connections have finished their work, but are
    waiting for a free thread to check their answer.
    Nobody can move. After 30 seconds the waiting requests give up with an
    error, and the next wave does the same.

0 of 370 students could log in. With this queue, at most 15 requests are inside
at once, so every one of them can always get a connection and finish. The others
wait in line on the event loop, which costs no thread and no connection, usually
for a few milliseconds.

A request whose answer is ready without the database (a photo kept in memory,
review H1, 15 Nov) still waits its turn, but once inside it's sent straight from
here: no worker thread, no connection, about a millisecond. ready_answer(scope)
gives the app that sends it, or None.

Why it doesn't skip the line: it did at first, and the load test said no. 7,000
photos sent at once kept the event loop busy, and Book waited for the processor
instead: Book's slowest 5% went from 4.7 to 9.4 seconds, measured on the server
itself. Waiting in line keeps everyone fair, and each photo is still far cheaper.
"""

import asyncio
import weakref


class WaitAtTheDoor:
    def __init__(self, app, places: int, ready_answer=None):
        self.app = app
        self.places = places
        self.ready_answer = ready_answer
        # One queue per event loop. The server has one; the tests start a new one for each test client.
        self._doors: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        loop = asyncio.get_running_loop()
        door = self._doors.get(loop)
        if door is None:
            door = self._doors[loop] = asyncio.Semaphore(self.places)
        async with door:
            ready = self.ready_answer(scope) if self.ready_answer else None
            await (ready or self.app)(scope, receive, send)
