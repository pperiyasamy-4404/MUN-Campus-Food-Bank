<img src="docs/logo.png" alt="MUN Campus Food Bank" width="220">

# Campus Food Bank Booking System

[![Tests](https://github.com/pperiyasamy-4404/MUN-Campus-Food-Bank/actions/workflows/tests.yml/badge.svg)](https://github.com/pperiyasamy-4404/MUN-Campus-Food-Bank/actions/workflows/tests.yml)

A booking system for a university campus food bank. Students book a pickup time online and choose their food. Volunteers pack the bags and hand them over at the counter. A coordinator runs the pickup days and sees weekly totals. The system never stores a student's name, email or ID number.

It was built for the Campus Food Bank at Memorial University of Newfoundland (MUN) in St. John's. **It is a working prototype with made-up data.** It's an independent project, not an official MUN or Campus Food Bank system, and real students don't use it yet.

**Link2Feed (this branch, `feature/link2feed`):** it works with Link2Feed, the client records the food banks in St. John's share, against a pretend Link2Feed with made-up people until there's an API key. Students type their MCP before booking and Link2Feed checks it's theirs and when they last had food anywhere; passwords come by email; the counter checks both cards and saves each visit in Link2Feed by itself. Nothing Link2Feed answers is kept. [docs/explainers/link2feed-built.html](docs/explainers/link2feed-built.html) explains it, with a demo script.

**Stack:** Python 3.14 · FastAPI · SQLAlchemy 2 · PostgreSQL 18 · Alembic · React 19 · TypeScript · Vite · pytest (757 tests) · Vitest (71 page tests) · Playwright (28 browser tests) · GitHub Actions

<p>
  <img src="docs/screenshots/2-choose-food.png" alt="A student choosing food: cards with photos, dietary tags and stock badges, a 10-minute hold countdown, and a Book button" width="68%">
  <img src="docs/booking.gif" alt="One booking on a phone, start to finish: the pickup days, log in, pick a time, add three foods, an extra and a backup, Ready to book?, and the booking code" width="27%">
</p>

## My role

This is my own project, from the idea to the working system. I'm Prakash Periyasamy, an MSc Computer Science student at Memorial University of Newfoundland.

- **The idea and the rules.** I wrote down every rule before writing any code ([CONSTRAINTS.md](CONSTRAINTS.md)), and every choice with its reason ([DECISIONS.md](DECISIONS.md)).
- **Design and code.** I chose the stack, designed the database and its rules, and built the server and the pages.
- **Testing.** Over 850 automated tests, a load test of a whole pickup week that found a deadlock (fixed), and walk-throughs of real pickup days as a student, a volunteer and a coordinator.
- **Working with the food bank.** I showed the system to the Campus Food Bank on 17 November 2026, and built the Link2Feed version from what they asked for.

229 commits, from 27 October to 20 November 2026.

## Contents

- [My role](#my-role)
- [What it does](#what-it-does)
- [How it fits together](#how-it-fits-together)
- [Screenshots](#screenshots)
- [Rules it enforces](#rules-it-enforces)
- [Privacy by design](#privacy-by-design)
- [Many people at once: locks and a load test](#many-people-at-once-locks-and-a-load-test)
- [Try the demo](#try-the-demo)
- [Full setup](#full-setup)
- [Tests](#tests)
- [Project layout](#project-layout)
- [Design documents](#design-documents)
- [What's not done yet](#whats-not-done-yet)

## What it does

**Students** (on their phone)
- Sign up in Link2Feed at the counter, then get a password by email: they type their MUN number and MCP, and if Link2Feed matches them, a one-time link goes to the email on their record. The same link works for a forgotten password.
- Type their MCP before choosing a time. Link2Feed checks it's theirs, and their last visit at any food bank counts toward the 30 days.
- Pick a 10-minute pickup time. The time is held for 10 minutes while they choose their food, with a countdown.
- If they do nothing for 3 minutes, a box asks "Are you still there?" and, with no answer in 20 seconds, the time goes to someone else, like a bank app. The server decides, so a locked phone counts as away too.
- Choose up to 13 things from food cards with photos and dietary tags (vegetarian, halal, gluten-free, contains nuts), plus up to 5 substitutes in order, in case something runs out. Extras like bread and eggs are booked too, one of each, on top of the 13.
- Get a three-character booking code, like `K3P`, to say at the counter, and add the time to their own calendar. They can cancel until booking closes.
- If their 10 minutes run out, their food list is kept, and they can keep the same time if it's still free.
- 3 missed pickups in a year pause their online booking. They're warned first, they can still come as walk-ins, and a volunteer can turn online booking back on after a short chat.

**Volunteers**
- **Packing queue:** bags for today, earliest first. It shows "Sam is packing" so two people don't pack the same bag.
- **Pack a bag:** tick each item as Picked or Out of stock. Substitutes are filled in automatically in the student's order. Any swap goes on a sticky note, like "Sunflower oil → rice". Marking a food out of stock flags every other bag that booked it.
- **Counter:** find the bag by its code, or by MUN card number if the student has no code. Type the numbers from the MUN card and the MCP card: the MUN card must match the booking, and Link2Feed checks the MCP belongs to the same person. Hand it over, and the visit is saved in Link2Feed by itself. Booked extras are in the bag; any others asked for there are handed out but not recorded (see E4). Walk-ins have a page of their own, with the same two cards.
- **Stock:** two tabs. **Check the shelf** has each category as a heading (Breakfast, Canned, Cooking...) and under it a box for each food (all the cereals together, all the canned food together), each variety with In stock, Few left, Out of stock and Count, for the check before booking opens; food worth sharing out exactly, like 6 jars from one donation, gets a number. **Food list** is photo cards, one per food, under their category: click one to change its photo, name, category or tags, hide it, or delete it; **In use | Hidden** shows the hidden food on its own; + Add food makes a new category or tag right in the form. Any volunteer can do both.
- **Fix a pickup:** after the day is over, change a no-show to picked up or back. Every fix is logged with who made it. A no-show fixed to picked up reaches Link2Feed the next time the student types their MCP; a bag handed over with both cards can't be changed back.

**Coordinators**
- Close a day, or a range of dates, for a holiday or a snowstorm, with a reason students see. Every booking that day is cancelled, and packed food goes back to stock.
- Move one day's booking times, for example if the website was down.
- Change settings such as the pickup gap, item limit, pickup hours and slot size.
- Manage staff accounts on the **Accounts** tab (coordinators only): add a volunteer, give a new setup code, make someone a coordinator, switch an account off. There can be several coordinators.
- See weekly totals only: bags picked up, walk-ins, no-shows and food given out.

**A jobs script** (`python -m app.jobs`, every 15 minutes) makes pickup days a week ahead. It marks bags not collected by 7:30 pm as no-shows and puts their food back. It also saves weekly totals and then deletes old booking details, and deletes accounts with no pickup for a year.

## How it fits together

![How a request travels: the phone, Caddy (HTTPS and timeouts), the app's door (15 requests at once), thin routes, the services with their one lock order, and PostgreSQL; the secret key outside the database; the jobs every 15 minutes; an uptime monitor on /api/health](docs/architecture.svg)

A request goes from the phone through Caddy to one of two app processes. The door lets in only as many requests as there are database connections, so the 5 pm rush queues instead of freezing. Routes are thin, and the rules live in the services, which take every row lock in one order. The database checks the most important rules again by itself. The jobs script does everything that happens by itself, and records each run so the health check can tell if it stops.

## Screenshots

![The home page: the food bank's logo, the welcome, and the pickup days with their 10-minute times from 3:30 to 7:20 pm](docs/screenshots/0-home.png)

| | |
|---|---|
| ![Book a pickup: pickup days with free 10-minute times](docs/screenshots/1-pick-a-time.png) **Student:** pick a time | ![Your booking: the three-character code, the time, the food, an extra and substitutes](docs/screenshots/3-your-booking.png) **Student:** the booking and its code |
| ![Packing queue: bags to pack and bags packed, with who packed them](docs/screenshots/4-packing-queue.png) **Volunteer:** packing queue | ![Pack a bag: Picked and Out of stock buttons for each item, substitutes, sticky note](docs/screenshots/5-pack-a-bag.png) **Volunteer:** pack a bag |
| ![Hand over a bag: the bag found by its code](docs/screenshots/6-counter.png) **Volunteer:** the counter | ![Food and stock, Check the shelf: a box for each food with its varieties, each with In stock, Few left, Out of stock and Count](docs/screenshots/9-stock.png) **Volunteer:** stock |
| ![Pickup days: booking status for each day, Close this day, Move booking times](docs/screenshots/7-coordinator-days.png) **Coordinator:** pickup days | ![Weekly totals, with small numbers shown as "fewer than 5"](docs/screenshots/8-weekly-totals.png) **Coordinator:** weekly totals |

## Rules it enforces

The full list is in [CONSTRAINTS.md](CONSTRAINTS.md), with a number for each rule. The main ones:

- **One pickup every 30 days**, counted in Newfoundland calendar days. Visits at any food bank in St. John's count too, from Link2Feed.
- **At most one upcoming booking per student.** Pressing Book twice makes only one booking.
- **A time never goes over its places**, and **stock never goes below zero**, even when many students book at the same second.
- **Up to 13 items per bag, and one of each kind of food.** For example, one canned chicken, even if there are three kinds.
- **Students get only what they chose.** A substitute is used only if the student listed it, so a student who chose gluten-free pasta never gets regular pasta.
- **A bag is handed over only after a volunteer checks the MUN card** against the booking. No card, no food.
- **Booking opens at 5 pm two days before (Saturday for Monday, Tuesday for Thursday) and closes at 12 pm on the pickup day.** Then packing starts, pickup is 3:30 to 7 pm, and bags not collected by 7:30 pm become no-shows. These times are settings, so the coordinator can change them.
- **A booking can only move forward:** booked → packed → picked up, or cancelled or no-show. Undoing Packed and fixing a no-show are the only ways back, and both are logged.

Most of these rules are checked twice: once in the code, and again by the database itself, with CHECK constraints, unique indexes and foreign keys. The tests check that the database refuses a bad row even when the code is skipped, and that it names the rule that refused it.

## Privacy by design

- **The MUN ID number is never stored.** Only a keyed hash (HMAC-SHA256) is kept, and the key lives outside the database. A stolen copy of the database alone can't be turned back into ID numbers. A database rule refuses anything that isn't a 64-character hash, so a raw number can't be saved by mistake.
- **No names, emails or phone numbers** for students, anywhere, including logs. Volunteer pages never show an ID number: only a booking code and food. At the counter, the volunteer types the number from the card, and the system only answers whether it matches.
- **The ID number never appears in a web address, a log or an error message.** A test checks this: it searches every response, every log line (including SQL) and every database row.
- **Passwords** are hashed with argon2. Wrong passwords are slowed down per ID number instead of locking the account, so nobody can lock a student out on purpose.
- **Login** uses a session cookie that is HttpOnly, Secure and SameSite=Strict, with no tokens in the browser's storage.
- **Safety headers on every answer:** a Content Security Policy (scripts, styles and photos from this site only), no framing by other sites, no guessing file types, and HTTPS remembered for a year.
- **Server errors are logged without what was sent.** A crash writes the address and the error to `errors.log` (1 MB files, the last 5 kept), never the request's body, so never an ID number or a password. The person sees "Something went wrong on our side", not the error. A test sends an ID number to a failing address and searches the log for it.
- **The API docs page is off** unless `API_DOCS=true` is set, so the live site doesn't list every address.
- **Booking details are deleted after 90 days.** Each day's totals are saved first. On the weekly totals page, any number from 1 to 4 shows as "fewer than 5", so nobody can be picked out. The server hides the real number, so it never reaches the browser.

## Many people at once: locks and a load test

At 5 pm, hundreds of students may press Book at the same second. Every place where two people could take the last of something uses a row lock (`SELECT … FOR UPDATE`), always in the same order: student, day, slot, hold or booking, food. Every lock goes through one file, [backend/app/services/locks.py](backend/app/services/locks.py), and in the tests it refuses any lock taken out of that order. Examples are the last place in a time, the last tin, and two volunteers handing over the same bag. Each race has a test that opens two database connections at once. Each of those tests was checked to fail with its lock removed.

To check the whole system under real load, [backend/loadtest](backend/loadtest/run.py) plays one pickup week against the real server, with 360 students and 6 volunteers:

1. **Login rush:** 370 people log in at the same moment.
2. **Booking rush:** booking opens and everyone books at once. Some press Book twice, some use two phones, some cancel, and a coordinator closes Thursday for a snowstorm in the middle.
3. **Packing:** six volunteers pack every bag at once. A few bags are packed by two volunteers at the same moment, on purpose.
4. **Counter:** everyone arrives at once at three counters, with wrong cards, the same code typed twice, and walk-ins.
5. **Jobs:** the jobs script runs twice at the same moment while volunteers use the pages.
6. **A normal hour:** people browsing, to measure everyday speed.

After each phase it checks every database rule, and that the database matches what each person was told on screen.

**What it found:** the first run froze the whole server at 5 pm. The routes run on FastAPI's 40 worker threads, but there were only 15 database connections. A request holds its connection until FastAPI has checked its answer, and that check needs a free thread too. So 40 requests held every thread while waiting for a connection, and the 15 with connections waited for a thread. Nobody could move.

**The fix** ([backend/app/door.py](backend/app/door.py)) is a queue at the door, which lets only as many requests in as there are database connections. The rest wait on the event loop, which uses no thread and no connection. The fix also allows only a few password checks at once (2 per process since 15 November, for a 2-core server), because each argon2 check needs 64 MB of memory and a whole core.

| | Before the fix | After the fix |
|---|---|---|
| Logins that worked (370 at once) | 0 of 370 | 370 of 370 (slowest 13.5 s) |
| Booking rush | stuck for 15 minutes, 0 bookings | every place filled in 27.5 s |
| Server errors | 1,378 | 0 |
| Peak server memory | 1.1 GB | 0.4 GB |
| Database rules after every phase | held | held |

With 20 places per time, 238 students booked in the rush. Every student who was told "booked" has a booking, and nobody else does. On a single CPU core everything stayed correct, but logins took up to 87 seconds, so the live server needs at least 2 cores. The full results are in [backend/loadtest/results](backend/loadtest/results), and [load-test.html](docs/explainers/load-test.html) explains them.

**Running it with 4 server processes found two more bugs**, both races that 1 process had been lucky to miss, and both now fixed with a test each:

- **A deadlock between bookings with substitutes.** Saving a substitute makes PostgreSQL lock that food lightly, and those locks were taken after the booked food, out of order. Ana (oats, with peanut butter as a substitute) and Ben (peanut butter, with oats as a substitute) each held one and waited for the other. Book now locks every food, booked or substitute, lowest id first. Before the fix, 57 requests failed with a 500. After it, none did.
- **One student holding two times from two phones at once** saved two holds, and the second broke "one hold per student". Holding a time now locks the student first, like booking does.

The new error log is what traced both. With 4 processes, the full week then ran with no server errors and every rule kept. One thing is left to check on the real host: on this Windows laptop, in some 4-process runs a quarter of the logins got no answer for 2 minutes, which never happens with 1 process. It looks like how processes share connections on Windows, and a live server would run on Linux.

## Try the demo

You need **Python 3.14**, **Node.js 24** and **PostgreSQL 18**, with the databases set up as in [Full setup](#full-setup), steps 1 to 3.

```powershell
cd frontend
npm install
npm run build

cd ../backend
.venv\Scripts\python -m app.demo
```

Then open http://localhost:8000. The demo empties the **test** database and fills it with a pickup afternoon. The server's clock is set to the next Thursday at 4 pm, St. John's time, so packing, the counter and booking all have something on them. The working database is never touched.

Staff log in on the Staff tab: `Admin` (coordinator, password `Admin123`) and `Staff` (volunteer, `Staff123`). Every student's password is `Student123`. The demo prints each bag's code when it starts.

| Log in as | Who | What to try |
|---|---|---|
| `Admin` | coordinator | Pickup days (today, an early-opened Monday, the Christmas break closed), weekly totals, settings, staff accounts |
| `Staff` | volunteer | Packing (ten bags: late, flagged, being packed, packed, picked up), hand over 202300001's bag, the short bag of 202300002, walk-ins, Stock |
| `202300005` | student | Book next Monday |
| `202300001` | student | A packed bag, "waiting for you" |
| `202300004` | student | Picked up last Monday, so can't book (or walk in) for 30 days |

Press Ctrl+C to stop it. Run it again for a fresh start.

## Full setup

The commands are for Windows (PowerShell). On macOS or Linux, use `.venv/bin/python` in place of `.venv\Scripts\python`.

**1. Databases.** As the PostgreSQL admin, make a login for the app with no admin powers, and two databases it owns:

```sql
CREATE ROLE foodbank_app LOGIN PASSWORD 'choose-a-password';
CREATE DATABASE campus_food_bank      OWNER foodbank_app;
CREATE DATABASE campus_food_bank_test OWNER foodbank_app;
```

**2. Backend.**

```powershell
cd backend
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

Fill in `backend/.env`: the password in both database URLs, and a `SECRET_KEY`. Make the key with:

```powershell
.venv\Scripts\python -c "import secrets; print(secrets.token_hex(32))"
```

Keep the key safe and never change it. Without it, no MUN card can be matched to its account.

**3. Tables.**

```powershell
.venv\Scripts\python -m alembic upgrade head
```

**4. Sample food and pickup days** (into the empty working database), and the first coordinator:

```powershell
.venv\Scripts\python -m app.sample_data
.venv\Scripts\python -m app.first_coordinator Alex
```

The second command prints a setup code. Open `/staff/setup`, type the username and the code, and choose a password.

**5. Run it.** You need two terminals:

```powershell
# terminal 1, in backend/
.venv\Scripts\python -m uvicorn app.main:app --reload

# terminal 2, in frontend/
npm install
npm run dev
```

Open http://localhost:5173. Vite sends `/api` to the server on port 8000, so the whole site is on one address and the SameSite cookie works without CORS.

**6. Jobs.** In production, the server's scheduler (for example cron) must run this every 15 minutes:

```powershell
.venv\Scripts\python -m app.jobs
```

It's safe to run twice at once, catches up after a missed run, and exits with code 1 if a job fails, so monitoring can raise an alert. Each run is also saved in the database, so `/api/health` answers 503 if the jobs stop. On this computer it's run by hand. [backend/run_jobs.cmd](backend/run_jobs.cmd) runs it once. The script writes `jobs.log` itself, starting a new file at 1 MB.

## Tests

```powershell
cd backend
.venv\Scripts\python -m pytest
```

757 tests, all against a real PostgreSQL test database. It's rebuilt from the migrations on every run, and each test's changes are rolled back afterwards. They take about a minute. The tests cover:

- **every rule** in CONSTRAINTS.md, through the service functions and through the HTTP API
- **database rules:** a bad row is refused by the database itself, and the test checks the name of the constraint that refused it
- **races:** two real database connections at once, for example the last place in a time, the last tin, a hand-over a minute before the no-show job runs, and a coordinator closing a day while a student presses Book
- **time:** Newfoundland's half-hour time zone, summer time, and the day the clocks go back
- **privacy:** the ID number is searched for in every response, log and table
- **migrations:** they match the table classes, and can be undone and run again
- **the live server:** safety headers, the API docs page off by default, server errors logged without what was sent, and the health check
- **the lock order:** every lock in every request and race test is checked against the one order, so a lock out of order fails the test it happens in
- **random days:** Hypothesis makes up 150 pickup days of booking, cancelling, packing, handing over, no-shows, fixes and closing, and checks after every step that every tin is either on the shelf or in a live booking

The pages have 71 tests of their own (Vitest), for the rules they check before asking the server: what still needs a tap before Packed, one of each item at the counter, what needs checking on the Stock page and what its search finds, the food list kept when time runs out, the calendar file, and Newfoundland times shown right wherever the browser is:

```powershell
cd frontend
npm test
```

And 28 browser tests (Playwright) use the real pages on a fresh demo, by themselves: a student books after the MCP check, a first password comes by email, a volunteer packs a bag and hands it over with both cards, walk-ins with Link2Feed, fixing a pickup, checking the shelf and editing food on Stock, the coordinator closes a day and adds a volunteer on the Accounts tab, missed pickups, and the pages sliding and opening at the top:

```powershell
cd frontend
npm run e2e
```

**GitHub Actions** runs all three, plus the lint, the build and a check of every library for known security holes, on every push ([.github/workflows/tests.yml](.github/workflows/tests.yml)), with a real PostgreSQL 18 and a new secret key for each run.

The load test empties the test database too:

```powershell
.venv\Scripts\python -m loadtest.run                  # 300 + 60 students, 1 place per time
.venv\Scripts\python -m loadtest.run --capacity 20    # 20 places per time
.venv\Scripts\python -m loadtest.run --one-core       # like a small 1-CPU cloud server
.venv\Scripts\python -m loadtest.run --capacity 20 --workers 2 --photo-connections 1   # 2 server processes
# On Windows, each extra process can only watch 512 connections, so phones load photos one at a time there
```

## Project layout

```
.github/workflows/   the tests on every push
backend/
  app/
    main.py          FastAPI app, error handlers, the queue at the door
    models/          26 tables (SQLAlchemy), with their CHECK and unique rules
    services/        the rules: booking, packing, counter, no-shows, stock, totals... and locks.py, the one lock order
    routes/          the HTTP API, thin, calls the services
    security/        keyed hashes, argon2, sessions, setup codes, wrong-try limits
    jobs.py          the every-15-minutes script
    demo.py          the one-command demo
  migrations/        Alembic migrations
  tests/             pytest
  loadtest/          the pickup-week load test and its results
frontend/
  src/pages/         one file per page (Book, ChooseFood, Packing, PackBag, HandOver...)
  src/styles/        colour and type tokens
  e2e/               the browser tests (Playwright)
```

## Design documents

The rules were agreed before any code was written, and every choice is written down with its reason:

- [CONSTRAINTS.md](CONSTRAINTS.md): every rule, numbered (P1 to P13 for privacy, S for slots, U for substitutes...), plus the settings, known issues and what's not built
- [DECISIONS.md](DECISIONS.md): a dated log of each decision, why it was made, and what else was considered
- Plain-English explainer pages, one for each build step, in [docs/explainers](docs/explainers) (with a list of them all): [project-so-far.html](docs/explainers/project-so-far.html) (start here), [tech-and-stack.html](docs/explainers/tech-and-stack.html), [tables.html](docs/explainers/tables.html), [accounts.html](docs/explainers/accounts.html), [stock.html](docs/explainers/stock.html), [booking.html](docs/explainers/booking.html), [packing.html](docs/explainers/packing.html), [counter.html](docs/explainers/counter.html), [jobs.html](docs/explainers/jobs.html), [coordinator.html](docs/explainers/coordinator.html), [what-could-go-wrong.html](docs/explainers/what-could-go-wrong.html), [load-test.html](docs/explainers/load-test.html)

**Accessibility:** automatic axe checks (WCAG 2.1 AA) pass on every page. Booking works with the keyboard alone, and every page fits a 320-pixel-wide screen.

## What's not done yet

**Before real students use it:** (the free hosting steps, one by one, are in [deploy-to-the-cloud.html](docs/explainers/deploy-to-the-cloud.html))
- Hosting on a cloud server with at least 2 CPU cores, with encrypted nightly backups kept 30 days
- `SECRET_KEY` kept in the cloud's secrets setting, apart from the database
- The scheduler set up to run the jobs script every 15 minutes, and an uptime monitor on `/api/health`
- Agreement from the Campus Food Bank on the open questions in [CONSTRAINTS.md](CONSTRAINTS.md#to-ask-the-campus-food-bank)

**Not planned for this version:** reminders by email or text, families, picking up for someone else, other campuses, and other languages.
