# Decisions

Every choice made for this project and why. Newest at the bottom.

## 2026-10-25

**Stack: FastAPI, PostgreSQL and React.**
PostgreSQL because the booking rules need real transactions and row locks. SQLite can't lock individual rows.
Why FastAPI: it checks incoming data for us with Pydantic, so there are fewer forgotten checks, and its free /docs page lets us try every web address before any screen exists. It only does the web part, with SQLAlchemy and Pydantic as separate pieces, so each one is easy to see and explain. Not Flask, which has neither the data checks nor the test page built in. Not Django, whose accounts are built around usernames and emails, and ours have neither. And Python, because it's easy to read and it's the main language for AI work.

**Build a prototype with sample items and sample rules first.**
The real items and rules aren't known yet. Every number that might change is a setting, so switching to the real rules means changing settings and the item list, not code.

**Identity is the MUN ID number, not the MCP number.**
International and out-of-province students don't have an MCP card. An MCP number is a health card number and too sensitive to hold. Accepting only one kind of ID stops one person from having two identities and getting food twice.

**Store only a keyed hash (HMAC) of the ID number.**
Student numbers are 9 digits, so a plain hash could be reversed by hashing all billion possible numbers. A keyed hash can't be reversed without the secret key, which is kept outside the database.

**The most important rules are enforced by the database itself.**
Slot capacity, the daily limit, stock never below zero, and one upcoming booking per person. These hold even if the application code has a bug.

**Always lock the day before the slot.**
A booking updates two counts: the day's and the slot's. Locking them in the same order every time stops two bookings from waiting on each other forever (a deadlock).

**Walk-ins are recorded in the same system.**
Otherwise the 28-day rule can be bypassed by mixing walk-ins and online bookings.

**Up to 13 items per order, not exactly 13.**
Students shouldn't be forced to take food they won't use.

**No-shows don't count toward the pickup gap.**
People miss pickups for many reasons, and a penalty hurts the people who need food most. It's a setting, so the food bank can change it.

**No contact details; reminders come from a calendar file.**
Students still get a reminder, and no email or phone number is stored.

**Items have varieties, and the limit is per item.**
One canned chicken, whatever the variety and however much is in stock. This follows the food bank's rule and stops a student taking several kinds of the same food. Stock is counted per variety because that's what is on the shelf.

**Extras: one of each extra item, chosen at pickup.**
Extras change too often to book online, but they still need a limit so they're shared fairly.

**Students rank up to 3 substitutes when booking.**
If an item has run out, the volunteer swaps in a substitute while packing, so nobody has to choose at the counter. This saves time for both students and volunteers. Three, so a student still goes home with a full order even if a few items are missing.

**Substitutes aren't reserved.**
Reserving them would hold back 3 more items per student that usually aren't needed, and other students couldn't book them. The cost: a substitute may also be gone by packing time.

**Never switch to a different variety unless the student listed it as a substitute.**
A student who picked sunflower oil may be avoiding peanut oil because of an allergy. Only the student knows, so only their own list is used.

**Refill missing items from the substitute list in rank order.**
Any substitute can fill any gap, as long as it's in stock and doesn't give the student a second of the same item. The result doesn't depend on which item went missing first, so it's simple for volunteers and easy to test.

## 2026-10-27

**Students have accounts, created at the counter.**
With only an ID number, anyone who knew a student's number could act as them: book in their name and block them, fill slots with made-up numbers, or find out whether they use the food bank. A password fixes that. Signing up online would still leave holes: someone could register a number before its owner does, made-up numbers could get accounts, and the sign-up page would have to say "this number already has an account", which leaks the same fact. Creating the account at the counter, after a volunteer checks the MUN card, means every account belongs to a real card holder. The student sets their own password on their own phone with a one-time setup code, so the volunteer never sees it. Forgotten passwords are reset the same way, so no email is needed.
The cost: a first-time student can't book online. Their first visit has to be in person.
If the system ever runs on MUN's site, students would log in with their MUN account instead.

**Forgotten passwords are reset only at the counter, with no recovery code.**
A recovery code would save some trips, but it's one more thing for students to keep, and anyone who found it could take over the account. A student who forgets their password can walk in and reset it on the same visit.

**Passwords are stored only as a hash.**
Many students will reuse their MUN password. If our database leaked, plain passwords would expose their MUN accounts too.

**Booking for a pickup day opens at 10 am, 2 days before.**
Monday's slots open Saturday and Thursday's open Tuesday. By Tuesday morning, Monday's pickups, walk-ins, substitutions and no-shows are all done, so the stock students see for Thursday is close to what's on the shelf. All of a day's slots open together, at one time that's easy to tell students.
The cost: with Sunday hours, Monday's booking opens before Sunday's pickup. Booked items are already taken out of stock, so only Sunday's walk-ins and substitutions are missing from the count.

## 2026-10-30

**Each booking is for one person.**
Families and household sizes are left out of the prototype, so every student gets the same item limit. This keeps the first version simple. Families can be added once we know how the food bank serves them.

**Pickups are Monday and Thursday, 3:30–5:30 pm, in 10-minute slots, one student per slot for now.**
These are the real pickup hours. The earlier sample hours (Sunday, and 7–8 pm) were wrong. One student per slot is a starting point. It's a setting, so it can go up to 2 if the slots fill up and the counter has time to spare.

**Booking is open from 5 pm the day before until 12 pm on the pickup day.**
This replaces "opens at 10 am, 2 days before". Opening at 5 pm lets students with daytime classes book. Opening the day before keeps the stock students see close to what's on the shelf. No pickups happen between 5 pm and noon the next day, so staying open overnight costs nothing in stock accuracy and helps students who are busy in the evening. Booking closes at 12 pm so volunteers have every order before they start packing.
The cost: places go to whoever is free at 5 pm. Most of the university is done by then.

**The student picks a slot first, then chooses items.**
The slot is held for them for 10 minutes while they choose, with a countdown on screen, so it can't be taken from under them. If time runs out, the slot is free again straight away and they start over. 10 minutes is enough to choose 13 items and 5 substitutes, but not long enough for an abandoned hold to block a slot for long at 5 pm.

**Items can't be changed after booking.**
Once a booking is made, its list is final, so volunteers pack exactly what was booked.

**Students can cancel until 12 pm on the pickup day.**
Booking is still open until then, so the slot and the items go straight back for someone else. After 12 pm the bags are being packed.
A student who cancels can't book again for that same pickup day. Otherwise cancelling and booking again would be a way to change items, which isn't allowed. They can still book a later pickup day, because cancellations don't count toward the pickup gap.

**Volunteers mark each bag picked up when they hand it over. A booking still not picked up at 6 pm becomes a no-show.**
This replaces "30 minutes after the slot ends", which would fall after closing for the last slots. 6 pm gives volunteers half an hour after closing to finish. The system marks no-shows by itself, so nobody has to remember. The items go back to stock. No-shows still don't count toward the pickup gap, so the student can book again. They're kept separate from cancellations so the food bank can see how many slots are wasted.

**Volunteers pack on the pickup day, from 12 pm to 3 pm.**
Packing starts only after booking closes, when every list is final.

**Up to 5 substitutes.**
More substitutes means fewer students have to choose at the counter. Substitutes aren't reserved, so a longer list doesn't hold back any stock.

**If every substitute is gone, the student chooses at the counter.**
This replaces "the order goes out smaller". It should be rare with 5 substitutes, and the student still gets a full order.

**Swaps are written on a sticky note on the bag.**
The student sees what changed when they collect the bag, so nothing needs to be shown online.

**The pickup gap is counted in calendar days, in Newfoundland time.**
Counting exact hours would refuse a student who picked up at 5 pm and comes back at 3:30 pm four weeks later. It would also shift by an hour when the clocks change.

**Closing a day cancels every booking, even packed ones.**
The students can book again, since cancellations don't count toward the pickup gap. Packed bags are unpacked so the shelf matches the stock count.

**Walk-ins have their own line.**
One set of volunteers hands out booked bags while another serves walk-ins, side by side. Walk-ins don't use slots. Most students are expected to move to booking online over time.

**No daily limit, and no places kept for walk-ins.**
The system only controls online bookings, and the slots already limit those to 12 a day. Walk-ins come as they come. The aim is to move everyone to booking online over time. This also means a booking only locks its slot, so the 25 Oct rule "always lock the day before the slot" is no longer needed.

**No calendar reminder.**
This replaces the calendar file from 25 Oct. Booking happens the evening before or the morning of the pickup, so a reminder isn't needed.

**Walk-ins are recorded on a Walk-in screen.**
The volunteer checks the card as usual, enters the ID number, and selects the items given. This keeps the pickup gap covering everyone (nobody can walk in Monday and book online for Thursday), and keeps the stock count right without anyone recounting. There's no limit on how many walk-ins come.

**A walk-in who already has a booking: the volunteer cancels the booking and serves them now.**
Otherwise they could get food twice: once now, once from the booking.

**Volunteers update stock counts before each booking window opens.**
New donations and corrections then show up before students book. Since walk-ins are recorded, the count stays right between updates.

**"Picked up" is its own step, done by the volunteer.**
We considered making the card check and "picked up" one step, so it can't be forgotten, but kept them separate.
Why: a matching card only proves who the student is. It doesn't mean they left with the bag. The bag may not be on the shelf (it was never packed), or the student may leave without it. If the card check counted as picked up, the record would show a pickup that never happened: the student's 28 days would start, and the items would stay off the stock count. The click happens when the bag actually leaves the counter, so the record matches what really happened. A forgotten click is covered another way: the no-show time is 6 pm, half an hour after closing, and a volunteer can fix a no-show afterwards (B6).

**Volunteers have their own logins, set up with a setup code like students.**
The coordinator creates the account and gives a one-time code, and the volunteer sets their own password, so the coordinator never sees it. Separate logins mean every action is logged under the volunteer who did it.

**Privacy and safety rules.**
The ID number never appears in web addresses, logs or error messages, and a test checks this: FastAPI repeats bad input back in its 422 errors, so a mistyped ID could end up in a log. The secret key is backed up outside the database, because if it's lost no card can be matched to an account again. Totals are shown by week with small numbers as "fewer than 5", so nobody can work out who used the food bank on a quiet day. Accounts with no pickup for a year are deleted, so we don't keep ID hashes of people who have left. The system logs who created accounts, issued setup codes, recorded walk-ins and marked pickups, and a student whose password was reset sees the date, so misuse can be noticed.

**MCP cards stay with the food bank.**
The food bank checks MCP cards its own way, to stop people also using other food banks. Our system doesn't store or check them: not every student has one, and our system can't see other food banks' records anyway.

**The coordinator can move one day's booking times.**
If the website is down on booking night, the coordinator can open booking later or keep it open longer for that day only.

**Only a volunteer's click counts as "picked up", and mistakes can be fixed.**
No-shows don't count toward the pickup gap, so a student would have a reason not to mark their own pickup. If the internet goes down at the counter, every bag handed out would become a no-show at 6 pm, so volunteers can change a no-show to picked up, or back. Every fix is logged with who made it, and should be made before the next booking window opens.

**A student holds one slot at a time, and the rules are checked before the hold.**
Otherwise one student could block several slots at 5 pm by opening tabs. A student who isn't allowed to book (pickup gap, an upcoming booking, or a cancellation that day) finds out before spending time choosing items, and doesn't block a slot for nothing. The rules are checked again at Book in case anything changed.

**Volunteers log in with a username, and keep a separate student account.**
Volunteers aren't logging in as students, so they need their own name for the log. A first name or nickname is enough. A volunteer who also uses the food bank has two accounts, which keeps the roles apart. The first coordinator account comes from a setup script when the system is installed, so there's never a public page for creating a coordinator.

**Privacy review, hosting and accessibility wait until we're close to going live.**
They don't change how the system works, only how and where it runs.

**Some problems are accepted as known issues for now.**
The 5 pm rush, password resets only at the counter, closures that can't reach students, a volunteer being able to use a setup code first, and the internet going down at the counter. Most of them can only be fixed with MUN's help (MUN email or MUN login), or by planning for things we can't predict yet. They're listed in CONSTRAINTS.md.

## 2026-11-01

The six tech choices from tech-and-stack.html, all agreed as suggested.

**TypeScript for the screens, not plain JavaScript.**
Mistakes like a misspelled field name get a red underline in the editor straight away. In plain JavaScript they only show up later, as a blank on the screen.

**Logins use sessions, kept in an HttpOnly, SameSite cookie, not tokens (JWT).**
A password reset at the counter has to log the other person out at once. With sessions that's one deleted row. A JWT keeps working until it runs out, unless the server keeps a list of cancelled tokens, which is a list of sessions again. HttpOnly stops code on the page from reading the cookie, and SameSite stops another website from sending requests as the student. Login services (Auth0, Firebase) would put student data with another company and expect email addresses, which we don't store.

**SQLAlchemy for everyday queries, with the key rules as real database rules and the booking SQL written so it can be seen.**
SQLAlchemy keeps everyday code short and sends values apart from the query, so it's safe from SQL injection. The booking transaction stays visible, so we can see the exact SQL and the row locks. Not SQLModel: locks and partial indexes need SQLAlchemy underneath anyway, and the table and the reply must stay apart so the ID hash is never sent back.

**PostgreSQL from the Windows installer for now, not Docker.**
On Windows 11 Home, Docker needs WSL 2 set up first, which is one more new thing to learn and fix. Docker can come in when we put the system online.

**Tests use pytest against a real PostgreSQL test database.**
The most important test is two students booking the last slot at the same moment. That checks the row lock and the database rules, which SQLite and a pretend database don't have, so the test would pass without testing anything real. The test database is separate, so tests can't touch the working data.

**One repository, with backend/ and frontend/ folders.**
A change that touches the table, the server and the screen goes into one commit. With two repositories the halves can get out of step, and anyone reading the GitHub sees only half the story in each.

**Correction to the 2026-10-25 entry on database rules.**
That entry lists "the daily limit" as one of the rules the database enforces. The daily limit was removed on 2026-10-30 (rule S3, see "No daily limit, and no places kept for walk-ins"), so the database rules are now slot capacity, stock never below zero, and one upcoming booking per person. The old entry is left as it was, so the history stays as it happened.

## 2026-11-02

**PostgreSQL 18, the newest version, installed on the laptop.**
A new project has no old data to keep, so there's no reason to start on an older version. It runs as a Windows service that starts with the laptop, on the usual port 5432.

**The database password lives outside the repository.**
The password for the main `postgres` account is a long random one, kept in PostgreSQL's own password file in the Windows user profile (`%APPDATA%\postgresql\pgpass.conf`). `psql` reads it from there, so it's never typed into the terminal, written in the code, or pushed to GitHub.

## 2026-11-03

Step 1 of the build: the backend/ and frontend/ folders, each saying hello.

**Python 3.14 for the server, in its own virtual environment inside backend/.**
Same reason as PostgreSQL 18: a new project has nothing old to stay compatible with. Python 3.14 gets security fixes until October 2030, while 3.11 stops in October 2027. Every library we plan to use (FastAPI, SQLAlchemy, Alembic, the PostgreSQL driver, password hashing) installed and ran on 3.14 before we switched. The libraries live in `backend/.venv`, not in the laptop's main Python, so this project's versions can't clash with another project's. The venv folder isn't committed. Anyone can rebuild it from `requirements.txt`.

**Exact library versions are written down.**
`requirements.txt` lists each Python library with its exact version (`fastapi==0.162.0`), and `package-lock.json` does the same for the screens. Another laptop or a server later gets the same versions, so nothing breaks because a library changed underneath us. Upgrades happen on purpose, in their own commit.

**Every server address starts with /api, and the React dev server passes those on to FastAPI.**
While we work, the browser only talks to one address, `localhost:5173`. Vite answers for the screens itself and hands anything under `/api` to FastAPI on port 8000. Because the browser sees one site, the SameSite login cookie is sent normally, and we need no CORS rules (the settings that let one site call another). If the screens called `localhost:8000` directly instead, the browser would count two sites, which needs CORS and a looser cookie. How the two halves share one address once the system is online gets decided when we put it online.

**The test client uses httpx2, not httpx.**
FastAPI's test client warned that using httpx with it is deprecated and asked for httpx2. Switching now keeps the test output clean, so a real warning later doesn't get lost.

**The first test runs without the database.**
It checks that `/api/hello` answers. The separate test database comes with the tables in step 2.

**The Vite template's demo page and README were removed.**
The hello page asks the server for its hello and shows the answer, which proves the two halves can talk. The template's README described Vite, not this project.

Step 2: the tables. The nine choices from tables.html, all agreed as suggested.

**Claude writes the database rules too, not only the tests.**
The plan was that Prakash writes the rules until Claude's tests pass. Prakash chose to have Claude write everything and to learn how it works afterwards. To keep it learnable, every rule has a readable name, a comment saying which rule from CONSTRAINTS.md it guards, and a test that tries to break it.

**Students and staff are two tables, not one accounts table. (A)**
They have different columns: students have an ID hash, staff have a username and a role. A booking can only point to a student, a list of volunteers can never show an ID hash, and deleting accounts after a year only touches students. The cost is that sessions and setup codes have two link columns, with a rule that exactly one is filled.

**Each slot keeps a count of its bookings, and a database rule keeps it within capacity. (B)**
The rule sits on the row a booking locks anyway, so the database itself refuses an extra booking, even when two students press Book at the same moment. A test shows this with two real connections. Counting the bookings each time would work in code, but a database rule can't count rows, so there would be no safety net.

**Holds are their own table, with the student as the primary key. (C)**
A hold has no items, code or status, so it doesn't belong in bookings. The primary key gives "one hold at a time" for free. Holds aren't in the slot's count. The code checks room for a hold with the slot locked, and if that ever had a bug, the worst case is a lost hold, never an overbooked slot.

**Each pickup day is its own row, with its own booking times. (D)**
The times are worked out from the settings when the day is made, then kept. Moving one day's times or closing one day changes one row, and changing the settings never moves a day students can already see.

**Dietary tags are their own table. (E)**
The coordinator can add a tag like vegan without a code change.

**"One booking per student per pickup day" is a database rule. (F)**
Rule S6 exists to stop cancelling and booking again as a way to change items. With a database rule, even buggy code can't allow it. Each booking stores its day as well as its slot, and a link on the pair (slot, day) keeps the two matching.

**The activity log is deleted after the retention period, like booking details. (G)**
Its rows say which student was served on which day, which is a booking detail we promised to delete.

**Only the tables steps 3 to 5 need are built now. (H)**
Packing, the counter and weekly totals get their tables in their own steps, once we know their details.

**Every rule has a test that tries to break it, and checks which rule refused. (I)**
Each rule has a name, like ck_slots_not_over_capacity. A test that only checked "something refused" could pass because some other rule fired, such as a missing value. Two deliberately wrong tests were run once to prove the tests can fail.

**The status of a booking always matches the times saved with it.**
Not in the original plan, added while building. A picked-up booking must have a pickup time and the volunteer who clicked (B3). A cancelled one needs a time and a reason, and a no-show a time. This stops half-finished updates from leaving a booking in a state nobody can explain.

**Names are unique ignoring capitals.**
"Sam" and "sam" would be the same volunteer, and "Oats" and "oats" the same item. Each is a unique index on the lowercase name.

**A raw ID number can never be saved, by a database rule.**
The ID hash must be exactly 64 characters of 0–9 and a–f, which is what an HMAC looks like. If some code ever passed the 9-digit number by mistake, the database refuses it (P2). Session tickets and wrong-password records follow the same rule.

**The app has its own database login, with no admin powers.**
It owns the working database and the test database, and can't create databases or change other people's. Its password is only in backend/.env, which is never committed. The postgres admin account is only used for setting up.

**The test database is emptied and rebuilt from the migrations on every test run.**
That way the tests always check the tables the migration really makes. Another test checks the migrations still match the table classes, and that they can be undone and run again. Each test's changes are undone afterwards, so tests can't affect each other.

**Pickup days and their slots are made by one function, written now.**
It was planned for the jobs script in step 8, but the sample data needs it already. It turns each Newfoundland clock time into an exact moment for that date, so the half hour and summer time are right. Tests check a winter day, a summer day, and the day the clocks go back. Windows has no time-zone list of its own, so the tzdata package provides it.

## 2026-11-04

A read-only page between step 2 and step 3: the pickup days, their slots and the food, straight from the database. The user chose it over going straight to accounts, to see the tables working first. How it works is in database-page.html.

**Two read-only addresses: `/api/pickup-days` and `/api/food`.**
The server sends plain data and React decides how it looks, so the booking screens in step 5 can use the same addresses. `/api/hello` and its test are gone: they only proved the two halves could talk, and these do that now.

**Every answer has a response model, listing exactly what goes out.**
A slot row has six columns, and only its start time and places left reach the browser. From step 3 on, this is what keeps a student's ID hash from ever leaving the server by accident (P10): a field has to be written down on purpose to be sent. Sending whole rows would send every column.

**Routes ask for their database session and the current time, instead of making them.**
`db: DB` and `now: Now` come from app/deps.py. Tests hand the route the test's own session, and can stop the clock at an exact moment, such as 5:00 pm on the Sunday booking opens. Reading the clock inside the route would make those tests depend on when they're run.

**Times go out in Newfoundland time with their offset, and the page shows them in Newfoundland time.**
The server sends `2026-11-09T15:30:00-03:30`, and the page formats it with the America/St_Johns time zone, so a laptop set to another time zone still shows 3:30 p.m. (T1). Dates with no time of day are formatted in UTC: formatted in Newfoundland time, midnight UTC is the evening before, and Monday would show as Sunday.

**"Today" is today in Newfoundland.**
Past pickup days are left out. At 11 pm on Thursday it's already Friday in UTC, so the server turns the moment into a Newfoundland date before comparing. A test checks exactly that.

**The server works out each day's booking status, with a function step 5 will reuse.**
Not open yet, open, over, or day closed. Booking is open from the open time exactly up to, but not including, the close time (S5): 5:00 pm Sunday is open, 12:00 pm Monday is over. The browser's clock can be wrong, and the server is what will refuse late bookings anyway, so one clock decides.

**Extras are sent with no count.**
Rule E2 says extras only show as "may be available", so the server sends `null` instead of the number, and the browser never has it. Hidden varieties are left out, and so is an item or category left with nothing to show. Bookable food with 0 left still shows, as "Out of stock".

**Each list is built from two database questions, not one per row.**
One question for all the varieties (or slots), one for all their tags, then Python groups them. Asking once per variety would be 18 questions for the sample food and grow with every variety added.

**No data-fetching library on the React side yet.**
A small `useServerData` function asks once and says loading, ready or failed. TypeScript only lets the page use the data when it's ready. A library like TanStack Query earns its place once screens change data and need refreshing, not for two read-only lists.

**Open question: exact stock counts or just "available"?**
The rules don't say what students see. This page shows "6 left" because it's for us. Exact counts help students choose but may cause a rush for the last one. A question for the food bank, and a one-line change either way.

## 2026-11-05

Step 3, accounts and login. The server side was started on 5 Nov and finished on 6 Nov, with the pages (see 6 Nov). How it all works is in accounts.html.

**A student stays logged in for 30 days after their last visit. Staff are logged out 12 hours after logging in.** (The user's choice.)
Places go fast at 5 pm, so a student shouldn't have to find their password on booking night. Each visit moves the 30 days on, at most once a day, so not every visit writes to the database. The counter laptop is shared, so a staff login never lasts overnight, however busy the shift.

**Passwords: argon2id, at least 8 characters, and no other rules.**
Rules like "one capital and one symbol" lead to Password1!, which is easy to guess. Length is what counts. A password can't be the student's ID number or the volunteer's username, and it can be at most 128 characters, so nobody can make the server hash a whole book. argon2 rather than bcrypt: it's OWASP's first choice, and it needs 64 MB of memory per guess, which makes guessing on graphics cards expensive. bcrypt also ignores everything after 72 bytes. If we make the settings stronger later, each hash is redone the next time its owner logs in.

**Setup codes look like K7QM-4TXP.**
8 characters from 31 letters and digits, with no 0, O, 1, I or L to misread from a slip of paper. That's about 850 billion codes, so guessing one in its 7 days at 5 tries per 15 minutes is hopeless. Only its keyed hash is saved. Each account has at most one code, and a new one replaces the old. The old password keeps working until the new code is used, so a code given by mistake locks nobody out. Using a code logs the account out everywhere else.

**Wrong tries: 5 every 15 minutes per ID number or username, then "Try again in N minutes". The account is never locked.**
A lock would let anyone lock a student out on purpose (P9). The wait is counted even for numbers with no account, and wrong setup codes count too. Whatever was wrong (no account, no password yet, the wrong password), the answer uses the same words. A wrong number also takes as long to answer as a wrong password, because it's checked against a made-up hash. So nothing tells anyone which numbers have accounts. The count is locked while it's checked, so 10 tries sent at the same moment still get only 5 checks. A test sends them on 10 connections.

**A browser that has logged in to an account before has its wrong tries counted separately (a "trusted device" cookie).**
Without this, anyone who knows a student's ID number could type 5 wrong passwords every 15 minutes and keep the real student waiting on booking night. The cookie is signed with the secret key, so nobody can make one for someone else's account. It lasts a year and doesn't log anyone in. The idea comes from OWASP.

**The sessions table keeps a SHA-256 of the login ticket, not a keyed hash.**
A ticket is 256 random bits. Nobody can list every possible ticket the way they could list every 9-digit ID number, so the key isn't needed.

**Switching off a volunteer keeps their account.**
They're logged out everywhere and their setup code is deleted, but the audit log can still say who did what (R4). There's no way to switch an account back on yet. A volunteer who comes back would need a new username, like "Sam B".

**The first coordinator is made by a script: `python -m app.first_coordinator Alex`.**
Before the first coordinator exists, nobody could be trusted with a web page for it. Run again with the same username, the script gives a new setup code, for a forgotten password. It never makes a second coordinator, and it won't turn a volunteer into one. In the audit log and on setup codes, an empty "who did it" means the setup script did.

**Two more database rules: password hashes must start with `$argon2id$`, and setup code hashes must look like a keyed hash.**
A typed password or a setup code can never be saved as it is, even if some code had a bug (P8). Migration 8be36cf65217 adds them, and lets the audit log name the staff account an action was done to.

## 2026-11-06

**Any staff member can give a student a setup code, the coordinator too.**
R2 lists it for volunteers, and R3 doesn't mention it for the coordinator. Otherwise a coordinator helping at the counter would need a second, volunteer account. Either way, the log says who gave the code. Making it volunteers only is a one-word change, if the food bank prefers that.

**Form errors say only where the problem is and what it is.**
FastAPI's own 422 answer repeats what was typed, so a mistyped ID number would come straight back in the error (P10). A test takes one ID number through every address that touches it, then searches every answer, every log line (SQL included) and every database row for it. Putting FastAPI's own error answer back makes the test fail, so we know it can catch a leak.

**No answer from the server is stored by the browser (`Cache-Control: no-store`).**
A setup code shown on screen must not come back when someone presses Back, or when the next person sits down at the laptop.

**Database errors show the SQL but not the values in it.**
An error that gets printed or logged could otherwise show a password hash or an ID hash (P3, P10).

**Tests pretend to use https.**
Login cookies are Secure, sent over https only, so a test client on plain http would never send them back.

**The pages use React Router.**
Each page gets its own web address: /login, /setup, /staff/login, /staff/setup, /counter and /volunteers. The Back button and links then work as people expect. Many more screens are coming, and React Router is the standard way to do this in React. Writing our own would cover today in 30 lines, but Back-button handling, links and "page not found" add up quickly.

**The page asks the server who is logged in, once, when it opens.**
The login cookie is HttpOnly, so the page can't read it. `GET /api/me` answers with the account or null, and every page shares that answer. Pages for staff send anyone else to the staff login page. That is only for looks: the server checks every request on its own.

**At the counter, the volunteer types the card number twice.**
A typo would make an account for someone else's number, and the student's code wouldn't work with their real one. The number is cleared from the screen as soon as the code is given, and "Done, clear the screen" removes the code before the next person steps up.

**New passwords are typed twice, with a "Show the password" box.**
A typo in a new password would mean another trip to the counter.

**The login and setup pages don't work while someone is logged in on that browser.**
They say "You're logged in" and offer Log out. Otherwise a student who set up their account on the counter laptop would replace the volunteer's login, and stay logged in on a shared laptop for 30 days. The page asks students to use their own phone.

**Open question: a stranger guessing can delay a reset on a new phone.**
Found while checking the pages in a browser. If someone is guessing a student's password, the student's usual phone still gets in, because of its trusted-device cookie. A new phone doesn't have one, so it shares the stranger's count and may wait up to 15 minutes to use a new setup code. It needs a stranger who knows the ID number and keeps guessing, so it should be rare. Counting setup code tries separately from password tries would only move the problem, so it's left as it is for now.

**The user's answers to the three open questions.**
- The coordinator can give students setup codes: yes, as built.
- A volunteer who comes back: better than a new username, see the next entry.
- A stranger delaying a reset on a new phone: left for now. It's listed under Known issues in CONSTRAINTS.md.

**A switched-off volunteer can be switched back on, with a new setup code.**
This replaces the 5 Nov note that a returning volunteer would need a new username. They keep the same account and username, so the log keeps everything they did under one name (R4). Their old password stops working, and they choose a new one with the code. They may have been away for months, and the old password could have been shared or forgotten since. A code handed over in person also shows it really is them. Switching on an account that is already on is refused, so it can never quietly undo a password the volunteer has chosen.

**Left for later steps:**
- The jobs script (step 8) will delete old wrong tries, logins that have run out and unused setup codes. Until then they stay in their tables, ignored.
- The setup script needs the food bank settings in the database, for the setup code lifetime. On a real install the settings have to go in first. For now, only the sample data adds them.

Step 4, items and stock, also on 6 Nov. How it works is in stock.html.

**A count is what's on the shelf. The server takes off what's booked but not packed yet.**
Booked items stay on the shelf until they're packed, but they're already promised. So 8 tins on the shelf with 2 booked leaves 6 to book. Packed items are in bags, not on the shelf, so they're left out either way. This makes a count right even while booking is open, so nobody has to remember when counting is safe. If fewer are on the shelf than were booked, stock stays at 0 (I4) and the volunteer is told how many bags will need a substitute.

**A count locks the variety's row first.**
A student booking the same food at the same moment waits until the count is saved, then takes their one off the new number. Without the lock, the count could overwrite the booking and promise the same tin twice. A test does exactly that on two connections. It fails without the lock (5 left instead of 4) and passes with it. The first version of that test passed both ways, because the count happened to equal the old stock, so it was changed.

**One way to change stock: count the shelf.**
There's no "+12 donated" button. One number to type, the number on the shelf, means the stock can't drift away from what's really there. A donation is shelved, then counted.

**Each variety remembers when it was last counted, and by whom.**
The stock page marks food not counted since the last pickup ended (that day's no-show time, when everything is settled). Volunteers can show only that food, to count what's needed before booking opens (I8). A database rule keeps the time and the person together.

**Any staff member can count, add food, choose tags, and hide or show food. Only the coordinator adds categories and tags, and fixes names.**
Rule I8 says volunteers or the coordinator update the items and stock counts, and donations arrive while volunteers are there. Categories and tags shape what students see and filter by, so one person keeps them tidy (R3). A typo in a name is fixed by the coordinator, and bookings show the new name because they point to the row.

**A new item always comes with its first variety.**
An item with no varieties would show students nothing. If there's only one kind, the variety can share the item's name.

**A count above 999 is refused.**
It catches a typo like 1000 for 10, which would let far too many students book.

**Names are unique ignoring capitals, decided by the database.**
The server tries to save and turns a refused name into "There's already an item called Pasta. Add a variety to it instead." Even two people adding Pasta at the same moment get that answer. A test found a bug here: the new name was set before the savepoint, so a refused rename broke the whole request. The name is now set inside the savepoint.

**Extras with none left aren't shown to students.**
Rule E2 shows today's extras as "may be available". An extra counted at 0 isn't available, so it's left out. On the staff page, extras show "10 left" instead of "can be booked", because they aren't booked online (E1).

**The message type the person sees moved to its own file, app/problems.py.**
Accounts and stock both need "something you can fix", like a taken name. The accounts code keeps its own kinds, like a wrong password, on top of it.

Step 5, slots, holds and booking, also on 6 Nov. How it works is in booking.html.

**Pressing Book is one transaction, as planned in tables.html (part 6).**
Lock the slot, check the hold, check the rules again, check the food, take a place, take the food off stock (lowest id first), save the booking, let go of the hold. If any step refuses, nothing is saved: the place, the food and the hold stay as they were, and the student's list stays on the page.

**Locks are always taken in the same order: the slot, then the student's hold or booking, then the food from the lowest id up.**
Booking, cancelling and holding all follow it, so two of them can never wait for each other forever (a deadlock). Three tests run two connections at the same moment: two students holding the last place, two students booking the last tin, and one student pressing Book twice. The first two were checked to fail with their lock taken out.

**Holds count against the places shown to everyone.**
A time being held by someone choosing food shows as taken, so nobody chooses it and then gets refused. A hold that has run out counts as free straight away, so nothing has to delete it on time.

**Holding the same time again adds no time.**
Otherwise a student could keep a time forever. Holding a different time lets go of the first one, so each student holds one at a time (S8).

**The countdown starts from the server's number of seconds left.**
A phone with its clock wrong would otherwise count down wrong. The server decides anyway: Book after the time is up is refused.

**Booking codes look like K3P: letter, digit, letter.**
No I, L or O, and no 0 or 1, so nothing is misheard at the counter. The pattern can't spell a word. That's 4,232 codes per day, and the database keeps each one unique within its day (P4).

**The pickup gap counts the latest of: the last pickup on the student's account, a picked-up booking, and (if the setting is on) a no-show.**
In calendar days in Newfoundland (F1). The account's date also covers walk-ins, which come in step 7, and outlives booking details deleted after the retention period.

**Every refusal says why, and what to do.**
Like "Booking for Monday, November 9 opens Sunday, November 8 at 5:00 p.m.", "You cancelled your booking for Monday, November 9, so it can't be booked again. You can book a later day." or "Sorry, Chunk chicken has just run out. Choose something else." The rules are checked before the hold and again at Book (S8).

**A held time that's gone answers 410, and a change while choosing answers 409.**
The page goes back to choosing a time on 410, and shows the page as it is now on 409. It decides by the number, not by reading the words, so rewording a message can't break it. Pressing Book twice is a 409 that names the booking's code.

**A student's addresses never take a booking id.**
/api/my-booking, /api/holds and /api/my-booking/cancel always mean the logged-in student's own. Nobody can see or cancel someone else's booking by changing a number in a request.

**The page only offers substitutes that are in stock.**
The server allows any shown food that isn't an extra or already on the list (U2). Offering one at 0 would be a substitute that can't fill a gap.

**Pickup days and food now include their ids.**
The booking page needs to say which time and which food. Ids aren't secret: the server checks every request.

## 2026-11-07

**A page that explains the whole project so far: project-so-far.html.** (The user asked for it.)
Read it first. It explains what we're building, how the pieces fit, what each step added, and links to the step pages.

Step 6, packing and substitutes. How it works is in packing.html.

**The refill rule (U4) is one function with no database: `refill()` in app/services/packing.py.**
It takes the booked food, what's missing and the substitutes, and says what happens to each substitute: use it, or skip it and why. With no database it can be read on its own, and the tests check it against the two examples in how-it-works.html, word for word.

**Nothing is saved until Packed. After each tap, the page asks the server for the plan.**
"None on the shelf" and "Found it" only change the page. After each tap, the page sends what the volunteer has found so far to `/plan`. The server works out the refill and the sticky note and saves nothing. So a wrong tap is undone by tapping again, and the rule lives in one place, on the server. Why not save each tap: undoing a saved "none on the shelf" would need the stock number it replaced, and nobody knows it any more.

**Pressing Packed is one transaction. It locks the booking, then the food from the lowest id up.**
It works the plan out again with the food locked. If the plan no longer matches what the page showed, Packed is refused with 409, and the page shows the new plan. That happens if another bag took the last rice, or someone counted the shelf. Two tests run on two connections at the same moment. In the first, two volunteers want the last rice. Without the food lock, both bags got it. In the second, Packed is pressed twice. Without the booking lock, it went through twice. Both tests fail with their lock taken out and pass with it in.

**"None on the shelf" sets that food's stock to 0 and marks it as ran out until someone counts it.**
The shelf has none, so nobody else can book it. The mark (`varieties.ran_out_at`) flags every bag still to pack that has this food (U7). The stock page also lists the food as needing a count. Counting the shelf clears the mark, because a count is what's really there. Packing doesn't change when the food was last counted.

**The flag reaches the queue within 30 seconds.**
The queue asks the server again every 30 seconds. When a volunteer opens a flagged bag, the food that ran out is already marked missing, so nobody searches the shelf for it again. If there is some after all, they tap Found it.

**Packing is allowed from the booking close time until the no-show time.**
K1 says volunteers pack after booking closes and before pickup starts. Before booking closes, students can still cancel, so the list isn't final, and packing is refused. After pickup starts, packing is still allowed. A bag that's late can then be packed while the student waits, because only a packed bag can be picked up (B2). At the no-show time, the day is over.

**Each substitute fills one gap, and gaps are filled in the order the volunteer found them.**
Any substitute can fill any gap (U4), so the order only decides which line of the sticky note says what. Filling in that order keeps the note's lines the same when another gap is found.

**"A second of the same item" means more of that item than the per-item limit.**
With the sample limit of 1, that's exactly what U4 says. Food that's missing isn't in the bag, so steel-cut oats can replace quick oats. That's the last line of example 2 in how-it-works.html.

**A hidden substitute is skipped, the same as one with none left.**
Hidden means the food bank stopped getting it.

**A substitute is skipped when its stock is 0, even if some are on the shelf.**
Stock counts only what no other bag is waiting for. The last tins on the shelf are promised to bags still to pack, so a substitute can't take them (U3).

**Each bag remembers who packed it, what was missing, and which substitute replaced what.**
Migration c250b0a6f9de adds `bookings.packed_by_staff_id`, `booking_items.missing`, `booking_substitutes.replaces_variety_id` and `varieties.ran_out_at`. It also adds three database rules:
- a packed bag always names who packed it
- `missing` is between 0 and the number booked
- a substitute can only replace food booked in the same booking (a foreign key on the pair)

So the sticky note can be shown again later, and the counter in step 7 can see what a bag is short.

**A gap nothing could fill goes on the note as "Black beans → choose at the counter".**
U6: the student chooses from the shelf at pickup. Step 7 records what they chose.

**Open questions for the user:**
- Packing is allowed until 6 pm, not only until pickup starts at 3:30, so a late bag can still be packed. Is that right?
- A packed bag can't go back to "to pack" (B2 has no such move). If someone presses Packed by mistake, nothing can undo it yet. Should a volunteer be able to undo Packed before pickup?

**Left for later steps:**
- The counter (step 7) shows a packed bag's sticky note, and records what a student chose for a gap (U6).
- A no-show (step 8) or a closed day (step 9) puts a packed bag's food back on the shelf. That means what was really in the bag: the booked food minus what was missing, plus the substitutes that went in.

**The user's answers to the two step 4 questions (7 Nov).**
- Volunteers can add categories and tags, and fix names, the same as the coordinator. This replaces the 6 Nov split. Volunteers are the ones at the shelf when a new kind of food arrives, so they shouldn't have to wait for the coordinator. Every stock address now needs a staff login, not a coordinator one. The stock page asks people to check the list first, so there's only one of each, and the database still refuses a name that's taken (ignoring capitals). R2 in CONSTRAINTS.md now says so.
- An extra with none left isn't shown to students. That's how it was built on 6 Nov, so nothing changes.

**The user's answers to four more questions (7 Nov).**
- **Packing goes on until the no-show time**, as built. K1 now says a bag that isn't packed when pickup starts can still be packed until 6 pm.
- **A volunteer can undo Packed on the wrong bag, until it's handed over.** This adds the move packed → booked to B2. Undo Packed puts the substitutes that went in back on the shelf (their stock goes up by one). The booked food stays promised, so its stock doesn't change. "Ran out" marks stay, because the shelf really had none. The undo is logged with who did it (`undid_packed`), like other fixes (B6). It's refused once the bag is picked up, after the no-show time, and on a bag that isn't packed. The page asks "Undo Packed on bag K3P?" first, because one tap shouldn't undo someone's work. It locks in the same order as Packed: the booking, then the food from the lowest id up.
- **A walk-in who hasn't reached the pickup gap is refused, with no override.** In the user's words, they can take only once in 28 days. W1 now says so, and the question is off the list for the food bank. Step 7 builds it.
- **Students see exact counts, like "6 left".** As built since 4 Nov. The question is off the list for the food bank.

Step 7, the counter, also on 7 Nov. How it works is in counter.html.

**The counter is open on a pickup day from the booking close time until the no-show time, for both lines.**
Bags are packed from 12 pm, and only a packed bag can be handed over, so handing over can't start earlier. Walk-ins take only what nobody booked (stock already leaves out booked food), so they could start any time. They use the same hours so the counter has one rule. At the no-show time the day is over. On any other day the page says when the next pickup day is.

**Handing over a bag: the code first, then the card, typed once.**
The student says their code, the volunteer finds the bag, then types the number on the MUN card. The server checks the card matches the booking (P5), with a constant-time comparison of the keyed hashes. A typo just doesn't match, so typing it once is enough here. The refusal never repeats the number (P10): "That card doesn't match bag K3P. Check the code and the card. Don't hand over the bag until they match."

**A walk-in's card is typed twice.**
There's no booking to compare it with, so a typo would record the walk-in under someone else's number and block them for 28 days. It's the same reason as at account setup.

**A first-time walk-in gets an account made for their card.**
CONSTRAINTS.md says a new student can take food as a walk-in on their first visit. The pickup gap needs an account to count from. The page suggests giving them a setup code if they want to book online.

**A walk-in who booked for today is sent to their bag instead.**
"They booked for today: bag K3P, at 3:40 p.m. Hand over that bag instead." Their food is already packed for them.

**W4: a walk-in with a booking for a later day is served only once the volunteer confirms the booking is cancelled.**
The page shows the booking and a checkbox, and Record stays greyed out until it's ticked. The booking's place and food go back for someone else, and its cancel reason is `walk_in`.

**When a bag is short, the student chooses from the shelf, up to the number of gaps, within the same limits.**
U6. The per-item limit counts what's already in the bag, so a student whose bag has quick oats can't choose steel-cut oats as well. They may choose fewer, or nothing.

**Extras are one of each extra item, and the database keeps this too.**
As planned in tables.html. The new `counter_items` table copies the item and is_extra onto each row, and two links on pairs, (variety, item) and (item, is_extra), make sure the copies are right. Then a unique rule on (booking, item) where is_extra holds "one bread" even if the code had a bug. Two new unique rules on varieties and items let those links exist.

**One table for everything handed over that wasn't in a packed bag: `counter_items`.**
Extras, a student's choice for a gap, and everything a walk-in takes. Each row belongs to one booking or one walk-in (a CHECK, like sessions). Why not three tables: they'd be the same columns three times. Walk-ins get their own table, `walk_ins`, because they have no slot and no code. A booking would need half its rules switched off to hold one.

**Locks now start with the student: the student, then the slot, then the hold or booking, then the food.**
A walk-in and an online booking for the same student at the same moment could both pass the pickup gap, because each reads the other's change only after it's saved. Book now locks the student first, as the counter does, so they take turns. A test runs them on two connections with different food, so only the student's lock can make Book wait. With the lock taken out, the booking went through and the test fails.

**A picked-up bag shows what was given at the counter too.**
Found in the browser check: after the handover, the bag listed only what was packed, not the rice chosen for the gap or the bread.

**The setup code page moved to /counter/setup-code.** /counter is now "Hand over a bag", and a small menu links the three counter pages.

**Left for later steps:**
- Fixing a mistake afterwards (B6: no-show ↔ picked up) comes with no-shows in step 8.
- Old walk-ins and counter items are deleted after the retention period with the bookings (P7, step 8).

**Open question for the user:** the counter is open 12 pm to 6 pm on pickup days, walk-ins included. Should walk-ins only be served during pickup hours, 3:30 to 5:30?

**Food is shown as cards, each with a photo of the item.** (The user's request, 7 Nov.)
One photo per item, shared by all its varieties: one photo of oats for quick oats and steel-cut oats. Students see the cards on the home page and when choosing food, and the counter's shelf uses the same cards. An item with no photo shows a simple drawing of a bowl.

**Photos are kept in the database, in their own table, `item_photos`.**
Any staff member can add, change or remove one on the Stock page, so the food bank can use its own photos. Why the database and not files on the server: one place to back up, and nothing extra to set up when it's hosted. Why a table of its own: reading the food list never loads the pictures. Database rules keep the type to JPEG, PNG or WebP and the size to 2 MB.

**A photo is checked by its first bytes, not by what the browser says it is.**
Only real JPEG, PNG and WebP pictures are kept. An SVG "picture" is refused, because it can carry a script.

**The browser shrinks a photo before sending it.**
Phone photos are often 3 to 5 MB. The Stock page redraws it at most 800 pixels wide as a JPEG. That also drops the hidden details phones add to photos, like where the photo was taken.

**A photo's address carries the time it was saved, like `/api/items/3/photo?v=1762700000`.**
So browsers may keep a photo for a year, and still fetch a new one the moment it changes. Every other `/api` answer is still never kept (`no-store`).

**The sample food has free photos.**
Found through Openverse and Wikimedia Commons, cropped to 640×480 and about 40 KB each. Who took each one is in `backend/app/sample_photos/CREDITS.md`. `python -m app.add_sample_photos` gives an older database its sample photos, without replacing any photo already chosen.

**Better photos for seven items, and canned food shows a can.** (The user's request, 7 Nov.)
New photos for oats (a pile of rolled oats), peanut butter (an open jar), cooking oil (bottles of oil), pasta (dry penne), rice (a bowl of dry rice), canned tuna (a can of chunk light tuna in water) and canned chicken. The first set was all public domain, and that set had no cans at all. So now some photos are CC BY: free to use as long as the photographer is credited, which `CREDITS.md` does. There is no free photo of a can of chicken anywhere we looked (Openverse, Wikimedia Commons), so canned chicken shows a plain can with its label out of view. A volunteer can take a photo of the real can and put it in on the Stock page.

## 2026-11-09

**Walk-ins are served only during pickup hours, 3:30 to 5:30 pm with the sample hours.** (The user's answer to the step 7 question.)
W3 in CONSTRAINTS.md now says so. Walk-ins start the moment pickup starts and stop the moment it ends, like booking opening and closing on the dot. Handing over a booked bag keeps its hours, 12 pm to 6 pm: a student who comes late, at 5:45, still gets their bag, because a booking waits until the no-show time. The Walk-in page says when walk-ins are served, and its Check button stays greyed out outside those hours.

**Each pickup day keeps its own pickup hours: `pickup_starts_at` and `pickup_ends_at` on `pickup_days`.**
They're copied from the weekly hours when the day is made, like the day's booking and no-show times. Why: changing the weekly hours never moves a day that's already made, with its slots. Why not read the weekly hours each time: the walk-in hours of a day already made would change, but its slots wouldn't. The migration gave the four days already in the working database the hours of their weekday.

**The database keeps a day's times in order: booking closes, pickup starts, pickup ends, no-shows.**
Three new rules. Booking must close before pickup starts, because bags are packed in between (K1). No-shows come after pickup ends, otherwise the last slots would be no-shows before their time came. The old rule "no-show after booking closes" follows from the new three, so it could never be the only rule broken, and it was dropped. For step 9: the coordinator's settings page has to check these too. If the settings and the weekly hours don't fit together, making a new day is refused.

**Step 8, the jobs: one script, every 15 minutes, that does whatever is due.** (Explained in jobs.html.)
`backend/app/jobs.py`, run with `python -m app.jobs`, or by Windows Task Scheduler through `backend/run_jobs.cmd`. In order: make pickup days, no-shows, delete old booking details after saving their totals, delete the old activity log, delete quiet accounts, tidy up. Each job looks at what's due now, not at when it last ran, so a missed run is caught up by the next one and a second run does nothing. Only one run at a time, kept by a PostgreSQL advisory lock. Each no-show, each day's deletion and each account deletion is its own short transaction, so nobody booking waits long. A failing job doesn't stop the others, and the script then ends with an error. It prints only numbers, and a database error is printed without its detail lines, which can show a row's values (P10).

**No-shows give back what was really in the bag.**
A bag never packed gives back what was booked. A packed bag gives back the booked food that was on the shelf plus the substitutes that went in. The no-show time saved is the day's, even if the job runs late. A closed day has no no-shows (B3 updated): closing a day will cancel its bookings in step 9. The job locks the student, then the booking, then the food, like the counter. A test runs Hand over at 5:59 against the job at 6:00 on two connections. With the booking lock taken out, the job tried to make a picked-up bag a no-show and the test failed.

**B6 fixes are their own page: Counter → Fix a pickup.**
It lists the days that are over and still have bags on record, with each day's no-shows and picked-up bags. Fixes start at the no-show time (B6 updated). To picked up: the bag's food comes off the stock count again (stopping at 0), the pickup gap counts from that day, and it's recorded as picked up by whoever fixed it, at the time of the fix. A bag never packed can't be fixed to picked up. To no-show: the bag's food goes back, and so does anything given with it at the counter, whose rows are deleted because it didn't happen. The pickup gap then counts from the last real pickup still on record. Both are logged (`fixed_no_show_to_picked_up`, `fixed_picked_up_to_no_show`). The page says when booking opens for the next pickup day, the time to fix by. Found in the browser check: after a fix, the "Are you sure?" box stayed open and asked the opposite question. Fixed.

**After the retention period, a day's totals are saved, then its details deleted, in one transaction (P7 updated).**
Two new tables, `weekly_totals` (picked up, walk-ins, no-shows, cancelled) and `weekly_item_totals` (how many of each item went out), by week starting on Monday. Why save them just before deleting, not every evening: until then they can be worked out from the details, and a B6 fix changes them by itself. Each day is either in the details or in the totals, never both, so step 9 can add the two together. Why by week: the coordinator sees weeks (P12). Why by item, not variety: what a food bank orders by. The day's row is locked first, so two runs can't count a day twice. Deleted: bookings with their food, substitutes and counter food, and walk-ins with theirs. Kept: the pickup day and its slots, which say nothing about anyone. Details are deleted once 90 days have passed in St. John's: Monday 9 November 2026's on Monday 8 February 2027. The activity log goes after the same 90 days (choice G).

**P13: an account with no pickup for a year is deleted, with its logins and setup codes (P13 updated).**
A year is 365 days, counted from the last pickup, or from when the account was made (in Newfoundland time) if it never had one. Kept while it has a booking or walk-in on record, or a setup code that hasn't run out: someone is using it. Each account is locked and checked again just before it's deleted, so a student pressing Book at that moment keeps their account. Log lines about them stay until the log's own 90 days, without saying who.

**Tidying up deletes what ran out:** logins, setup codes, wrong tries older than the 15-minute window, and holds once their pickup day is over (not as soon as they run out, so a student is still told "your time ran out").

**Pickup days are made two weeks ahead, from tomorrow.** A day already made is never touched, even a closed one, and today is never made because its booking would already have opened. Why two weeks: settings changes reach new days within two weeks, and the coordinator can close a day up to two weeks ahead. The first run on the working database made Thursday 19 and Monday 23 November.

**A known limit, listed in CONSTRAINTS.md:** a fix to no-show sets the pickup gap from the last pickup still on record. If the only earlier pickup is older than 90 days, the year rule counts from when the account was made, so the account can be deleted early. Rare.

**Open questions for the user:**
- Run the jobs every 15 minutes on the laptop with Windows Task Scheduler, against the working database?
- Two weeks ahead for pickup days, as built?

## 2026-11-10

**Step 9, the coordinator: four pages under one Coordinator menu.** (Explained in coordinator.html.)
Pickup days (`/coordinator`), Weekly totals, Settings, and Volunteers, which moved to `/coordinator/volunteers` (the old address sends you on). Only the coordinator can use them (R3), and the server checks every request. Every change is logged with who made it: `closed_day`, `reopened_day`, `moved_booking_times`, `changed_settings`. The activity log got a `pickup_day_id` column to say which day (migration d19b90ad39dc, applied to the working database).

**Closing a day (S7) cancels every booking still to come, packed or not, and puts back what was really in each bag.**
The same `packing.bag_contents()` as no-shows and walk-ins: a packed bag gives back the booked food that was on the shelf plus the substitutes that went in. Each place in its slot goes back. The reason is required, up to 200 characters, because students see it. Bags already handed over and walk-ins already served stay. A day can be closed until its no-show time. Why cancel packed bags: nobody can collect them, and cancelled, their food is counted for the next day. Why cancelled and not no-show: nobody failed to show, and a no-show can count toward the pickup gap.

**Closing locks the day, then all its slots, then its bookings, then the food.**
Book locks the slot before it looks at the day, so a student pressing Book while the day closes either finishes first, and is cancelled with the others, or waits and then sees the day is closed. Both cases are tests on two connections. With the slot lock taken out of closing, both failed (a booking stayed "booked" on a closed day). Book and Hold now read the day again after locking the slot (`_day_as_it_is_now`), so they never use an old copy. Why lock the slots and not make Book lock the day: Book already locks the slot, and every booking would pay for a lock needed a few times a year.

**A closed day can be opened again only if closing it cancelled no bookings, and it isn't over.** (Decision made by Claude, flagged to the user.)
A student can't book the same day twice (the one-booking-per-student-per-day rule, S6). Opened again, the students whose bookings were cancelled couldn't book it, while everyone else could take their places. Why not bring the bookings back: their food and times may be gone. Instead, the Close button says how many bookings it will cancel before anything happens.

**A date further ahead, up to a year, can be closed before its day is made**, like the Christmas break. The day is made from today's settings, then closed. The jobs never touch a made day, so it stays closed. A non-pickup weekday, today or the past is refused.

**Moving one day's booking times (S9) is allowed only until booking closes.**
After that, volunteers are packing, and opening booking again would let students cancel packed bags, which cancelling was never built for. The new close time must still be to come, and no later than the pickup start (K1). The page's date-and-time boxes send St. John's time with no time zone, and the server reads them that way (T1).

**The settings page saves everything at once, and checks the rules between settings with a sentence for each.**
Each box on its own: a whole number in a range, with its own message ("Enter a whole number from 5 to 120."); the top of each range catches slips like 2800 for 28. Between boxes: most of one item ≤ the item limit; details kept at least as long as the pickup gap; same-day booking opens before it closes; booking opens at most 13 days before (days are made 14 days ahead, so a day must exist before its booking opens); at least one pickup weekday; for every pickup weekday, booking closes by the time pickup starts, pickup ends by the no-show time, and the hours hold at least one slot. Why save at once: the rules are between settings, so changing two related boxes one at a time would be refused halfway. Day-making settings reach only days made from now on, as decided in step 8; the page lists the days already made.

**Weekly totals: the saved weeks plus the days still on record, newest first, with any number under 5 sent as "fewer than 5" (P12).**
A day counts once it's over, at its no-show time. Each day is in either the saved totals or its details, never both (step 8), so the two add up. Hidden on the server, so the real number never reaches the browser. 0 is hidden too: P12 says any number under 5, and showing 0 would make "fewer than 5" mean 1 to 4. Food is listed biggest first, then the small ones A to Z, so their order says nothing. Weeks with no bookings and no walk-ins aren't listed. Cancellations include those from closed days.

**Students whose day was closed are told on their booking page**, with the reason, until that day is over (`closed_day` in `/api/my-booking`). We still can't contact them any other way (known issue).

**Found by the tests and the browser check:** two settings messages ended in "p.m.." (fixed); after closing a day, its Close form stayed open (fixed: a form closes itself once its change is saved); the pickup hours boxes spread across a wide screen (fixed). 493 tests pass.

**Open questions for the user:**
- "Students per slot" and other day-making settings reach only new days, up to two weeks later. Fine, or should a change also reach days whose booking hasn't opened?
- A closed day that cancelled bookings stays closed. Agree?
- 0 shows as "fewer than 5". Agree?
- Still open from step 8: Windows Task Scheduler every 15 minutes, and two weeks ahead.

**Later on 10 November, the user's answers to the open questions:**
- **A closed day that cancelled bookings stays closed** (as built).
- **0 shows as 0 on Weekly totals; 1 to 4 show as "fewer than 5"** (P12 updated). Nobody can be picked out of nobody, and "0 no-shows" is useful to know. Built: `shown()` in routes/totals.py, with a test for 0, 1, 4, 5 and 12.
- **The jobs are run by hand.** No Windows Task Scheduler task.
- **Pickup days are made one week ahead, not two** (`DAYS_AHEAD` is 7). So settings changes reach new days within a week. Booking can open at most 6 days before a pickup day, so a day is always made before its booking opens. Dates further ahead can still be closed from the Pickup days page, which makes them first. Days already made in the working database (up to Monday 23 November) stay as they are.
- **Students per slot also changes on days already made, until their booking opens** (the user's answer to the last question). It's raised in a rush, when many students need food, and a week is too long to wait. Only days whose booking hasn't opened: on an open day, students may be holding or booking a time right then. A time never gets fewer places than are already booked in it (possible on a day whose opening was moved later, S9), so the database's "not over capacity" rule never refuses the save. The Settings page lists the days that changed. The other day-making settings still reach only new days. 497 tests pass.

**Accessibility check (10 November), the first item of "Before going live".**
How: axe (an automatic checker for WCAG 2.1 A and AA, the usual accessibility standard) ran on every page and stage, as a visitor, two students, a volunteer and the coordinator, in light and dark. A keyboard-only run booked a pickup from login to "Your booking" with Tab and Enter. Every page was loaded at 320 pixels wide (the same as 400% zoom on a laptop).
Found and fixed:
- **Text too faint (colour contrast)**, 8 kinds. Dark mode's muted grey is a little lighter (#a7b3c4), so it reads on grey chips too. The selected menu item uses a darker blue in light mode (`--blue-on-bg`). Food that's out of stock no longer fades its whole row with opacity: only its name goes grey, so "Out of stock" and the tags stay readable.
- **The booking countdown was a live region** (`role="status"`), so a screen reader would read out the time every second. Now the clock is quiet, and a hidden line speaks only at the start and at 5, 2 and 1 minutes left.
- **A screen reader wasn't told when a page opened, and every tab was called "Campus Food Bank".** New `PageHeading.tsx`: each page's heading names the tab ("Pickup days · Campus Food Bank") and takes the focus when the page or a booking stage opens, but only when nothing else has the focus, so it never jumps out of a box someone is typing in.
- **The Stock page scrolled sideways on a small phone.** The hidden photo pickers were full width: the rule for all boxes (width 100%) beat the "visually hidden" rule. That rule now always wins.
Not done: a real screen reader (NVDA) and real users. Automatic checks find only part of what matters.

**A one-command demo (10 November), for showing the project to someone.**
`backend/app/demo.py`, run with `python -m app.demo` from `backend/`, then open http://localhost:8000. It shows every page with something on it, without anyone having to book, pack and hand over first.
- **It uses the test database, never the working one.** The tests empty the test database on every run anyway, so nothing is lost, and no new database (which needs the PostgreSQL admin password) has to be made. It refuses to start if the two addresses are the same.
- **Its clock is set to the coming Thursday at 4 pm and runs on from there**, the same way the tests stop the clock (`get_now`). At 4 pm packing, the counter and walk-ins are all open. The story is made through the real rules (book, pack, hand over, no-show, move booking times), not by writing rows straight into tables, so the demo can't show a state the system itself could never reach.
- **Made-up students only**: ID numbers 202300001 to 202300006, one shared password, printed at the start. Alex is the coordinator, Sam a volunteer.
- **It serves the built website itself** (`frontend/dist`, made by `npm run build`), so one command is enough. Only the demo does this: where the real site is hosted isn't decided yet.
- Nothing runs the jobs script in the demo, so the 6 pm no-shows aren't marked unless it's run by hand.
Also: `app.sample_data` now makes the same week of pickup days the jobs script makes (it made 4 days, from before the "one week ahead" answer), and its filling part is shared with the demo.

## 2026-11-11

Found while walking through the system from an empty start (Alex, Sam and one student, Wednesday 4 pm to Thursday 6 pm). The two ideas below are Prakash's, from packing bag G6M.

**Each line on the packing page has a "Picked" button, and Packed waits until every line is Picked or Out of stock.**
The volunteer taps Picked as each thing goes in the bag, and the line turns green ("In the bag"). A substitute the plan puts in gets one too. Until every line is ticked, the bottom of the page says "2 lines still to tick, then press Packed" and Packed can't be pressed. If a substitute was Picked and the plan then stops needing it (the booked food turned up after all), its line says "Not needed now: take it out of the bag" with a Taken out button, and Packed waits for that too. Picked is only on the page and is never sent to the server, like the Out of stock taps before Packed.
Why: with only an Out of stock button, the page showed what was missing but not what was already in, so a volunteer packing several bags had to remember. Why Packed waits: the point is that nothing gets forgotten, and one tap per line is cheap next to a student going home without their rice. Why not saved on the server: it changes no stock and no record, so there is nothing to save or undo. (Claude chose "Packed waits"; Prakash can change it to just a reminder.)

**"None on the shelf" is now "Out of stock" on every page volunteers see.**
Also "Wasn't on the shelf" on a packed bag, the hint on a flagged bag ("A volunteer marked this out of stock at 12:26 p.m.") and the Stock page's ran-out line. Why: the shorter, everyday words. Only the words changed: the database and the addresses still say `not_on_shelf`, `missing` and `ran_out_at`, and the server's one message about it now says "out of stock". Older sections of this file keep the old words.

**Running the jobs on a timer is the hosting team's job, not the app's or the coordinator's.**
From what-could-go-wrong.html, problem 1: if nobody runs `python -m app.jobs`, no new pickup days are made, uncollected bags never become no-shows, and old data isn't deleted. Claude suggested a red "the jobs last ran 3 days ago" warning on the coordinator's page. Prakash said no: servers come with schedulers (cron, or a hosting service's scheduled jobs), and whoever runs the server schedules it and watches it. The coordinator runs the food bank, not the server. So the app's part is to make the jobs easy to schedule, which they already are (step 8): one command, safe to run twice at once, catches up after a missed run, error code 1 on failure. The handover notes (README) will say "run it every 15 minutes". The demo on Prakash's laptop keeps running it by hand (decided 10 November).

**Backups come from the cloud it will run on. No backup script of our own.**
From what-could-go-wrong.html, problem 2: nothing copies the database today. Prakash plans to run the system on a cloud, not on a laptop, and cloud databases make backups themselves, so a script of our own would be thrown away. The one thing their database backups don't cover is the secret key (`SECRET_KEY`): it isn't in the database. On the cloud it goes in the provider's secrets setting, kept apart from the database and its backups, because the key and the database together let someone work out the ID numbers. The demo has made-up data only, so it needs no backup.

**There can be several coordinators. A coordinator makes a volunteer a coordinator on the Staff page (R3 updated).**
From what-could-go-wrong.html, problem 3: with one coordinator, nobody could close a day in a snowstorm if Alex was ill, and a new coordinator had to log in as "Alex". Prakash chose A: several coordinators. How it works:
- To add a coordinator, add them as a volunteer, then press **Make coordinator**. Same account, same password. **Make volunteer** goes back. Both ask first, and both are logged (`made_coordinator`, `made_volunteer`).
- A coordinator can give any **other** staff account a new setup code, switch it off or switch it on, coordinators included. So a new coordinator can switch off the one who left.
- **Nobody can change their own account on the Staff page.** Their row says "That's you" and has no buttons; the server refuses too. Why: a coordinator can't switch themselves off by mistake, and the one doing the change always stays a coordinator, so there is never none. Their own forgotten password is reset by another coordinator, or by the setup script on the server.
- **A switched-off volunteer can't be made a coordinator.** Switch them on first: that gives a new setup code, handed over in person, so it really is them.
- **Two coordinators changing each other at the same moment take turns.** Without a lock, Alex makes Jordan a volunteer while Jordan makes Alex one, both checks pass, and nobody is coordinator. Both accounts are locked, lowest id first, and the one acting is checked again after the lock: the second is refused with "You're not a coordinator any more" (403). A test runs this on two connections; with the lock taken out, it fails.
- Someone made a volunteer loses the coordinator pages on their next click, because every request reads the role from the database. They stay logged in, as a volunteer.
- The setup script still only makes the **first** coordinator, or gives an existing coordinator a new code.
- The page is now called **Staff** (it was Volunteers) and lists coordinators first. The role is under each name rather than in its own column, so the table fits a 320-pixel phone. The web addresses still say `/api/volunteers`, to keep them stable.

## 2026-11-12

**The stock number is optional. Most food is just "In stock" or "Few left". Only food worth sharing out exactly is counted (I1, I6, I8 updated).**
From what-could-go-wrong.html, problem 5: a count *sets* the number, a no-show *adds* the bag's food back, so food counted after 6 pm and before the jobs ran was counted twice. Prakash's idea went further: volunteers don't know exact quantities and don't have time to count, so drop the numbers and let staff mark food "few left". Claude pointed out what that loses: with no numbers, 30 students can book 12 rice, and 18 bags go out without it. Substitutes soften that, but the booking still promised rice. So the two were combined. Prakash chose **optional numbers**, and **any volunteer** can mark food, not only the coordinator.
- Each variety has three choices on the Stock page: **In stock**, **Few left** and **Out of stock**, plus **Count it** for a number. In stock and Few left save no number (`varieties.stock` is NULL). Out of stock is a count of 0.
- Food with no number can be booked by any number of students. Booking, cancelling, packing, the counter, no-shows, fixes and closing a day take nothing off and put nothing back for it. So it can't be counted twice. `Variety.has()`, `take()` and `put_back()` in `models/food.py` do this in one place.
- Food with a number works as before: "6 left", and nobody can book it at 0.
- Students see "In stock", "Few left" (amber), "6 left" or "Out of stock". At the counter it's the same.
- When a packer taps Out of stock, the food becomes 0 (and "few left" goes), so nobody else books it, and other bags with it are flagged (U7). Tapping In stock, or counting, takes the flag off.
- "Few left" is only for food with no number (database rule `ck_varieties_few_left_only_without_a_number`): with a number, students see "3 left" anyway. A count clears it.
- `stock` has no default now: food added without a number has none. Bug found by a test: with the old default of 0, SQLAlchemy left out the empty value and the database saved 0, which quietly turned "no number" into "out of stock".
- Adding food: the count box is optional, and empty means In stock.
- The Stock page only lists as needing checking: food marked out of stock while packing, and food with a number counted before the last pickup ended. Food with no number never needs counting.
- The sample food now has mostly no numbers, two foods marked Few left, and numbers only on a few (peanut butter, gluten-free food, chicken, chickpeas).
Why not no numbers at all: overbooking scarce food. Why not numbers for everything: the counting work, and the double counting. What's left of problem 5: food with a number counted in the minutes before the jobs run, listed under Known issues. Food bank question 13 now only matters for that.
Checked: 525 tests (16 new); in a browser on the demo the three buttons, counting, the student's food page and the counter-style notes, with axe in light and dark (no problems) and a 320-pixel screen.

**Food someone else marked out of stock needs one look on every bag (U7 updated).**
From what-could-go-wrong.html, problem 6: when Sam can't see the peanut butter (it's behind the rice) and taps Out of stock, every other bag opened with it already marked, and since the Picked change those lines counted as done. So 6 students could get a substitute while 10 jars sat on the shelf. Prakash chose A: the line still opens as out of stock (so the substitutes show at once), but it says "Marked out of stock earlier" and has two buttons, **Still out of stock** and **Found it**. Packed waits until one is tapped. Any change to the line (Found it, Out of stock, choosing how many are on the shelf) counts as having looked. It's only on the page, like Picked, so nothing new is saved. Why: one tap per bag, only for food that ran out, and a wrong tap is caught by the very next bag.
Found while checking it with axe: blue outline buttons on a red or green packing line were too faint (the red line in light mode, the green one in dark mode). They now keep the card's background. This was there before, on any Found it button.
Not changed: Found it on one bag doesn't take the flag off the food for everyone. That still needs someone on the Stock page (tap In stock, or count it).

**What-could-go-wrong problems 7 to 12, answered together.** Prakash chose A for 7, 9, 10 and 11, and to leave 8 and 12.

**7. "Sam is packing" (K2, new).** When a volunteer opens a bag to pack it, the page tells the server (`POST /api/packing/bags/{id}/start`), and the queue shows "Sam is packing (since 12:31 p.m.)", or "You are packing" on Sam's own screen. Anyone else who opens it sees "Sam is packing this bag" with **Pack it anyway** and **Back to the queue**, before any of the packing page. Pack it anyway makes it theirs. Packed and Undo clear it. Saved on the booking (`packing_started_at`, `packing_by_staff_id`, with a rule that both are set or neither).
Why A without waiting for food bank question 14: it costs nothing when one person packs, and saves a second full bag when two do. Why "anyway" is allowed: a volunteer who opened a bag and went home mustn't block it. Why the time is shown rather than the claim running out after so many minutes: the volunteer can judge "since 12:31" for themselves, and there's no number to guess.
Two volunteers opening the same bag at the same moment take turns: the booking is locked, so the second waits and then sees the first one's name. A test runs this on two connections, and fails with the lock taken out.

**8. Shared computers: left as it is.** University computers log everyone out at the end of a session. Listed under Known issues.

**9. No code? Find the bag by the MUN card (P5).** The counter page has "No code? Use their MUN card". It finds today's bag for that card (`POST /api/counter/find-by-card`, a POST so the number never goes in a web address, P10). The hand-over box then starts with that card number, since it was just typed from the card. Handing over still checks it. Why it's safe: the volunteer has the card in hand, and finding the bag shows nothing a code wouldn't. The privacy test now sends card numbers here too, and checks they never reach a log, an answer or the database.

**10. Colours on older phones.** The page colours no longer use `light-dark()`, which phones from before 2024 (iOS older than 17.5) don't understand. Light colours are set plainly, and dark ones under `@media (prefers-color-scheme: dark)`, which every phone understands. The page's own suggestion ("a plain value first, then light-dark()") wouldn't have worked: a colour variable doesn't fall back to an earlier value, the old phone would accept the light-dark() line and then fail when using it. This way old phones also get dark mode, not only light. Checked with axe in both modes; not tried on a real old iPhone.

**11. Close several days at once (S7).** "Close dates" on the coordinator's Pickup days page takes a first date, an optional last date and one reason. Every pickup day in between is closed: days already made, and later Mondays and Thursdays, which are made and then closed. Days already closed or over are skipped and listed in the answer, rather than stopping the rest. The page says how many bookings it will cancel before the button is pressed.
Each day is closed and saved on its own, with the same code as closing one day. Why not all in one transaction: it would hold one day's food locks while waiting for the next day's slots, and a student booking that next day takes those locks the other way round. The two could wait for each other forever. If one day fails, the days before it stay closed, and the answer says what was closed.

**12. "Delete my account": left as it is.** Accounts are still deleted after a year with no pickup (P13). Listed under Known issues.

Checked: 543 tests (18 new); in a browser on the demo, all four with axe in light and dark.

**The MUN look (frontend only).** A claret bar at the top with the name, the tabs (with small white icons, like the my.mun.ca portal) and the account links in one row. Claret headings with a short claret line, claret title strips on cards, and badges as a pale green or gold wash with a 3 px coloured edge (grey for full). Arial, 16 px text, 44 px tap targets, light colours only (dark mode was removed). Prakash's changes after trying it: green "places" only on days with booking open (grey before it opens and after it closes); no bar at the bottom, so the Log in page has two tabs, **Student** and **Staff** (Prakash chose this over a link in the top bar, a button under Log in, or only a bookmarked address; the tabs are links, so /staff/login still works as a bookmark); shorter words ("Re-enter password", "Code not working?"). Rejected along the way: a white portal-style header, a dark grey page, and the portal's orange, teal and blue. A style guide page (`/style-guide`) shows every colour and badge, in development only.

**Found it takes the warning off every bag (U7 updated, what-could-go-wrong problem 6's open question).** Prakash said yes. When a volunteer taps Found it and presses Packed, the page sends the food in `found`, and the "ran out" flag comes off every other bag. The food stays at 0, so students can't book it: there's some on the shelf, but nobody knows how much. A new `varieties.found_at` makes the Stock page list it as "Marked out of stock, then found while packing" until someone taps In stock or counts it. Running out again clears `found_at` and flags the bags again.
Why the stock stays at 0 rather than going back to "In stock": the food ran out once already, and an unknown amount could be booked many times over. Why it's sent with Packed rather than when the button is tapped: like every other tap, nothing is saved until Packed, so a wrong tap costs nothing.

**Packing taps survive a reload (small thing from what-could-go-wrong).** Picked, Out of stock and Found it are kept in the phone's browser (localStorage) until Packed, for up to 12 hours, like a staff login. Food marked out of stock by someone else since then is added on top, unless this volunteer already looked at it. Still nothing reaches the server before Packed. Why the phone and not the server: no new tables or requests for every tap, and it only has to help the one phone that's packing. If storage is turned off (a private window), packing still works, the taps just aren't kept.

**Counting while a bag is half packed: a warning (small thing from what-could-go-wrong).** A count now answers who has a bag with that food open ("Sam is packing a bag with this right now, so some may be in that bag, not on the shelf. Count again after Sam presses Packed."). The count is still saved: it's only ever a little low, which is the safe side. Why not exact: the server would need every Picked tick, which stay on the phone (see above).

Checked: 549 tests (6 new); in a browser on the demo, a Picked tick survives a reload, the count warning shows while Sam has a bag open, and axe finds nothing on the packing and Stock pages, at full width and 320 px.

**Accounts for trying the app that stay put.** `python -m app.dev_accounts` makes Admin (coordinator), Staff (volunteer) and student 202681309, all with the password "Password", in the working database. The demo and the tests only ever empty the test database, so these stay. Safe to run again (it sets the passwords back), and it refuses any database not on this computer, so the easy passwords can never reach a real server.

**The pickup gap is 30 days, not 28 (F1).** Prakash: a student can pick up again only 30 days after their last pickup. The sample setting, the working database, CONSTRAINTS.md and the explainer pages now say 30. The coordinator can still change it on the Settings page. Because pickups are on Mondays and Thursdays, day 30 is never a pickup day: after a Thursday the first slot is the Monday 32 days later, after a Monday the Thursday 31 days later. 11 tests changed their dates; 549 pass.

**Answers to the rest of the open list.**
- Students without smartphones: not built. They book on any computer, or come as a walk-in.
- Privacy: only the coordinator sees sensitive data. Checked every page a volunteer can open: they see bag codes, times and food, never an ID number, a name, or a list of students (P2, P3, P4 already made this so). The Fixes page shows past days' bags by code only, for fixing a wrong pickup or no-show.
- Real screen reader test: dropped. The automatic checks stay.
- The second ID box on the setup-code and walk-in pages says "Re-enter ID number".
- Food bank question 13: uncollected bags are unpacked that evening, since the slot is over. That's what the 6 pm no-show already does.
- Question 14: several people may pack, and "Sam is packing" in the queue is enough to stop two bags for one booking.
- Question 15: left for now.
- Question 16: no card, no food. A student who lost their MUN card gets a new one first. The card boxes at the counter say "Type it from the card itself. No card, no food".
- Hosting and the jobs script: later, before going live.

**Pickups from the old system count toward the 30 days (F1, switch-over).** Prakash's example: food on 12 November through the food bank's old system, a setup code on 21 November, then booking on 26 November. The app knew nothing of 12 November, so it would have allowed a second bag after 14 days. Now the "Give a setup code" page has a box, "Last pickup in the old system (if any)". The volunteer looks the student up in the old records and types the date. It's saved as `students.old_system_pickup_on`, and the pickup gap counts from the latest of that, a booked pickup, and a walk-in. After the code, the page says "they can't get food again until Saturday, December 12".
Why its own column, not `last_pickup_on`: fixing a pickup marked by mistake works `last_pickup_on` out again from this system's records, which would wipe the old date. A later code without a date keeps it, and a date in the future is refused. Saving it is logged (`recorded_old_system_pickup`). Only useful in the first month after switching over; after that, every recent pickup is in this system.
Checked: 553 tests (4 new); in a browser, the box and the message, with axe at full width and 320 px.

**The old-system question is required, and asked at walk-ins too. A late "picked up" fix cancels a booking that's now too soon.** Looking for problems like the old-system one found three more of the same kind. Prakash's answers:
- **Required (Prakash's idea).** A setup code can't be given until the volunteer chooses the date of the student's last pickup in the old system, or ticks "No pickup in the old system". So it can't be forgotten, which also covers a date typed only after the student had booked. Checked on the page first, and again by the server (both at once, or neither, is refused). Ticking the box clears and greys out the date.
- **Walk-ins.** The same question on the Walk-in page. A card the app has never seen, fed the old way 10 days ago, is now refused ("Not yet. Their next pickup can be on ..."), and the date is saved on the new account.
- **Fixing a no-show to picked up.** Example: Monday's bag was handed over but nobody pressed Hand over, so at 6 pm it became a no-show, and the student booked Thursday. Fixing Monday on Friday now cancels Thursday's booking (reason `pickup_fixed`, logged as `cancelled_too_soon`), puts its food back and frees the slot. The Fix page says "Their booking for Thursday, November 12 (bag K3P) was cancelled: it's less than 30 days after this pickup." A booking 30 or more days later stays.
- **Bookings in the old system for days after the switch:** not a problem. The old system has no online booking.
Checked: 559 tests (6 new); in a browser, both pages with axe at full width and 320 px, the "required" message, and the tick box clearing the date.

## 2026-11-13

**The food bank's real hours: Monday and Thursday, 3:30 to 7:30 pm. No-shows at 8 pm.**
Prakash gave the food bank's hours of operation: Mondays and Thursdays 3:30–7:30 pm (the samples had 3:30–5:30). So a pickup day now has 24 ten-minute times, not 12, and walk-ins are served until 7:30 (W3).
- **No-shows at 8 pm** (Claude's choice, flagged): the no-show time can't be before pickup ends (a database rule and a settings check), and 8 pm keeps the same half hour after closing that 6 pm gave 5:30.
- The sample settings (`app/sample_data.py`), and so the demo and any new install, use the real hours. The working database was changed through the Settings code, logged as Admin.
- **Days already made** (16, 19 and 23 November in the working database) were extended to 7:30 with 12 more times each, by a one-off script, since days normally keep the hours they were made with (S5). Bookings already made stayed.
- **The tests keep their own afternoon**, 3:30 to 5:30 with no-shows at 6 pm (`TEST_SETTINGS`, `TEST_PICKUP_HOURS` in `tests/helpers.py`). Why: 42 tests are written around that afternoon ("a packed bag becomes a no-show at 6 pm") and check the rules, not the food bank's hours. Rewriting them would change nothing they prove. One new test checks the real hours fit the other sample settings. 563 tests.
- The explainer pages written before today keep their 5:30 and 6 pm examples: they say "with the sample settings".

**The food bank's logo on the website.** The full logo on the home page and the Log in and Set up pages; the MUN shape alone, in white, in the claret header (its small lettering can't be read at that size, so the name stays as text); white MUN letters on a claret square for the browser tab and phone home screens (Vite's icon was still there). The logo's claret was set to MUN Claret (#862633) exactly; it was a little off (#822031), likely from compression. Checked with axe on 17 pages, at full width and 320 px.

**More sample food: 13 new kinds, 8 new items, 2 new categories.** Prakash chose from a list of what Canadian campus food banks usually stock: more cereals (bran flakes, toasted oat rings, rice crisps), instant noodles (ramen cups, rice noodles), canned beans (black, kidney), baked beans, canned corn, peas and diced tomatoes (a new Vegetables category), pasta sauce, instant coffee (a new Drinks category, counted: 10), and jam (strawberry and raspberry, under Breakfast; Prakash's choice of the two kinds).
- **"Gluten-free" only on food that really is** (Prakash). Plain single foods get it (rice noodles, beans, corn, peas, tomatoes, coffee). Food where a sauce or malt can hide wheat doesn't: rice crisps, baked beans, pasta sauce, ramen. A test checks this.
- **Corn, peas and tomatoes are separate items**, not one "Canned vegetables" item, so a student can take one of each (one of each item, I3).
- **Photos** from Wikimedia Commons, public domain, CC0 or CC BY only, cropped to 640x480, credited in `app/sample_photos/CREDITS.md`. Food photos rather than branded cans, except the instant noodles. Prakash then asked for clearer photos for pasta sauce, coffee, instant noodles, canned chicken and canned tomatoes, swapped the same day: a jar of sauce, a cup with coffee beans, ramen cups, opened tins of tomatoes, and for canned chicken (no free photo of one exists) the opened tins filled with shredded chicken, made from two CC0 photos.
- **`python -m app.add_sample_food`** adds sample food a database doesn't have yet, with photos, matched by name. Food already there is never changed or added twice (its stock may be the food bank's own). Run once on the working database. `add_food` now reuses a category, item or variety with the same name. 565 tests.

**No paper plan for the internet going down at the counter** (Prakash, 13 Nov). Kept under Known issues in CONSTRAINTS.md.

**Small hardening, before anyone hosts it.**
- **Safety headers on every answer** (`app/main.py`): a Content Security Policy (scripts, styles, photos and requests from this site only, no plugins, no framing), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, a Permissions-Policy turning off camera, microphone, location and payments, and HSTS for a year when cookies are https-only. Why a strict policy is possible: the pages have no inline scripts or styles and load nothing from other sites. The API docs page keeps FastAPI's own rules, because it loads from a CDN.
- **The API docs page (`/docs`, `/redoc`, `/openapi.json`) is off unless `API_DOCS=true`.** Off by default, so a live site can't forget to turn it off. Why a 404 from the middleware rather than leaving the pages out of the app: a test can turn it on and off.
- **Server errors are logged** to `backend/errors.log` (1 MB files, the last 5 kept, so it can't fill a disk), with the method, the address and the traceback, never the request's body or query (P10). The person gets "Something went wrong on our side. Please try again in a minute." The file is only opened by a real server (the startup hook), so running the tests never writes it. A test sends an ID number and a password to an address that fails, and checks neither reaches the log or the answer.
- **Page tests with Vitest** (22): what still needs a tap before Packed, one look at food someone else marked out of stock, the counter's one-of-each-item limit, the old-system question, what needs checking on the Stock page, and Newfoundland times. Run with the computer set to Toronto and India time too: the same results. Only plain functions are tested, no browser: the pages themselves were checked with Playwright and axe.
- **GitHub Actions** (`.github/workflows/tests.yml`): the server tests against a real PostgreSQL 18 with a new secret key each run, and the page tests, lint and build, on every push. A badge on the README.

**The load test with 4 server processes found a real bug: a deadlock between bookings with substitutes (fixed).**
Saving a booking's substitutes makes PostgreSQL take a light lock (FOR KEY SHARE) on each substitute's food row, to check it still exists. book() locked the booked food lowest id first, but those substitute locks came afterwards, out of order. Ana books oats with peanut butter as a substitute while Ben books peanut butter with oats as a substitute: Ana holds oats and waits for peanut butter, Ben holds peanut butter and waits for oats, and PostgreSQL ends it by failing one (a 500). A cancel waiting behind one of them failed too. The run had 57 deadlocks: 49 Book presses and 8 Cancels answered 500. With 1 process it hadn't shown up, by luck of timing; the bug was there all along.
- **Fix** (`services/booking.py`, step 5): book() takes every food's lock in one pass, lowest id first: FOR UPDATE on booked food, FOR KEY SHARE on substitutes. Substitutes are still not reserved (U3): the light lock only stops the row being deleted, and other students can still book them.
- **Test:** each booking is paused just after taking its food's locks, and both are let go together. Without the fix it fails with the deadlock every time; with it, both book.
- The new error log (`errors.log`) is how it was traced: every 500 with its traceback, grouped by the line of our code.

**The load test now waits for every server process to start.** The same run had 78 of 370 logins time out. That wasn't the app: on Windows, a server process still starting already takes its share of connections and doesn't answer them. Right after the first process answered, 41 of 200 requests timed out; 15 seconds later all 200 answered in 0.8 s. A real server starts long before 5 pm, so the load test now waits until every process answers. Its jobs phase also runs 5 minutes after the day's real no-show time, not at a fixed 6:05 pm (no-shows moved to 8 pm today).

**Two more things the 4-process load test found, both fixed.**
- **One student holding two different times from two phones at the same moment got a 500.** hold_slot locked only the slot, so the two phones locked different slots, both found no hold, and both saved one; the second broke "one hold per student" (a duplicate key). hold_slot now locks the student first, like book(). The second phone waits, finds the first one's hold, and moves it to its own time: one hold per student, the newest choice wins (S8). A race test fails without the lock and passes with it.
- **The error log lost lines on Windows.** At 1 MB it starts a new file by renaming the old one, and Windows can't rename a file another server process has open, so Python printed "Logging error" and dropped the line. `ErrorLogFile` (app/main.py) keeps writing to the current file instead and starts a new one when it can. A test shows Python's own handler keeps 1 of 5 lines in that case, and this one all 5. (On Linux the rename works.)

**Load test fixes for several processes.** stop() now lists the server's processes first and stops each one, then waits for each to really end (a process still ending answered the packing queue with the booking phase's clock). Only Python processes are listed: Windows reuses process ids, and an ASUS utility once looked like one of the server's children. It also says what the server answered when a staff login or the packing queue fails, instead of stopping.

**Not solved: logins stuck with 4 processes on Windows.** In 2 of 4 runs with 4 processes, about a quarter of the 370 logins got no answer for 2 minutes, as if one process stopped taking new requests for a while; the other 2 runs had none. With 1 process it has never happened. The server logged nothing, and no process crashed. It looks like how uvicorn shares the listening socket between processes on Windows. A live server would run on Linux, where the kernel spreads connections itself, so this should be tested again on the real host before going live. Everything else held in the full 4-process run: no 500s, no deadlocks, every rule kept, 181 bags handed over exactly once, 33 no-shows exactly once.

**A more polished, modern feel (Prakash: "professional and modern", with pop-up food cards and a logo animation at login).** Frontend only, except one small server field. Everything uses the MUN tokens (new ones: soft shadows and a dark backdrop made from MUN Black, timings and easings), and every animation turns off for anyone whose phone asks for less movement (the rule already in index.css). Built:
- **Welcome screen after logging in or setting up:** the claret screen, the full logo in white growing in, a white line drawing across, "Welcome back, Sam", then the person's page (about 1.7 s). It sits on the page body (a portal), so nothing on the page can change its size. With less movement asked for, it's skipped.
- **Pop-up food cards:** tap a card's photo or name and a bigger card opens: large photo, every variety with its tags and stock, and the same Add buttons. It's the browser's own `<dialog>`: the keyboard stays inside, Escape closes it, the focus goes back after. Cards lift a little on hover, photos zoom gently and fade in when they arrive.
- **Loading shapes** shaped like the real cards and lists, gently pulsing, instead of "Asking the server...". No gradient shimmer: MUN's guide says no gradients.
- **Spinners inside buttons** while they wait for the server (aria-busy), including only the time slot being held.
- **Toasts** for things that happened: logged out, code copied, bag packed, photo changed or removed.
- **Booking:** a 1-2-3 step bar; the 10-minute hold as a bar that turns gold in the last 2 minutes and claret in the last minute; "You're booked!" with a check mark that draws itself and a Copy code button; live "Booking opens in 2 h 14 min" countdowns that load the times by themselves when booking opens.
- **The countdown uses the server's clock.** The first version counted from the phone's own clock, and the demo (whose server clock is shifted) showed "opens in 11 d 23 h". A phone with a wrong clock would do the same. So `/api/pickup-days` now sends `seconds_until_booking_opens`, and the page counts down from that (1 new server test).
- **Diet filters** on the food lists: Vegetarian, Halal, Gluten-free, Nut-free ("Nut-free" means no "Contains nuts" tag), with "Showing 9 of 25" and a clear button.
- **Friendly empty pages** (no bags yet, every bag packed, no totals yet, no days, nothing fits the filters), a **"You're offline" banner**, a **404 page** with a button home, a **packing progress bar** ("8 of 13 lines ticked"), pages that fade in, and an **app manifest** so the site can be added to a phone's home screen with the MUN icon.
- **A bug found while checking:** the page fade-in left a finished transform on the page wrapper, which made the full-screen welcome screen size itself to that wrapper (only a sliver showed). Fixed twice over: the fade-in keeps no end state, and the welcome screen is on the page body.
Checked: 575 server tests and 28 page tests (6 new); in a browser on the demo, axe clean on 8 pages including the open pop-up; nothing wider than a 360 px phone; with the real safety headers on, nothing refused; with less movement asked for, no welcome screen.

**A refused time slot now says why, where the student is looking (found while Prakash tested, 13 Nov).** Tapping a time for a day the student had cancelled seemed to do nothing: the refusal ("You cancelled your booking for Monday, November 16, so it can't be booked again", S6) appeared at the top of the page, out of view. Now `/api/my-booking` sends `cancelled_days`, and that day's card says so before any tap, instead of showing times that would only be refused. Any other refusal appears right above the times that were tapped, and scrolls into view. 2 new server tests (576 in all).

**Backups: a My food | Backups switch on the food cards (14 Nov; Prakash chose option 2 on backup-designs.html).** The student-facing word is now "backups" (the code and the staff pages still say substitutes). The first try, the same morning, kept the old dropdown and split it into two groups (Prakash: "terrible looking", no list at all). Now there's a pill switch above the food, like Student | Staff on the Log in card: **My food 2/13 | Backups 3/5**. In Backups the same photo cards show a dashed **+ Backup** button on every variety not in the bag ("In your bag" on the ones that are, "5 backups already" when full); a chosen one is **✓ Backup 3** and its card has a "Backup 3" badge. At the top, **Your backups, in order** shows them as numbered photo chips with ‹ › to change the order and ✕ to remove. In My food, a card after the food says how many backups there are and has a **Choose backups** button, so nobody scrolls past them. The diet filters work in both modes. Packing never gives a second of an item (with the sample limit of 1), so another variety of something chosen (Corn flakes, with Bran flakes chosen) only fills in if that pick runs out: its row and chip say "only if your Bran flakes runs out" (backupTools.ts, follows max_per_item), and so does "Ready to book?". **Booking with no backups (Prakash's idea):** "Ready to book?" shows a gold note, "No backups chosen. If something you chose runs out, your bag will be one short, and you'll pick something else from the shelf at the counter", with a **Choose backups** button (closes the check, switches to Backups, scrolls up, focus on the switch), and the other button says **Book without backups**. Choose backups is the filled button and Book without backups the outlined one, so the easy tap is choosing backups. In the check they already read, not a second "Are you sure?" pop-up: two pop-ups in a row get tapped through. The rule doesn't change: frontend only, no server change. Rejected: a Backup button next to Add in one mode (crowded, easy to tap the wrong one); a plan B per food (a new packing rule, needs the food bank). 6 new page tests (34 in all); in a browser on the demo, axe clean at 1100 and 360 px, nothing wider than a phone.

**A Canned filter (14 Nov, Prakash's choice).** Show only: Vegetarian, Gluten-free, **Canned**. Canned isn't a diet, but it's a tag like the others, so the same filter works, and Vegetarian + Canned shows vegetarian canned food. On the sample food it's on chicken, tuna, chickpeas, black and kidney beans, baked beans, corn, peas and tomatoes; not on pasta sauce (a jar). The coordinator can put it on new food on the Stock page, like any tag. Added to the working database by a one-off script (only those 9 sample foods, matched by name). 1 new page test (35); 578 server tests pass.

**No backups, worded to keep students off the counter (14 Nov, Prakash).** The first wording ended "you'll pick something else from the shelf at the counter", which made the counter sound like a fine plan B. Now: "**No backups chosen.** If something you chose runs out, your bag will be one short. Backups take a few seconds and keep your bag full."

## 2026-11-14 (evening): the review, batch 1, bugs

Another AI reviewed the project from PROJECT-REVIEW-BRIEF.md (its report: `Claude outputs/FOOD-BANK-REVIEW.md`). Each idea is explained in review-improvements.html, where Prakash chose Yes, Later or No for all 46. The work is done in batches, each one committed when every test passes. Every bug below got a test first, and each test was seen failing before the fix (the code-limit test was not run before: it would have looped forever).

**C1. A hold stays someone's for 5 seconds after it runs out, and Book says when the time filled up.** The server reads the clock when a request starts. Ana pressed Book at 5:09:59.9, waited a moment for the slot's lock, and was booked on her old clock, while Ben had just held the same time because Ana's hold had run out on his clock. Ben's Book then broke the database's not-over-capacity rule: a 500. Now a hold counts for 5 more seconds (`HOLD_GRACE`, in hold_slot and in the places shown to everyone), and Book checks for a free place before taking one, answering "Someone else just took that time" (409) if there isn't. The database rule stays the safety net. S8 now says "free again 5 seconds later".

**C2. Food marked out of stock while packing gets nothing put back until someone checks the shelf.** A packer taps Out of stock on rice, so it's 0. Another bag with rice is cancelled, a no-show, or unpacked, and put 1 back: students saw "1 left" of rice that wasn't there. `Variety.put_back()` now adds nothing while `ran_out_at` or `found_at` is set. A count or In stock clears those, as before. The safe side: it's at 0 until a person looks, the same idea as "Found it keeps stock at 0". I6 updated.

**C3. An older old-system date never replaces a later one.** At a password reset, a date from an older paper record replaced the later one, and the student could book weeks early. Only a later date replaces it now. The catch: a date typed too late by mistake can't be made earlier. That only makes the wait longer, and only in the first month after switching over. F1 updated.

**C8. Two Books drawing the same code: the second draws again.** Two students booking different times hold different slot locks, so neither sees the other's new code. With about 15 Books at once at 5 pm, two would sometimes draw the same code (1 in 4,232 per pair), and the second got a 500. The booking is now saved inside a savepoint, and if the one rule `uq_bookings_pickup_day_id_code` refuses it, a new code is drawn (up to 20 times). Any other refusal still fails loudly.

**21.5. Two volunteers making the same new card at once: the second uses the account just made.** New `accounts.find_or_make_student()`, used by setup codes and walk-ins. The second volunteer's insert waits for the first and is refused by `uq_students_id_hash`; it then reads the first one's account. For a walk-in, the second then finds the first walk-in and is refused ("Not yet"), which is right. Two coordinators adding the same volunteer name at once now get "There's already an account called Sam" instead of a 500. `app/db.py: refused_by()` names the refusing rule, shared with stock's `_save_name`.

**C5. Booking codes can't run out.** There are 4,232 codes a day. The Settings page now refuses more than 2,000 places a day (times × students per time), leaving room for cancelled bookings, which keep their codes. If every code is taken anyway, Book says so instead of trying forever. The real day has 24 places.

**X2. A database error never writes its DETAIL lines to errors.log.** A duplicate-key error ends with `DETAIL: Key (id_hash)=(...) already exists.`, a student's ID hash. `said_safely()` in main.py now logs the stack and only the first line of each error's message. Still to do on the server (batch 5): `log_error_verbosity = terse` in PostgreSQL's own settings.

**21.1. A 500 has the safety headers and `no-store` too.** Starlette makes the 500 answer outside every middleware, so it had none. The handler now adds them itself (`safety_headers_for()`, shared with the middleware). Why not a middleware added last, as the review suggested: Starlette's error middleware is always the outermost layer, outside anything we add.

**C6. "Change time" and back gives a fresh 10 minutes: accepted.** Letting go and holding the same time again starts a new 10 minutes. It's still one time per student, so nobody can block more than one. Batch 3 uses it: when the 10 minutes run out, "Keep this time" holds it again.

591 server tests (13 new), 35 page tests.

## 2026-11-14 (evening): the review, batch 2, safety

Each one has a test, seen failing before the change. 611 server tests, 35 page tests.

**X1. A change sent from another website is refused (403).** SameSite=Strict cookies treat every page on the same main domain as "the same site": at foodbank.mun.ca, any other mun.ca page could press our buttons with the student's cookie. Some buttons send no body at all (cancel, switch off, log out). `only_from_this_site` in main.py refuses a POST, PUT, PATCH or DELETE under /api when the browser's `Sec-Fetch-Site` isn't `same-origin`, or (older browsers) its `Origin` isn't this site. A request with neither isn't from a browser (the load test, a script on the server), so there's no cookie to ride on, and it goes through. Reading (GET) is never refused, so links from elsewhere still work. The pages needed no change: Vite's proxy passes the headers on.

**X3a. A second wrong-tries limit, per computer: 50 per 15 minutes.** One common password tried on 1,000 ID numbers gave each number one wrong try, so nothing slowed it. Now each wrong password or setup code also counts under the computer's IP address (only its keyed hash is saved, in `login_failures`, deleted after 15 minutes like the others). Why 50, not 5: at 5 pm hundreds of students on campus Wi-Fi can share one address. Why phones that logged in before skip it: a guesser on the same Wi-Fi must never keep them out (P9: it slows a computer, never locks an account). A right password clears the number's count but not the computer's, or a guesser could clear it by logging in to their own account. Behind Caddy, uvicorn needs `--proxy-headers` for the real address (batch 5).

**X3b. Looking up a card leaves a trace.** `checked_walk_in` and `found_bag_by_card` in the activity log, with who looked and when, but not whose card: the trace is what stops someone checking a friend's card, without storing who was looked up. Saved before the look-up, so one that finds nothing is logged too.

**X3c. The public times list says free or taken, never how many.** `places_left` became `free`. Anyone can read /api/pickup-days without logging in, and "2 places left" with 3 per time would let them count bookings. The home page now shows "Free" or "Full" instead of "1 place".

**X5a. The server refuses to start with a secret key shorter than 32 characters.** A key like "test" would make every ID hash easy to work back. The message says how to make one.

**X5b. The server redraws every photo (Pillow 13.0.0, new in requirements.txt).** The Stock page already redrew photos, dropping hidden details like where the photo was taken, but a photo sent straight to the address kept them, and photos are public. Now only the pixels are kept, turned the right way up first. A file that isn't really a picture is refused ("couldn't be read"), and so is a picture of over 25 million pixels, checked from its header before it's opened, because a small file can hold one that needs gigabytes.

**X5c. Passwords are tidied (Unicode NFKC) before hashing and checking.** "café" can arrive as one character or as e plus an accent, depending on the phone, and failed to match. Hashes made before today still work: if the tidied password doesn't match, the password as typed is tried, and on a match it's saved again in the tidied form. Only a password that tidying changes is checked twice, with no account too, so the time taken still says nothing about which numbers have accounts.

**X5d. "Log them out everywhere now" on the Setup code page.** For "my flatmate knows my password": until the student uses the new code, the flatmate stayed logged in and could cancel the booking. Ticked, every login of the account ends at once, logged as `logged_out_everywhere`. Not ticked, nothing changes until the code is used, as before.

## 2026-11-14 (night): the review, batch 3, students

Server changes have a test, seen failing before the change; the page logic has page tests; all of it was walked through in a real browser on the demo (20 checks, axe clean). 614 server tests, 48 page tests.

**S-1. The food list is kept when the 10 minutes run out.** It lived only in the food page, so a student who chose 13 foods and 5 backups came back to nothing. Now it's kept in the tab's sessionStorage (`pages/bookingDraft.ts`): variety numbers only, gone when the tab closes, on Log out, and once booked. It comes back on the next hold, after Change time, or after a reload. Anything that ran out or left the list is dropped and named ("Oats is gone"), and the limits are checked again. When time runs out, the times page says the list is kept and offers "Keep 3:30 p.m.": one more hold of the same time (C6). Why sessionStorage, not the server: nothing new to store or delete, and it isn't shared with another person who later uses the same browser after logging out. Why not localStorage: it would outlive the tab on a shared computer.

**S-2. The times refresh by themselves.** Every 20 seconds while a day's booking is open and the page is in view, and when the student comes back to the tab. Only `/api/pickup-days` is asked, not the food. A time that someone just took says "Just taken" in gold for 4 seconds, then "Taken". Why 20 seconds: fresh enough at 5 pm, and about 15 requests a second for 300 students, cheap once batch 4 adds a short cache (H6).

**S-3. "Give them a setup code now" after a first walk-in.** The number checked twice for the walk-in is still on the page, so it's sent again instead of typed again on another tab. The code box is shared with the Setup code page (`StudentCodeBox`).

**S-4. The old-system question only for a new card.** A card with an account answered it when the account was made, and since C3 a second answer could only make the wait longer. The page sends no answer at first. For a new card the server makes nothing and answers the usual form problem under that box ("This card is new here..."), and the page shows the question then. The volunteer already learned "new account" at this point before, so this tells them nothing new. F1 updated. Walk-ins still ask every time: one screen, and the answer is needed before the check.

**S-5a. "Cancel your booking?" is our own box,** like "Ready to book?", not the browser's confirm, which looks like a warning and shows the site's address on some phones. Buttons: Keep my booking, Cancel booking.

**S-5b. Booking closed or the day closed while choosing food: 410, back to the times with the reason.** Book used to answer 400 and the countdown kept running. Any refusal from the rules at Book now means the held time can't become a booking, so it's `HoldRanOut` (410), and `/api/my-booking` no longer shows a hold the student can't book. No "Keep" button then, because the day isn't open. S8 updated.

**S-5c. "Add to calendar" (reverses "No calendar reminder", 30 Oct).** The booking page makes an .ics file on the phone (`pages/calendarFile.ts`): the time, the code, an alarm an hour before set by the student's own calendar. Nothing is sent or stored by us, so the system still sends no reminders (CONSTRAINTS.md "Not in the prototype" reworded). The title says "Pickup, code P2H", never "food bank": calendars are shared and show on lock screens. The booking answer has a new `ends_at` for it.

Also: the old lint warning in Book.tsx (the home-page time held once) is gone. That effect runs once on purpose, and now says so.

## 2026-11-15: the review, batch 4, speed at 5 pm

Each server change has a test, seen failing before the change. 623 server tests, 48 page tests, and the booking pages walked through in a browser on the demo (21 checks). The load test now loads the photos too: results 7 (old code) and 8 (this batch) in backend/loadtest/results.

**What the load test said, honestly.** On this laptop the 5 pm rush is no faster: Book's median 2.7 s before, 2.6 s after; its slowest 5% 4.7 s before, 5.5 s after; 75 s for the whole rush both times. Runs of the same code differ by more than that (logins took 32 to 53 seconds), because the server, the database and 350 test phones all share one laptop's processor, and the processor is the limit. What the batch does do: about 7,000 fewer photo reads from the database in the rush, the times read at most once a second, and a third fewer food-list requests. That matters on the real server, where the database is the thing everyone shares. The proper measure is the load test on the Linux server (H4c, later).

**H1. A photo is read from the database once, then sent from memory, in its turn at the door.** At 5 pm every student opens the food cards: about 20 photos each (the 21 sample photos are 1.1 MB). Each photo took a place at the door, a worker thread and a database read, and the load test never asked for photos at all. Now the first request for a photo, under its own address (`?v=`), keeps it in memory (`photos.PhotoMemory`, at most 32 MB, the least used going first). After that the door sends it itself (`ready_answer` in WaitAtTheDoor, `photo_from_memory` in main.py), with the same safety headers and "keep a year", in about a millisecond. Kept by item and version, so a second server process never sends an old photo under a new address: a changed photo has a new address, which isn't in its memory. Changing or removing a photo forgets it in that process at once.
Tried first and dropped: photos from memory skipping the door's line. Photos got fast (median 0.2 s), but 7,000 sent at once kept the event loop busy, and Book waited for the processor: its slowest 5% went from 4.7 to 9.4 seconds, measured on the server itself (`LOADTEST_TIMINGS` in loadtest/serve.py), in two runs. Waiting in line keeps it fair. Why not the review's other ideas: Caddy caching needs the host (batch 5 can add it, and it would take photos off Python completely), and a second connection pool still needs a worker thread per photo.

**H6. The list of times is read from the database at most once a second.** Hundreds of phones ask at 5 pm, and every page now refreshes every 20 seconds (S-2). What the database said (days, slots, places held) is kept for 1 second in each process (`pickup_days_kept_seconds`, 0 in the tests), and one request reads while the others wait a moment for it. The status ("Booking open") and the countdown are worked out for each request from that moment, so booking opening at 5:00 pm shows at once and a countdown never sticks. The catch: "Free" can be a second old. Holding a time taken in that second gets "Someone else just took that time" (409), as before. Turned off in one load test run (`PICKUP_DAYS_KEPT_SECONDS=0`): no difference to Book, so it wasn't what slowed Book above.

**H2. The booking page asks for the food list once per visit.** Before, every change of stage asked for my-booking, the times and the food together. Now my-booking every time, the food once (and again after a 409 from Book), and the times only when the student will choose one, not after holding one or booking. If a hold turns out to have run out meanwhile, the times are asked for then, so they're never old. Checked in the browser: one food request in a whole visit with Change time, a lost hold, Keep and Book. Why not keep the food fresher: the food doesn't change at 5 pm before anyone has booked, and Book checks the stock again anyway.

**H5. At most 2 password checks at once in each server process (was 4).** The planned server has 2 cores: more checks than cores share them, each taking longer, while the queue in front of them is fairer. A setting (`password_checks_at_once`), so a bigger server can raise it. The library's own strength settings stay: weaker ones would speed up logins but weaken every saved password.

**Found by the load test: uvicorn closes a connection idle for 5 seconds, just as a phone may send Book.** A student chooses food for a few seconds, then presses Book on the same connection, and uvicorn had closed it that moment: 4 dropped Books in one run. A small test reproduced it (2 in 250 requests sent 5 seconds apart) and showed it gone with a longer keep-alive (0 in 250). The load test now starts uvicorn with `--timeout-keep-alive 75`. The live server needs the same rule behind Caddy: uvicorn's keep-alive longer than Caddy's own (batch 5, hosting).

## 2026-11-15 (night): the review, batch 5, hosting

Code changes have a test, seen failing before the change. 634 server tests, 48 page tests; the Privacy page checked in a browser at 320 and 1100 pixels (axe clean).

**A2. A Privacy page for students, "What we keep about you" (/privacy).** Linked from a footer on every page and from the Set up page. In plain words: no name, email, phone or MCP number; the ID number only as a keyed hash; the password only as a hash; booking details deleted after the retention period, then only totals; the last pickup date kept for the 30-day rule; accounts deleted after a year with no pickup; what volunteers and the coordinator see; the cookies and the food list kept in the tab; backups kept 30 days. The two numbers come from the server (`GET /api/privacy`, from the settings and P13), so the page stays right if the coordinator changes the retention. The same words can go to MUN's privacy office. Still to add before real students: the food bank's contact (we don't have it), under "Questions".

**H4a. `GET /api/health` and a record of each jobs run.** New one-row table `jobs_runs` (migration f1a8c3d92b47): when the jobs script last finished, and how many jobs failed. /api/health answers 200 when the database answers and the jobs finished in the last 30 minutes with no problem, otherwise 503, so an uptime monitor emails someone. Why a table, not reading jobs.log: the app and the jobs can run as different users, or on different machines later. A skipped run (another still going) isn't recorded. The deploy guide now points the uptime monitor here instead of /api/pickup-days, and adds a healthchecks.io ping after each good run, so a broken scheduler is noticed within 30 minutes.

**21.10. jobs.log writes and rotates itself.** The scheduler used to add to it with `>>` for ever. The jobs script now writes it (config `jobs_log`), with the same handler as errors.log, moved to `app/logfiles.py`: a new file at 1 MB, the last 5 kept, about 6 months. A crash before the script starts (a broken install) lands in jobs-crash.log. run_jobs.cmd and the cron line changed to match.

**21.8. The backups wording matches the plan.** CONSTRAINTS.md said "the cloud's backups, not our own script". With the database on our own server, the guide's nightly pg_dump is the backup. CONSTRAINTS now says both cases.

**H3, H4b, and tonight's notes, in deploy-to-the-cloud.html.** Caddy timeouts (read_header and read_body 10 s, write 30 s) so a few slow connections can't hold every place at the door, `request_body max_size 3MB`, and `request_buffers 64KB`. uvicorn `--timeout-keep-alive 75` with Caddy's own keep-alive at 30 s, so Caddy always lets go first (the load test's lost Books, batch 4). Why `--proxy-headers` matters for the per-computer limit (X3a). `log_error_verbosity = terse` (X2). Backups encrypted with age as they're made, the private key in the password manager, never with SECRET_KEY, copies deleted after 30 days: booking details gone at most 120 days after the pickup day, which the Privacy page says. Why not Oracle's volume backups (they hold the secret key too). unattended-upgrades and a monthly Saturday reboot. The secret key can't be rotated without everyone setting up again: on purpose, written down.

## 2026-11-15 (early morning): the review, batch 6, code and tests

**M4. Smaller tidy-ups.** One `to_newfoundland()` in services/pickup_days.py, instead of `_newfoundland()` in three route files and `_local()` in a fourth. (`_in_newfoundland()` in days.py stays: it reads a time typed without a time zone, a different job.) GitHub now checks the libraries for known security holes on every push: `pip-audit` for the server's, `npm audit --omit=dev --audit-level=moderate` for the ones the pages ship with. Both found nothing today. Dependabot suggests updates weekly, as pull requests that run every test first. Why only the shipped npm libraries: the build tools never reach a phone, and their warnings would turn the run red for nothing.

**Dependabot off for now (18 Nov).** The 11 update pull requests that had piled up since 15 Nov were closed, and `.github/dependabot.yml` was removed, because library updates aren't the focus before the board meeting. We're not blind: `pip-audit` and `npm audit` still run on every push, so a library with a known security hole still turns the run red. Turn it back on before the pilot starts. `git log --diff-filter=D --oneline -- .github/dependabot.yml` finds the commit that removed it, and `git checkout <that commit>^ -- .github/dependabot.yml` brings the file back.

**M3. The biggest files split, without changing what they do.** ChooseFood.tsx (687 lines) is now 430: "Ready to book?" went to ConfirmBooking.tsx, the backup chips to BackupOrder.tsx, the countdown to holdCountdown.ts, and the shared `Line` type to chooseFoodLine.ts. PackBag.tsx (720) is now 382: the food, substitute and Picked lines went to PackingLines.tsx, the sticky note to StickyNote.tsx, and the packed bag with Undo to BagAsItIs.tsx. On the server, the refill rule and the sticky note, which need no database, moved from services/packing.py to services/refill.py, so the file name says it. Checked with the type checker, every test, and a browser: a whole booking (21 checks) and packing a bag with something out of stock.
Not done: splitting index.css into one file per page. In CSS the order of the files decides which rule wins, so a split can change how a page looks with no error anywhere. It needs a screenshot of every page before and after, compared, and is left for a day when someone can look.

**M1. Every row lock goes through one file, and the tests check the order.** `app/services/locks.py` has one function per level, in the one order: a staff account or the settings, the student, the day, slots (lowest id first), the hold or a booking, then food (lowest id first). The 30-odd `SELECT ... FOR UPDATE` written out in nine services, each a little differently, now call it, and every one reads the row again (`populate_existing`). With the check on, a lock taken below the level already held, or slots or food out of id order, raises `LockOrderBroken`. Locking a row the transaction already holds is fine (nothing new can wait). The tests turn the check on for every API request and for the race tests' own sessions, which are real transactions like the app's. Not for plain service tests that play several people in one transaction (Ana books, then Ben), which the app never does. 9 new tests show it catches each kind of mistake, including the exact substitute deadlock the load test found on 13 November.
It found one place out of order: fixing a no-show to picked up locked the bag, then the slot of a later booking it might cancel. No deadlock was possible there, because every flow that could meet it locks the student first, but the rule is simpler with no exceptions: that slot is now locked between the student and the bag. Two race tests' setups held two students' times in one transaction; they commit in between now, like two requests. The whole load test ran once more after the change: no 500s, no dropped connections, every rule held. 643 server tests.

**M2 (part 1). C1 and C2 as tests that would catch them coming back.** C1 as a real race on separate connections, with two clocks: Ana's Book, from a tenth of a second before her hold ends, waits on the slot while Ben, one second after it ended, gets there first. The 5 seconds' grace refuses Ben, then Ana is booked. Ben waits first on purpose: the database lets waiters in in order, and with Ana first the test passed even without the grace (it would only have tested "the time is full"). Seen failing with the grace at 0. C2 by another way: rice marked out of stock while packing, then a walk-in cancels a booking with rice: it stays at 0. Seen failing with put_back() as it was before C2.

**M2 (part 2). A random test that the stock always adds up (Hypothesis 6.170.15, new in requirements.txt for the tests).** tests/test_stock_property.py makes up 150 pickup days. Each student gets a small story, in order: book random food, maybe cancel; maybe packed, maybe unpacked again; maybe handed over; after the no-show job, maybe a fix either way. Sometimes the day is closed part way through booking. The stories are shuffled together, and each step is one transaction, like a request. After every step: for each food, stock + the food in bookings that are booked, packed or picked up = what we started with, and each time's booked count = its bookings that aren't cancelled. Plenty of every food (1,000), so nothing runs out: the stop-at-0 rules (C2, I6) have their own tests. Why stories, not single random steps: random steps almost never lined up (a hand over needs the same student booked and packed first), so the first version passed while testing little. Counted: every kind of step succeeds dozens of times in a run. Seen failing with cancel not putting food back, and with fix to no-show not putting it back; Hypothesis then shrank each to the smallest story that shows it.

**M2 (part 3). Four browser tests that run by themselves: `npm run e2e` (Playwright 1.65, frontend/e2e).** On the demo, with a phone-sized window: a student books a time, two foods and a backup and gets a code; a volunteer packs the bag still to pack, with something out of stock, and hands it over at the counter after typing the MUN card; a first-time walk-in is served and gets a setup code straight away; the coordinator closes a day, and a visitor on the home page sees it closed with the reason. They catch what the other tests can't: a page that loads the wrong thing, or a button that does nothing. `npm run e2e` builds the pages, then starts a fresh demo on port 8002 (new `DEMO_PORT` in app/demo.py), so it never meets the app on 8000. On a laptop it uses the Edge already installed; GitHub runs them in a third job with Chromium, on every push. Each test uses its own students and days, so their order doesn't matter. The scratch scripts used to check pages tonight were the start of these.

## 2026-11-15 (night): the review, batch 7, GitHub and words

**C7. The rules say what the counter really does (option A).** Since 13 November the hand-over page has no extras section, so extras given with a booked bag aren't recorded, the weekly totals don't count them, and one of each is the volunteer's job there. E4 and R2 now say so. Walk-ins still record their extras, one of each. If the food bank wants extras in its totals, one tap per extra can come back.

**G1. The README's old lines.** Test counts (646 server, 48 page, 4 browser), the counter without extras, the lock order and locks.py, 2 password checks per process, jobs.log and /api/health, the new kinds of tests, `npm run e2e`, what GitHub Actions runs, the backups and health monitor before going live, and the food bank's contact still to add to the Privacy page. Students' new bits too: the food list kept, Keep this time, Add to calendar, the Privacy page.

**G2. The explainer pages moved to docs/explainers/.** The 20 pages and the overview PDF filled the top of the GitHub page before backend/ and frontend/, and a visitor gives it about 90 seconds. Moved with `git mv`, so their history follows them. Links between the pages work as before; the photo links in backup-designs.html and every README link were changed, two code comments too, and a check found no broken link. docs/explainers/README.md lists them with one line each. Left in the top folder: README, CONSTRAINTS and DECISIONS. (setting-up-accounts-by-email.html stays where it is, uncommitted, as decided on 14 November.)

**G4. A picture of how a request travels, and a GIF of one booking, at the top of the README.** docs/architecture.svg, drawn by hand: the phone, Caddy, the door, routes, services with the one lock order, PostgreSQL, the secret key outside the database, the jobs and the health check. On a white background, so it reads in GitHub's light and dark modes. docs/booking.gif (330 KB, 17 seconds, recorded from the demo with Playwright and put together with Pillow): the pickup days, log in, a time, three foods and a backup, "Ready to book?", and the code. Its palette is made from every frame together: from the first frame only, the green countdown came out brown. The README's 11 screenshots were taken again too: the counter still showed the extras section and the old header from before 13 November. docs/screenshots/2b-choose-food-phone.png is no longer shown (the GIF took its place) but is kept.

**M3 (the last part). index.css split, with nothing changed.** The 1,853 lines are now 15 files: the shared parts in src/styles (base, badges, header, forms, food cards) and one per page in src/styles/pages (booking, packing, counter, stock, coordinator...). index.css only imports them, in the order they were in. Why not import each from its page, as the review suggested: in CSS the later of two equal rules wins, and pages are imported in a different order from the old sections, so a page could quietly change. Imported in the old order, the CSS the browser gets is byte-for-byte the same as before (compared after building both), so nothing can look different, and each page's styles are still in a file of their own.

## 2026-11-15 (morning): a full check of everything

Every automated check passed: 646 server tests, 48 page tests, 4 browser tests, lint, the type check, the build, and the library audits (pip-audit, npm audit). A walk through every page as a visitor, three students, a volunteer and the coordinator, at 320 and 1280 pixels, with the safety rules (CSP) on: 54 page views, no page errors, nothing blocked, no failed requests, no broken images, no sideways scrolling, axe clean. The jobs script, run twice on the test database, did what was due, recorded each run for /api/health, and wrote jobs.log. The full load test with one process: no 500s, no dropped connections, every rule held (results 9).

**The normal hour looked 10 times slower than on 13 November, and wasn't the code.** The same load test on the code from before batch 4 (a separate copy), straight after, was slower still: 1.2 s typical against 0.83 s for today's code. Its logins took 53 s too, against 15 s on 13 November: the laptop was busier. Kept as a lesson: compare runs from the same hour, never with old results.

**With 2 processes on Windows, the booking rush failed: a test limit, not an app bug.** One process stopped with "too many file descriptors in select()" (results 10). On Windows, uvicorn's extra processes watch their connections with select(), which Windows limits to 512 each, and since batch 4 every test phone loads photos 6 at a time: about 1,800 connections. The load test has a new `--photo-connections` (default 6); with 1, two processes passed everything (results 11). Why not an app change: the live server is Linux, which has no such limit, and behind Caddy the app sees a few pooled connections, not one per phone. Also seen on Windows only: a second process sometimes can't start listening (WinError 10022) and the other carries on alone. Both go in the notes for moving the load test to Linux (H4c).

**15 November: the Privacy page's "Questions" part is taken out for now.** It said "contact the Campus Food Bank" with no email or office, so it pointed nowhere. It goes back when we have their contact (a note in Privacy.tsx says where). The three files not on GitHub (the review brief, the reviewer's report, the accounts-by-email page) stay as they are, on this computer only.

**15 November: booking opens 2 days before, at 5 pm.** Monday's times open on Saturday at 5 pm and Thursday's on Tuesday at 5 pm; both still close at 12 pm on the day. It was 5 pm the day before. Prakash's idea was Saturday 11 am for Monday; the setting is one rule for every day ("N days before, at a time"), so 11 am would have opened Thursday's times on Tuesday at 11 am, in the middle of classes, and the 5 pm opening was chosen so students in class aren't left out. 5 pm keeps that, and gives about 43 hours to book instead of 19, which also spreads out the rush. No code changed: it's the coordinator's setting (`booking_opens_days_before` = 2 in the sample settings). The tests keep their own timeline (5 pm the day before), like their own pickup hours; a new test checks the sample settings give Saturday and Tuesday. The working database: setting changed as Admin, Thursday 19 and Monday 23 moved to Tuesday 17 and Saturday 21 at 5 pm (both logged); Monday 16 left opening at 5 pm today. Ideas for the food bank meeting, not built: two waves of times, a sign-up window with a fair draw, a few places kept back.
The explainer pages say so too: the pages that describe the app today (how-it-works, project-so-far, booking, packing, database-page, stock, coordinator, jobs, tech-and-stack, what-could-go-wrong) now use Saturday 5 pm and Tuesday 5 pm in their text, tables, pictures and examples (Monday 9 November opens Saturday 7 at 5 pm; Thursday 12 opens Tuesday 10), each with "Updated 15 November" in its yellow note. The records of how things were (questions-and-issues, load-test) keep their times, with one line saying what changed.

## 2026-11-15 (afternoon): Prakash's walk-through of the pages

**The Packed bar is one line.** The bar at the bottom of a bag had a progress bar, two lines of words and a full-width button, and hid the food lines. Now: a thin line that fills up, then "8 of 9 in the bag · 1 line to tick" and Packed on one row, like the Book bar. The progress words stay for screen readers.

**The Privacy page is removed.** Prakash: not needed on the website, too much text. The page, its footer link, the link on Set up and `GET /api/privacy` are gone (review A2 undone). The privacy rules themselves (P1 to P13) don't change, and are still what to tell MUN's privacy office.

**After booking, the page starts at the top.** It stayed scrolled down where the Book button was, below the code. Now "You're booked!" and the code are the first thing on screen.

**Hand over and Walk-in are cards, like Setup code** (Prakash liked that one). One shared card (`ui/DeskCard.tsx`): a round icon, the title, one line on what it's for, and three steps that light up as the volunteer goes (done ones get a tick, later ones are grey). Hand over: find the bag, check their MUN card, hand it over; the bag found is a panel in the card, with "Not this bag? Find another one". Walk-in: check their MUN card, choose what they take, record it; the card widens while the food cards are on screen. Both end with a tick that draws itself, and "Next student". The words and buttons volunteers know stay the same. Later steps were faded at first, and axe said the words were too light: grey instead.

**One Accounts tab for students and staff (Prakash's choice).** "Setup code" became **Accounts**, with a Students | Staff switch. Students: the setup code card as before. Staff, for coordinators only: everything from the coordinator's Staff page (add a volunteer, new setup code, coordinator or volunteer, switch off), which is no longer a coordinator tab. The coordinator tabs are Pickup days, Weekly totals, Settings. The old addresses (/setup-code, /coordinator/volunteers) lead to the new page. The server already refuses staff changes from a volunteer; the switch only hides what they can't do. A fifth browser test checks it. Other ways considered: only moving Staff to the first coordinator tab, or giving codes in one place but keeping roles on the coordinator's page; one place for every account was the clearest.

Checked: 645 server tests, 48 page tests, 5 browser tests, and a browser check of every changed page at 390 and 1280 pixels (34 checks, axe clean). The README's screenshots were taken again.

**The new-card question opens smoothly, without red.** On Accounts, a new card opened the old-system question with a red banner at the top and red words under the box, at once, before anything was wrong. Now it slides open under the ID boxes (it grows to its height and fades in over 0.45 s, on a soft curve, then scrolls into view if needed) with one calm gold note, "This card is new here: one more question". Red only if they press Give a setup code again without answering. With less motion asked for, it just appears. Also: "7 of 9 in the bag" on the Packed bar got a little room from the edge.

**Packed ends with the tick, like a hand-over.** The small "Bag K3P packed" toast became the same drawn tick and message as after a hand-over, in a card at the top of the bag (the page goes up to it): "Put it with the bags for 3:50 p.m., with its sticky note if it has one", and a **Next bag** button to the queue.

**One "+ Add food" at the top of Stock.** There was an Add button at the end of Food to book and another at the end of Extras, so adding food meant scrolling to the bottom. Now one button sits under the notice at the top; its form opens smoothly and asks **Food to book | Extra**, then the category, as before.

**Packing hours, in words: 12 pm to 8 pm.** The app already let volunteers pack from when booking closes until the no-show time (K1), but the Packing page said "Packing starts at 12:00 p.m., and pickup at 3:30 p.m." and K1 said "between 12 pm and 3 pm", which read as if packing stopped at 3:30. Now the page says "Packing is open from 12:00 p.m., when booking closes, until 8:00 p.m., the no-show time", and so do K1, how-it-works and project-so-far. No rule changed.

**Chips are an extra.** A new Snacks category with Chips (Potato chips, Vegetarian) in the sample extras, and in the working database through app.add_sample_food. Not tagged Gluten-free: chips are often made alongside wheat, and that tag goes only on food that really is.

## 2026-11-15 (evening): students book extras

**Extras are booked online with the food, one of each, on top of the 13.** Before, extras like bread and eggs were only shown as "may be available" and asked for at the counter. Now the booking page has an Extras section of cards with Add buttons, like the food: one variety of each extra item (a second bread says "One Bread only"), always 1, and they don't count toward the item limit. The Book button says "Book 5 things + 2 extras". The server checks the same (`booking._check_food`), and booked extras come off the count like food. Why on top of the limit: E1 already said extras don't count toward it, and that doesn't change. Why one of each: E3, so there's enough to go round.

**An extra is never a backup, and nothing replaces a missing extra.** Extras run out often, so a backup list for them would be long and mostly unused. If a booked extra isn't on the shelf when the bag is packed, the bag goes without it: the packing page says "Out of stock: the bag goes without it", the sticky note says "Dozen eggs → none left", and at the counter it isn't a gap to fill with food from the shelf. Missing food still uses the backups as before (`packing._plan` leaves extras out of the refill).

**The count is shown for extras too.** The server used to send no number for extras (rule E2, "may be available"). Students now book them, so they see "5 left" like food, and the Stock page says "can be booked" for both.

**A booked extra counts as the one of each at the counter.** A bag with bread booked can't be given a second bread at hand-over. The page has no extras there (C7), but the server is what decides.

**Small things.** The "Ready to book?" check lists the extras last, after the backups, under a plain "Extras" heading, and so does the booking page (Prakash, after trying it: the heading said "if one runs out, your bag goes without it", which was more than needed; the same line came off the Extras section of the food page, which now says only "On top of your 13 things: one of each, while they last". The packing page and the sticky note still say when the bag goes without one). A booking of extras only is allowed, as the server always allowed any non-empty list. The kept food list (S-1) keeps extras too. Packing and the bag pages mark them "Extra". The demo's bag still to pack (student 202300003) has a dozen eggs booked. Tests: a booked extra in a full list and two breads refused (server), a missing extra uses no backup, the counter refuses a second bread, the kept list keeps one extra of each (page), and the browser test books an extra.

## 2026-11-15 (late): the Stock page rebuilt

Prakash, trying the page: everything was piled on top of everything else, tiring to look at. Every food row had three stock buttons, Count it and Edit, every item had Rename, Change photo, Remove photo and "+ Add a variety", and adding a category was in a box at the very bottom. "Leave it empty if nobody will count it" wasn't how a university site should talk. He called it the most important page in the app, since nothing works without stock. Asked first, he chose: two tabs, a laptop at a desk as the main screen, all four stock options kept on every row, and a new category made inside Add food.

**Two tabs, one job each.** *Check the shelf* is the check before booking opens (I8): a table with one line per food, its stock now, when it was last checked and by whom, and four joined buttons (In stock, Few left, Out of stock, Count). Count opens a box under that line only. Food that needs checking has a gold edge and a small "Check" badge, and "Show only these" hides the rest. Nothing else is on this tab. *Food list* is for changing the list: each food is one line (photo, name, its varieties and their tags) with one Edit button, and Edit opens everything about that food in one panel: the photo, the item's name, and each variety on one line (name, tags, Hide from students). The tab is kept in the address (`/stock?tab=food`), and one search box works on both tabs (category, item or variety name; `pickFood` in stockTools.ts, with tests).

**The chosen stock button is a soft claret wash with a tick, not solid claret.** With one chosen button on every row, solid claret made a wall of colour. A new theme colour, `--choice-on-bg` (claret at about 8% on white; claret words on it are 7.6 to 1).

**Add food.** "+ New category" is the last choice in the Category list: it opens a box for the name, and Add food makes the category first, then the food in it. "+ New tag" sits at the end of the tags, and the new tag is ticked at once. Stock is a plain choice: **In stock** (students can book it until it's marked Few left or Out of stock) or **A set number** (for food shared out exactly). Every empty box is marked at once before anything is sent. Item and Variety have short examples instead of long instructions. The old "Categories and tags" box at the bottom is gone; categories are renamed from their heading, and empty ones are listed at the end of the Food list so they can still be renamed.

**Editing.** Tags are saved as soon as a box is ticked (no Save tags button). A name shows Save name only after it's changed. "Hide: we don't get this any more" became "Hide from students", and "Show again" brings it back.

**Found on the way: radio dots were styled as text boxes.** The site's text-box style left out tick boxes but not radio dots, so a radio got a text box's height and padding and sat below its words. The Stock form is the only place with radios; forms.css now leaves them out too.

**Why not the other layouts.** One list with a side panel for each food would have kept the daily check and the editing on one screen, which is what made the old page tiring. Keeping categories and tags in their own section was the old way, and nobody found it. Phone-first wasn't chosen: Prakash said the page is mostly used at a desk; it still works at phone width (the columns stack).

Checked: 55 page tests (4 new for the search), a sixth browser test (count a food, mark one In stock, search, add food in a new category with a new tag and a set number, add a photo, rename, tick a tag, hide and show, find it on the check), axe clean on every view at 1280 and 390 pixels. No server change.

**Second round, the same night (Prakash, after trying it): grouped by food, not by category.** Under Breakfast, the first version listed cereals, jams, oats and peanut butter in one run ("Bran flakes Cereal, Raspberry jam Jam..."), which was jumbled. He wanted all the cereals together, then all the sauces, and so on. Shown three sketches, he chose: *Check the shelf* has **one box per food** (Cereal, Cooking oil, Jam...), A to Z, with only its varieties inside, and the category headings (Breakfast, Cooking) are gone from this tab (`foodsAtoZ` in stockTools.ts, with a test). The *Food list* is now **a grid of photo cards**, one per food, A to Z, each with its category, name and how many varieties; clicking a card opens that food in a window (the browser's own dialog: Escape or a click outside closes it) with its photo, name, and each variety's name, tags and Hide. Not chosen: boxes under category headings, and a list of foods on the left with one food at a time on the right. One word everywhere: "varieties" (the cards had said "kinds" in a draft). The browser test now opens the food from its card.

**Third round: Canned is a category, and categories are headings again.** Prakash liked the boxes per food, and asked for the same for his categories: "all canned items go together". Canned was only a tag; the canned food was split between Protein (baked beans, beans, chicken, tuna, chickpeas) and Vegetables (corn, peas, tomatoes), all of it canned. His choice: make **Canned a category** with all 8, and show each category as a heading with its food boxes under it, on both tabs (Breakfast, Canned, Cooking...). Two new things on the server, both for any staff member and both tested: **move a food to another category** (`PUT /api/items/{id}/category`, the new Category choice in a food's window), and **remove an empty category** (`DELETE /api/categories/{id}`, a Remove button next to each empty one). The database itself refuses to remove a category that still has food (its items point to it), so that holds even if someone adds food to it at the same moment. The sample food now has Canned instead of Protein and Vegetables. The working database was changed the same way through the same code (Canned made, the 8 foods moved, Protein and Vegetables removed), after a backup (session scratchpad working-db-before-canned.dump). The browser test now moves the new food to Canned and removes the empty category it leaves.

## 2026-11-15 (night): deleting food, and hidden food on its own

**Delete, for food added by mistake (Prakash: "real delete for all the items").** A **Delete** button for every food (at the bottom of its window, with a check: "Delete Cereal? Students won't see it, and it's gone from Stock. Old bookings and the weekly totals keep its name."), for each variety (next to Hide, with a "Yes, delete"; not on a food's last variety, since a food with no varieties shows nothing), and for an empty category. What happens depends on the food's history, and the database decides it: the server tries to remove the rows, and if anything still points to them (an old booking, the weekly totals) the database refuses, and the row is kept instead, marked `deleted_at`, with every variety hidden. So food added by mistake is removed for good, and food with history is gone from every page while old records still show its name. Why not always remove for good: old bookings and the weekly totals point to the food, and removing it would break them or change what they say. Why not refuse when there's history: Prakash wanted delete for all food. A migration adds `deleted_at` to categories, items and varieties; the name rules now count only food that isn't deleted, so "Baked beans" can be added again later; a database rule says a deleted variety is always hidden too, so every page that leaves out hidden food leaves out deleted food without any change. A deleted food can't be counted, shown, renamed or given a new variety (404). Rule I9 says all this. Six new server tests, and the browser test deletes a variety, a category and a food.

**In use | Hidden on the Food list.** Hidden food was mixed in with food in use. Prakash asked for a filter rather than a section at the bottom: **In use** (food with a variety students can see) and **Hidden** (food with a hidden variety), each with its count. A food with both shows in both. The browser test hides a food, finds it under Hidden and shows it again.

**Smooth mouse-wheel scrolling on every page.** Prakash: scrolling felt "hard and harsh". Nothing on the pages slowed it down; it's how a mouse wheel works on Windows, where each notch jumps the page about 100 pixels at once. Now a notch moves a target and the page glides to it (12% of the way each frame, the same speed on 60 Hz and 144 Hz screens), so several notches become one smooth movement (`ui/smoothScroll.ts`, started in main.tsx, with tests for its sums). Left to the browser: trackpads and phones (already smooth), anyone whose device asks for less movement, Ctrl + wheel (zoom), the keyboard and the scroll bar, anything that scrolls by itself (a list, a food's window), and the page behind an open window. If something else moves the page mid-glide (a link, the app scrolling to the top), that wins. Why written here and not the Lenis library: installing a new package wasn't allowed in this session, and the job is about 80 lines. Checked in Edge: one notch moved 12, 22, 32... and settled at 100; three quick notches moved 301 pixels; a trackpad-sized step of 8 moved 8; in a food's window the window scrolled 300 and the page behind 0.

## 2026-11-15 (late night): the UX review, batch 1, the bugs

A second reviewer went through every page as a student, a volunteer and a coordinator, at phone and laptop width, on the demo (Claude outputs/ux-review/UX-REVIEW.md, not in the repository). Prakash asked for all of it to be built, except reordering the staff tabs (he said leave it) and the "independent project" line (A1, already a No on 14 Nov). This batch is the twelve bugs.

**The next pickup is always a real pickup day (B2).** "Your next pickup can be on Wednesday, December 16" named a day with no pickups, and a student might come in on a Wednesday. The rule is unchanged (F1 still compares with the first date the gap allows), but every sentence and date shown now names the first pickup day on or after it: a day already made counts if it isn't closed, a later date counts if its weekday has pickup hours (`first_pickup_day_from` in services/booking.py, looking up to 60 days ahead). A blocked student's Book page says it once at the top ("You can book again from Thursday, December 17."), and the days inside the gap say "Too soon for you" instead of a green "Booking open".

**Each bag shows its own times (B1).** A handed-over bag said "Picked up by Sam at 12:30 p.m.", which was when Sam packed it. The queue now sends when and by whom it was picked up, and Packing has three groups: To pack, Packed (on the shelf), and Picked up (grey rows, with no-shows). A bag still to pack once its pickup time has come gets a gold "Late: pickup was 3:50 p.m." tag; the server says when (`late`), since a phone's clock may be wrong and the demo's clock is moved.

**Plain words for every form problem (B4).** Pydantic's own messages ("Input should be a valid integer, got a number with a fractional part") reached the page when a box had no message of its own. The server now turns them into plain words ("Type a whole number.", "This box is needed.", "Use at most 60 characters.") in one place (`plain_words` in main.py). Messages written for a box are kept as they are.

**The app's own boxes everywhere.** Settings, Close a day, Close dates and Move booking times had the browser's grey bubbles (B10); they now have red messages under each box, like every other form. Make coordinator, Make volunteer and Switch off used the browser's confirm(); they use the app's own box, now shared (`ui/ConfirmDialog.tsx`). Close dates asks first ("Close 5 pickup days? Every pickup day from Monday, December 21 to Tuesday, January 5... This cancels 3 bookings.").

**Smaller ones.** The Back button after logging in or setting up skips the login page (B5). After cancelling, the page goes to the top, where "Your booking is cancelled" is (B6). A fix made on a later day says "Fixed to picked up by Alex, Thursday, November 19 at 4:15 p.m.", not "Picked up at 4:15" under Monday (B7). A login that runs out on a page sends the person to Log in with "You were logged out, so please log in again.", and staff go back to the page they were on (B8). A day whose booking is over shows the walk-in hours instead of 24 "Free" times (B9; the public pickup days now include the pickup hours). No double full stop after a time (B11). A volunteer opening a coordinator page gets a heading and a button back to the counter (B12). After a first walk-in, the setup code says "New account made" (B3). Log in has "Show the password", and an empty Log in marks both boxes. Hand over and Walk-in tick their last step when done. Pickup days marks Today (from the server's clock).

**Buttons that can't easily be undone look different.** Switch off, Close this day, Close dates, Cancel this booking and Delete food have a grey edge and a warning sign, with a gap before them in a row; in an "Are you sure?" box, their Yes is the filled button. Still no red: the site's colours stay claret, gold and grey.

**Settings warns before losing changes.** Once something is changed, the Save bar stays at the bottom of the screen with "You have changes that aren't saved.", and leaving asks first: a link in the app opens our own box, and closing or reloading the tab gets the browser's own question. The app uses `<BrowserRouter>`, which has no `useBlocker`, so `ui/useLeaveWarning.tsx` catches link clicks itself. Settings now says "Students per time", "Backups per booking" and "varieties", the words the rest of the app uses.

Checked: 665 server tests (5 new or changed for B1, B2 and B4, and the old sentences updated), 59 page tests, the 6 browser tests (the walk-in one had been checking for the wrong heading of B3), and a look at every changed page in Edge on the demo.

## 2026-11-15 (late night): the UX review, batch 2, shorter pages

**The counter and walk-ins: the shelf as a short list, not photo cards.** For a bag that was short, 31 big food cards came between the bag and the card box, so "Hand over" was 2,400 pixels down on a laptop and 8,400 on a phone; a volunteer with a queue might not find it. Now the shelf is a list: a small photo, the food, and one line per variety with its Add or − 1 + buttons, under a search box ("Find food, like beans"; every word must match, and food already chosen always stays, `shelfMatching` in counterTools.ts, with tests). The list scrolls inside its own box (at most 26rem, or 60% of the screen), so the card box and Hand over, or Record, are a short way below. The short-bag page went from 2,871 to 1,607 pixels on a laptop, and Walk-in on a phone from about 4,000 to 2,071. Record says how many things it records, like the student's Book button ("Record the walk-in (3 things)"). Why not photo cards here: volunteers know the food, and speed at the counter matters more than pictures.

**Choosing food on a phone: smaller photos, and a row of categories.** Prakash wanted to keep the photos (decided on purpose on 7 Nov). On a phone, each food card now has its photo as a small square on the left (5.5rem) instead of across the top, and a row of category buttons (Breakfast, Canned, Cooking... Extras) under the filters jumps to that category. Choose your food went from 11,500 to 6,338 pixels, and the first Add button is on the first screen. On a laptop the cards are as before. Buttons, not #links, so the page address doesn't change.

**The home page.** Only the first day that can still be booked is open; the others are folded to their date and status, and open with a tap. Days that are over or closed come last, on the home page and on Book. The food shows the first 6 with "See all 18 foods" (a diet filter shows everything that fits). The home page went from 14,500 to about 4,500 pixels on a phone.

**Only taken times get a word.** 24 green "Free" labels said nothing a plain button doesn't; now only "Taken", "Full" and "Just taken" show. Screen readers still hear "free".

**A shorter header on a phone.** Log out sat on its own line, and staff tabs took two or three lines (135 to 228 pixels, up to 28% of the first screen). Now the name and Log out share the first line (for staff, the MUN mark alone, so the username fits too; the name is still read out), and the tabs are one row that scrolls sideways, with the tab you're on brought into view.

**Found on the way: hidden words stretched the page.** The words only screen readers hear are placed with `position: absolute`. Inside a box that scrolls, they escaped it and made the page 1,300 pixels longer, empty at the bottom. The scrolling boxes are now positioned, so the words stay inside.

Not done, as Prakash chose: the staff tabs keep their order, and staff still land on Counter.

Checked: 63 page tests (4 new), the 6 browser tests (the close-a-day one now opens the folded closed day on the home page), page heights and axe (no problems) on the demo in Edge at 375 and 1366 pixels.

## 2026-11-15 (late night): the UX review, batches 3 and 4, page details and accessibility

**Your booking says where the bag is.** At 4 pm, a student whose time was 3:30 saw their code and food, but not that the bag was ready or that they could still come. The server now sends one line by its own clock (the phone's may be wrong): "Your bag is being packed." once booking closes, "Your bag is packed and waiting for you." once it's packed, then "Your time was 3:30 p.m., and you can still come until 7:30 p.m.", and "Pickup hours ended at 7:30 p.m." (`bag_news` in routes/booking.py, with a test). **"If you can't come, please tell the food bank" is gone**: the site gives no way to tell them. It now says what really happens: "you don't need to do anything: your food goes back on the shelf for others", and whether a missed pickup counts for the 30 days (the `no_shows_count` setting). Not done yet: where to go (building, room) and the food bank's contact, which need the food bank's own details.

**Stock.** The Add food hint pointed at an Edit button that no longer exists; it now says to click the food's card. On Check the shelf, food nobody counts said "In stock" twice (a badge and the ticked button); the badge is gone, and counted food still says "4 can be booked". A search that finds nothing says "No food matches 'zzz'." once, with Clear the search, instead of "Nothing here." under each section. Name boxes are wider, stop at 60 characters (the server's limit, which before only showed after Save), and count the last 15.

**Accounts.** "Log them out everywhere now" is hidden once "This card is new here" shows: a new card has nothing to log out of.

**Weekly totals on a phone** are one small card per week, each number with its label, instead of a table cut off on the right.

**The focus ring in the header was claret on claret, but only on the built site.** The reviewer was right, and reading the CSS didn't show why: header.css gives `.top a:focus-visible` a white ring. When the CSS is built, the packer merges forms.css's focus rule for inputs, buttons, links and the file box into one `:is(...)`, and an `:is()` is as strong as its strongest part, the file box's `label:focus-within:has(input[type=file])`. That beat the header's rule, so the dev server looked right and the real site didn't. The header's rule and the toast's (white on dark too) now have three classes. Checked in Edge on the built site: every header link and Log out has a white ring.

**Smaller accessibility fixes.** On a short screen (under 500 px high, like a laptop at 200% zoom) the hold bar scrolls away with the page, so the two sticky bars no longer cover about 40% of the screen; the slim Book bar stays. The food's name, which opens its card, is 44 px tall like every other button (it was 28). The smallest text is 14 px (the Check badge and the category over a food card were 12.8). The Stock tab is read as "Check the shelf, 9 to check", not "Check the shelf9 to check".

Checked: 666 server tests, 63 page tests, the 6 browser tests, and axe (clean) on Your booking, Choose your food at 200% zoom, Check the shelf, a search with no match, a food's window, a new card on Accounts and Weekly totals on a phone.

## 2026-11-15 (late night): a footer with the food bank's own details

Prakash pasted the Campus Food Bank's page from mun.ca and asked for a footer from it. Every page now ends with three short columns: **Where** (basement of the Global Learning Centre, formerly Corte Real, Burton's Pond Apartments; room CA1000, next to the elevator; building 40B on the campus map), **Hours** (with "Closed when the St. John's campus closes for bad weather."), and **Contact** (foodbank@mun.ca, and how to arrange a donation outside client hours). Your booking now says where to go under the code, and "Questions? Email foodbank@mun.ca". That was the one review item left waiting for the food bank's details.

**The hours come from the settings, not the page.** A new public address, `GET /api/pickup-hours`, gives the weekly hours in words ("Mondays, 3:30 p.m. to 7:30 p.m."), so the footer changes when the coordinator changes the hours. The place and the email are written once, in `frontend/src/foodBankInfo.ts`; they change rarely, and a setting for them can come later if the food bank wants to edit them itself.

**Left out on purpose.** The food bank's privacy notice: it describes the food bank's own records (name, MCP number, date of birth, address, shared with the Community Food Sharing Association), which this app never collects (P3), so it would mislead here. The calendar file still has no place in it: its title never says "food bank" (review S-5c), and a room number would say it for us.

Checked: 667 server tests (1 new), 63 page tests, the 6 browser tests, and axe clean on the home page at phone and laptop width and on Your booking.

**Shorter, the same night (Prakash: too big).** The footer now has Location (Room CA1000, Global Learning Centre; Basement, next to the elevator), Hours, and Contact (the email only). The weather line, the donations line, the old building name and the campus-map line are gone. It uses MUN's footer colours: white words on MUN black (#231F20) with a claret line on top, and a white focus ring (three classes strong, like the header's). Your booking says "Where: Room CA1000, Global Learning Centre (basement, next to the elevator)". Axe clean on the footer at phone and laptop width.

## 2026-11-15 (late night): Walk-in asks about the old system only for a new card

Prakash: a student who already booked online, or came before, has their pickups in this system, so the volunteer shouldn't have to look them up in the old records. Only a student new to this system needs the old system's help. Walk-in now works like Setup code has since 14 Nov (review S-4): the page sends the card number alone; if the card has an account, the 30 days are worked out from its pickups here and nothing else is asked; if it's new here, the server answers with the question under the old-system box ("This card is new here. Choose their last pickup in the old system, or tick..."), and the page opens it with a calm note, "This card is new here: one more question." Recording a walk-in for a new card without the answer is refused the same way, so it can't be skipped, and nothing is made until it's answered. Changing the ID number hides the question again. The model that required the answer every time (`OldSystemAnswer`) is gone; Setup code and Walk-in share `OldSystemIfNew`. Two new server tests, and a second Walk-in browser test (a student with an account is refused for the 30 days without being asked). CONSTRAINTS F1 says so.

## 2026-11-16 (just after midnight): a fuller demo, for the video for the food bank

The meeting with the Campus Food Bank moved to Tuesday 17 November, 2 pm, and Prakash will show a recorded video of the system as well as slides, so nothing depends on the room's Wi-Fi. For the video, every page needs something on it, so `app.demo` now tells a fuller story (the full list is at the top of backend/app/demo.py): ten bags today (two picked up, four packed, one short, one with a backup swapped in, four to pack, one late and flagged because sunflower oil ran out, one being packed by Admin), a first-time walk-in, last Monday with three pickups and a fixable no-show, next Monday opened early with three bookings, the Christmas break closed ahead, stock in every state (checked this morning, counted, few left, out of stock, booked out, to check, hidden), staff in every state (a coordinator, a volunteer, one waiting for a password, one switched off), and six past weeks of weekly totals.

**The past weeks' totals are made up**, and only in the demo: without them Weekly totals showed "fewer than 5" everywhere, which looks empty on a video. The real page only ever shows real pickups.

**New logins (Prakash's choice):** Admin / Admin123 (coordinator), Staff / Staff123 (volunteer), and Student123 for every student, in the demo, in `app.dev_accounts`, and set the same way in the working database (through a setup code and the normal password change, nothing else touched). The browser tests use them; three tests were moved off the demo's new data (another new volunteer's name, the 4:20 bag, Brown rice instead of the now-hidden rice crisps). All 7 pass.

## 2026-11-18: a Python checker, and one test run per pull request

**Ruff checks the server's code** (`ruff check .` in backend/, its settings in pyproject.toml). The pages already had oxlint and the type check in CI; the Python side had only the tests. Ruff now runs before the tests and fails in seconds. The rules are listed by name (likely bugs, unused or undefined names, imports in order, newer Python syntax), so a newer Ruff can't quietly add more. Long lines aren't checked: comments and messages are kept on one line on purpose. Its first run found 145 things. Ruff fixed 136 itself (imports put in order, `Optional[X]` and `Union[...]` written with `|`, unused imports). The other 9 by hand: the three jobs whose lambdas used the loop's variable now keep their own copy (harmless before, since `job()` runs them at once, but safe if that ever changes), an unused name in the demo, `zip(..., strict=True)` where both lists must be the same length, and `pairwise()` in one test. The migration template uses the new syntax too, so new migrations pass. Nothing behaves differently: all 669 server tests pass.

**Why not the formatter as well (`ruff format`):** it would rewrite 2,400 to 9,700 lines, depending on the line length, and bury every line's history under one commit, with no change in behaviour. It can come later, in a commit of its own, if wanted.

**CI runs once per push to a pull request.** It ran on every push and on every pull request, so each push to a pull request's branch tested the same code twice. Now it runs for pull requests, after every merge to main, and by hand from the Actions tab. A newer push to the same pull request stops the older, out-of-date run. The library checks (`pip-audit`, `npm audit`, M4 above) run at those times too.

## 2026-11-18 (evening): every page and every step opens at the top

Prakash (17 Nov): pages opened scrolled to the bottom, for example after booking. The cause: changing page only swaps what's under the header, so the browser kept the old place on the page. A tab clicked at the end of a long page opened the next page at the same height, which on a shorter page is its bottom. The same happened inside a page when it moves to its next step without changing address: Book (the times, the food, "You're booked!"), Hand over, Walk-in and the setup code.

**What it does now.** `Layout.tsx` goes to the top on every new address. `useTopOnNewStep` (ui/hooks.ts) goes to the top when a page moves to a new step, but not when the same step just shows new data (the times refreshed every 20 seconds, say), so the page never moves under someone's finger. Both run before the browser paints, so the old place never flashes. Packing already went to the top after Packed and Undo, and is left as it was. The two smooth scrolls to the top in Book (after booking, after cancelling) are gone, because the step change covers them.

**Back and Forward open at the top too.** Left to the browser, Back puts back where you were on that page. Prakash asked for every page to open at the top, and the pages here are short enough that losing your place costs little, while landing at the bottom of a page confused people. So `main.tsx` tells the browser not to (`history.scrollRestoration = 'manual'`). Easy to undo if volunteers miss it.

Checked: a new browser test clicks a tab with the page scrolled to the bottom, on a phone and on a laptop, and goes Back; the booking, walk-in and hand-over tests now check the top after each step. Without the fix, all of them failed (the page stayed 418 to 936 pixels down). All 9 browser tests and the 63 page tests pass.

## 2026-11-18 (late): idle release, a held time is let go when nobody is there

Prakash (18 Nov): like a bank app, a student holding a time who does nothing for about 3 minutes should lose it, so it opens for others, with a warning and a countdown first. Only while a time is held, nothing after booking. The 10 minutes still end the hold however busy the student is.

**The server decides, not the page.** A locked phone, or another app in front, stops the page's timers, so a page-only timer would keep the time for the full 10 minutes. The holds table now has two times: `held_at_most_until`, the end of the 10 minutes, which never moves, and `held_until`, when it's let go if nothing more happens: 3 minutes on at first. Every check that a hold is live already read `held_until`, so none of them changed, the 5 seconds of grace (review C1) and the lock order included. A check in the database keeps `held_until` within the 10 minutes.

**The page says "still here" at most once a minute** (`POST /api/holds/still-here`), with how many seconds ago the student last did something. The server keeps the time until 3 minutes after that moment, never past the 10 minutes, never shorter than it was. So the 3 minutes count from the last tap exactly, with one small request a minute per active student (about 6 a second at 5 pm with 370 students), not one per tap. Trusting the page's count costs nothing: a student can only keep their own time, within their own 10 minutes. Why not every 10 seconds: six times the requests for nothing more. Why not a live connection (WebSocket): a new kind of server work for one small message a minute.

**What counts as doing something:** a tap, the mouse moving, a key, the mouse wheel, a touch. Not the `scroll` event itself: the page scrolls by itself too (a new step opens at the top), and that isn't the student. Once the warning shows, only "I'm still here" (or Escape, or a tap outside the box) keeps the time, not a mouse passing over.

**20 seconds of warning, not the 15 first asked for:** WCAG 2.2.1 (Timing Adjustable) asks for at least 20 seconds to keep a time limit going with a simple action. One constant in `pages/idleRelease.ts`.

**When the page lets go**, it tells the server too (`DELETE /api/holds`), so the two always agree, even if the phone's clock ran fast, and "Keep 4:00 p.m." starts a fresh hold. The times page says it first: "kept for you for 10 minutes while you choose your food, but let go if you do nothing for 3 minutes".

**A setting:** "Let go if away, minutes" on Settings, 3 by default, 1 to 60. As long as the hold time turns it off. The tests turn it off (tests/helpers.py) so each test of the 10 minutes stays about the 10 minutes; tests/test_idle_release.py turns it on.

Checked: 692 server tests (21 new), 72 page tests (9 new, the rules of what the page does each second), and all 10 browser tests, one new: a student holds a time, waits, gets the warning, presses "I'm still here", waits again, and loses the time, with the browser's clock moved on so it takes a second. Screenshots on a phone and a laptop in docs/explainers/idle-release.html.

## 2026-11-18 (night): 3 missed pickups in a year pause online booking

The president's ask after the 17 Nov meeting: after 3 no-shows, no more online booking. Prakash said "go with your recommendations" on docs/explainers/no-shows-plan.html, which has the full reasoning.

**Rolling 12 months.** Each miss counts for 365 days after its pickup day, then drops off. Not from when the account was made (Prakash's first idea): two students with the same three misses would be paused for a week or for almost a year, depending only on the account's date. Not per term (term dates to keep, and a miss on 20 December would vanish on 1 January), not "3 in a row" (one pickup in between resets it), not a fixed pause (when it ends, the misses are still recent).

**Only online booking pauses.** Walk-ins still work: they only take food nobody booked, so they waste nothing, and food is a basic need. The check sits in `why_not`, so it runs before holding a time and again at Book.

**Told first.** The times page says the rule, a note after one miss, a warning when one more would pause it, and the pause itself with the day it ends. The booking page's "If you can't come, you don't need to do anything" (after cancelling closes) was wrong under this rule, so it now says a missed pickup counts. Before then: "Cancelling doesn't count as a missed pickup."

**A short chat ends it.** Any volunteer can turn online booking back on from the Walk-in page (`POST /api/walk-ins/turn-booking-back-on`), logged as `turned_booking_back_on`; the misses so far are marked forgiven and stop counting. Any volunteer, not only a coordinator: they're the ones who meet the student. A coordinator can excuse one miss for a good reason on Fix a pickup (`POST /api/fixes/{id}/excuse`, coordinator only, logged, and undoable with "Count it again"); the bag stays a no-show in the weekly totals. A no-show fixed to picked up stops counting.

**What's kept:** a new `missed_pickups` table with only the date of each miss (and the bag, while its details exist), because booking details go after 90 days (P7) and a year needs more. The jobs delete each row once it stops counting (P14). No-shows from before today aren't copied in: nobody was told they'd count. Two settings: `no_show_limit` (3; 0 turns it off) and `no_show_window_days` (365).

**Left for later (Prakash's choice):** an "I can't come" button after cancelling closes, so a student who falls ill at 2 pm can say so and the food goes back on the shelf sooner. It touches packing.

**Demo:** 202300020 is paused (3 misses), and 202300006 has the warning (2).

Checked: 720 server tests (25 new in test_missed_pickups.py, and settings and database rules), 72 page tests, 13 browser tests (3 new: the paused student, the warned student, and a volunteer turning booking back on). Screenshots on the plan page.

## 2026-11-19: walk-ins choose in person, nothing to select

Prakash (19 Nov): the student is standing at the shelf and picks their food themselves, so making the volunteer search for and select every item on the Walk-in page is slow, busy work for nothing. Take it out.

**The Walk-in page is now two steps:** check the card, then one "Record the walk-in" button. The pickup gap, the old-system question for a new card, cancelling a later booking (W4), the paused-booking box and the setup code all stay as they were. The limits are shown as one line ("up to 13 things, at most 1 of any one food, plus one of each extra"), so the volunteer can say them without ticking anything. Keeping to them is the volunteer's job, as it already was for extras at the hand-over counter (E4).

**What we give up, accepted:** (1) Food with a number (a few foods, like 6 jars from one donation) isn't taken off when a walk-in takes some, so the app can show more than the shelf has. If a student books one that's gone, the packer taps Out of stock and a substitute goes in; a recount on the Stock page puts the number right. Most food has no number, so nothing changes for it. (2) The weekly totals still count each walk-in, but "Food given out" counts only bags and gap choices now. Both are in CONSTRAINTS.md, Known issues.

**The table stays:** `counter_items.walk_in_id` and its rules are kept, so walk-in food recorded before today keeps its meaning in the totals, and it's easy to bring back. No new rows use it. Why not drop the column: no data to clean up is gained, and a migration that deletes history is harder to undo than one line of code.

**If the board ever wants walk-in food counted again,** a quicker way than the old list would be one box, "about how many things", not item by item.

Also gone with it: the extras list on the counter page (`GET /api/counter` no longer sends `extras`; nothing else used it) and the `ExtrasPicker` on the page. The load test no longer sends walk-in food or counts it in the stock check. The step boxes at the top of a desk card now make one column per step, however many (they were fixed at three), so Walk-in's two fill the row.

Checked: 717 server tests (4 about walk-in food limits and stock removed, 1 new: a walk-in records no food and changes no number; the race over the last tin is now the same card at two walk-in desks at once), 72 page tests, all 13 browser tests (the walk-in one now checks there's no food list and the limits line shows). Screenshots in docs/explainers/counter.html.

## 2026-11-19: "Record this walk-in?" before recording

Prakash (19 Nov), after trying the new page: ask before recording, in case the button is pressed before the student has their food. A walk-in starts their pickup gap and can't be undone (Fix a pickup only fixes booked bags), so a press too early would block a student for 30 days.

**The box:** "Record this walk-in?" / "Please confirm that the student has collected their food. Once recorded, this can't be undone, and their next pickup will be on Monday, December 21." / Not yet, Yes, record it. If it cancels a later booking (W4), it says that too. The same ConfirmDialog as Switch off a volunteer, so every "Are you sure?" in the app looks alike. The real date, not "30 days": the gap is a setting, and a closed day moves the date (the demo's Christmas break makes it December 28), and the volunteer can tell the student.

**The date comes with the card check:** `POST /api/walk-ins/check` now answers `next_pickup_on` when they can be served, worked out like the date after recording (today plus the gap, moved to the first open pickup day).

**Why not instead (Claude's other idea, not chosen):** new button words ("They have their food: record it") and an Undo after recording. Prakash chose the box. An Undo is still possible later if mistakes happen anyway: a box that shows up every time gets clicked through after a while.

Checked: 717 server tests (the check's date tested against the date after recording, and not sent when they can't be served), 72 page tests, 13 browser tests (the walk-in one presses Not yet, sees nothing saved, then Yes, record it).

## 2026-11-19: the same movement everywhere

Prakash (19 Nov): the page slide works for some buttons and not others; make it the same everywhere, the button press too ("both").

**Why it was uneven:** a new page (a tab, a link) slides because React's `<ViewTransition>` in Layout.tsx animates every update made inside a transition, and the router makes page changes transitions. A new step on the same page (Check the card, Find the bag, keeping a time, Book, Next student) was an ordinary update, so the content just swapped.

**The fix:** `nextStep()` in ui/hooks.ts makes a step change a transition, so it slides by the very same rule as a tab: the old step fades and lifts away, the new one rises in. One animation, not a second copy to keep in step. Used on Walk-in, Hand over, Accounts (the setup code) and Book. Book's stage comes from the server, so it slides only when the stage really changes; the times refreshed every 20 seconds never move the page.

**What doesn't slide, on purpose:** small changes on the same screen, like ticking Picked, adding food, opening a box or the old-system question. The whole page sliding for each would be tiring at a busy desk. Rule: a new page or a new step slides; anything else stays put.

**Why not a CSS animation on each step instead:** it would move the page with a transform, and anything fixed to the screen inside it (the hold bar, the Book bar) would jump while it ran. The view transition animates a picture of the page, so nothing jumps.

**The button press:** every button and every link that looks like one now gives a little when pressed (scale 0.97). Three didn't: a time's button on a laptop (its hover lift hid the press), the header's Log in link, and the Student/Staff switch on the login page. The food name that opens a food card stays as it is: it's text, not a button.

Checked: a new browser test (e2e/motion.e2e.ts) counts the browser's view transitions: each step on Walk-in, Hand over and Book slides exactly once, and adding food or the old-system question doesn't slide. On the old code all 3 tests fail. 72 page tests, all 16 browser tests.

## 2026-11-19: a fuller footer

Prakash (19 Nov): the footer "looks very simple, like a skeleton". Three columns of plain text on black, with shouting capital headings.

**Now:** the MUN mark and "Campus Food Bank" with one line on what the app is for ("Food for MUN students. Book a time online, or walk in during pickup hours."), then **Find us**, **Pickup hours** and **Get in touch**, each with a white icon in a claret circle, and a last line under a thin rule: "Campus Food Bank · Memorial University of Newfoundland". The hours are a list, one line per day, with a gold **Today** tag on a pickup day (Newfoundland's date, Monday 1 to Sunday 7 like the server). Four columns on a laptop, two on a tablet, one on a phone. Colours are new tokens in theme.css (`--footer-*`), all at least 9.5 to 1 on MUN Black.

**Only facts the app already has.** No copyright line (who owns the food bank's name isn't ours to say), no opening times other than the coordinator's own settings, no links we can't vouch for. A second line, "Your student number is only kept in a coded form.", came out the same day at Prakash's request.

Checked: 73 page tests (1 new, the weekday numbers), 16 browser tests. Screenshots in docs/explainers/footer/.

## 2026-11-19: Link2Feed, steps 1 and 2 (on the feature/link2feed branch)

Prakash (19 Nov): build the Link2Feed version now, on its own branch, and leave main as it is. Main is tagged v0.1.0, the version the president saw. The rules are L1 to L16 in CONSTRAINTS.md.

**Step 1: one file for Link2Feed (app/link2feed.py).** Our system needs three things from it: who has this MCP, their last visit at any food bank, and saving a visit. Until there's an API key, `PretendLink2Feed` answers from made-up people in a JSON file (git-ignored; memory only in tests). The real one goes in the same file with the same three functions, so nothing else changes when the key and the manual come. An answer's repr() leaves out the MUN number and the email, so a stray print or crash report can't show them (L2).

**Step 2: the MCP check before the times (L10, L11).** The booking page asks for the MCP before showing the times. Link2Feed finds the record, and its MUN number must be the logged-in student's: our database only has that number as a keyed hash (P2), so the record's number is hashed the same way and the two compared. Someone else's MCP and an MCP nobody has get the same words, and wrong ones count like wrong passwords (5 per 15 minutes, per student), so nobody can find out whether a roommate uses a food bank. Their last visit anywhere, plus the pickup gap, joins our own records in F1: whichever is later wins.

**Why a signed cookie for "checked", not a row in our database:** the row would be something learnt from Link2Feed, kept (L2). The pass ("student 12, until 7:30 pm, may book from 5 December", signed with our secret key) lives on the student's own phone for 2 hours, HttpOnly like the login cookie, good only for that student, and changing any part of it breaks the signature. Holding a time needs it (428 without, and the page asks for the MCP again). Book doesn't ask again: its hold was only given after the check.

**Why 2 hours:** long enough to type the MCP before booking opens at 5 pm and come back to it, which also spreads the Link2Feed questions out instead of 370 at 5:00. A visit somewhere else inside those 2 hours is the only thing it could miss.

**Why not before every page:** only booking needs it. A student whose every day is too soon, or whose booking is paused, sees why without being asked for their MCP.

**Tests:** conftest.py gives every test its own empty pretend Link2Feed and counts every student as checked, so the 700 tests about other things don't change. tests/test_link2feed_check.py takes that away and goes through the check: matches, someone else's MCP, a record with no MUN number, 5 wrong tries, a visit downtown, 2 hours running out, a changed pass, another student's pass, logging out, and every answer, cookie, log line and database row searched for the MCP, the email and the Link2Feed number.

**Demo:** every demo student is in the demo's own pretend Link2Feed with MCP = the last 3 digits of their ID number, 4 times (202300005: 005005005005). 202300021 had food at another food bank 10 days ago, so Link2Feed's visit makes Monday too soon.

**Not done yet:** the load test (backend/loadtest) holds times without the MCP check, so it needs that step before it runs again (it waits until the end anyway). The MCP is assumed to be 12 digits, Newfoundland and Labrador's: to confirm with the food bank.

Checked: 745 server tests (28 new), 73 page tests, 17 browser tests (1 new). Screenshots of the MCP step on a phone and a laptop look like the other forms.

## 2026-11-19: Link2Feed, step 3: the hand-over

**Both cards at the counter (L12).** The Hand over page has a second box, the MCP from the student's MCP card. The order in the route: Link2Feed first (the MCP's record must have the number on their MUN card), then ours (the bag is packed, the card matches the booking, P5), then the visit is saved in Link2Feed, then ours is committed. Asking Link2Feed first means nothing here has changed if it says no.

**The visit is saved by itself (L13).** If Link2Feed refuses to save, nothing is committed here either, and the volunteer presses Hand over again. If ours failed after Link2Feed saved, the second press saves the same visit again: the pretend Link2Feed treats that as one visit that day, and the real one must too (to check in the manual).

**Why the Link2Feed step is in the route, not in counter.hand_over():** the counter's own rules stay as they were, so the 37 service tests of them didn't change. The route tests and the privacy test go through Link2Feed with test students signed up in the pretend one (tests/helpers.py sign_up, MCP = last 3 digits of the ID, 4 times, like the demo).

**No wrong-try limit at the counter,** unlike the booking page: the volunteer is logged in, holds both cards, and looks people up in Link2Feed every day anyway.

Checked: 751 server tests (6 new), 73 page tests, 17 browser tests (the hand-over ones type the MCP and see "The visit is saved in Link2Feed.").

## 2026-11-19: Link2Feed, step 4: walk-ins

**Both cards, like a hand-over (L15).** The Walk-in page asks for the MUN card and the MCP card. Link2Feed's record for the MCP must have the same MUN number, their last visit at any food bank joins the pickup gap, and recording the walk-in saves the visit in Link2Feed, in the same order as a hand-over: Link2Feed's match, ours, Link2Feed's save, our commit.

**Gone from the Walk-in page:** the old-system question (Link2Feed is the old system), the "Give them a setup code now" button (passwords will come by email, L7), and typing the ID number twice. It was typed twice so a typo wouldn't block the wrong student for 30 days. Now a typo in either number doesn't match the Link2Feed record, so the check catches it without the second box.

**A first-timer** signs up in Link2Feed at the counter first (L4). The refusal says so: "New here? Sign them up in Link2Feed first." Our system still makes its own record of the card (a keyed hash) the first time it serves them, as before: that's how the pickup gap and the weekly totals count them.

**The services keep their old-system arguments for now,** unused by the pages, so the counter's own tests didn't change. They go with the setup codes (step 6).

**Demo:** 202300022 to 202300025 are in the pretend Link2Feed only, never here yet: first walk-ins, and later first passwords by email.

Checked: 754 server tests, 73 page tests, 19 browser tests (walk-in.e2e.ts rewritten: a first walk-in from Link2Feed, a walk-in too soon after last week, a visit at another food bank, and someone else's MCP).

## 2026-11-19: Link2Feed, step 5: a password by email

**No setup code (L7).** "Log in" has "New here, or forgot your password? Get a password link by email". The student types their MUN number and MCP. If Link2Feed's record for the MCP has that MUN number and an email, our system makes their account (the first time, with no volunteer named: a migration lets `students.created_by_staff_id` be empty) and emails a link to that address. The link works once, for an hour, and a new one replaces the old. Tapping it: choose a password, logged in, straight to Book. A forgotten password is the same link, and counts as a reset (R4), ending every other login.

**The same answer every time (L8):** "If these numbers match a Campus Food Bank record, we've emailed you a link...". Someone else's MCP, an MCP nobody has, a record with no email, and the right numbers all get those words. The email is sent after the answer (a background task), so the time taken doesn't give it away either.

**Limits:** wrong numbers count like wrong passwords, 5 per 15 minutes for a number and 50 for a computer, but on their own: someone trying numbers here can't slow the real student's logging in. And one email every 2 minutes at most, so nobody can fill someone's inbox.

**The link:** `SITE_URL/set-password#secret`. The address comes from the `site_url` setting, never from the request: a request claiming to be for another website would otherwise get a link pointing there (password-reset poisoning). The secret is after the #, which browsers never send to a server, so it can't land in a server log; the page reads it and takes it out of the address bar. Only its keyed hash is saved, in setup_codes, like a setup code.

**Email:** app/mail.py, like app/link2feed.py: one file, a `send()`, and a pretend service until the food bank has a real one (question P9: from which address). The pretend one writes to a file that stands for the students' inboxes, and the Pretend inbox page (/pretend-inbox) shows it, for the demo. Our database never keeps the address (L2): a test searches every answer, log line and row for it, the MCP and the link's secret.

**Not yet:** the old student setup page redirects to the new one; the counter's student setup codes go in step 6.

Checked: 769 server tests (15 new), 73 page tests, 22 browser tests (3 new: the whole email flow from Log in to Book, the same words for numbers that don't match, and a used link).

## 2026-11-19: Link2Feed, step 6: the old parts go

With passwords by email (step 5), these had nothing left to do, so they went:
- **Students' setup codes:** the Students side of Accounts, `POST /api/student-setup-codes`, `POST /api/student/setup`, the student Set up page (`/setup` now opens Get a password link), and their service functions. Volunteers' setup codes stay: that's how staff choose a password (R3).
- **Accounts is for coordinators only:** with no students' codes, a volunteer has nothing there, so the tab shows for coordinators only, and the page says "For coordinators only" to anyone else.
- **The old-system question:** its form part, its page helper, its styles, and the services' old-system arguments. A date already typed before Link2Feed (12 to 19 Nov) still counts toward the pickup gap: the column stays, nothing writes it.

The demo, the dev accounts and the tests make students who already have a password with `accounts.student_for_demo()`, as if they'd used the emailed link. Nothing on the website calls it.

Tests of setup codes for students and of the old-system question went with them (28 server tests, 2 page tests); their replacements are in test_password_links.py and test_counter_api.py (Link2Feed at the walk-in desk).

Checked: 742 server tests, 71 page tests, 22 browser tests.

## 2026-11-19: Link2Feed, step 7: fixing a pickup after the day

**Where each visit is with Link2Feed (L14).** Bookings get one column, `link2feed_visit` (a migration that only adds):
- **empty:** not through Link2Feed, like a bag from before it. Fixes work as they always have (B6).
- **"saved":** handed over with both cards checked, and saved in Link2Feed. It can't be fixed back to a no-show: the Fix page says why. With both cards checked, the wrong student getting the bag should almost never happen, and taking a visit back out of Link2Feed would mean keeping Link2Feed's number for it.
- **"waiting":** fixed to picked up after the day. The student isn't there, so there's no MCP to tell Link2Feed whose visit it was. The Fix page says "Not in Link2Feed yet". Our own pickup gap counts it at once.

**When a waiting visit is saved:** the next time the student's MCP is typed and matches: the booking page's check, a hand-over, or the walk-in desk's check (even when they can't be served that day: their MCP matched, so Link2Feed should know). It goes in with its real date. The booking is marked "saved" first, then sent, all in one transaction: a fix back at the same moment either waits and then can't undo it, or goes first and nothing is sent. Saving it twice is one visit.

**Why not keep the MCP until then:** the rule is to keep nothing from Link2Feed (L2). The column says only where the visit is, nothing about the person.

Checked: 750 server tests (8 new in test_link2feed_fixes.py), 71 page tests, 23 browser tests (1 new: fix a no-show to picked up, see "Not in Link2Feed yet", fix it back).

## 2026-11-19: the food bank closes at 7 pm

Prakash: the food bank is open until 7 pm, not 7:30. **Pickup is now 3:30 to 7 pm on Mondays and Thursdays, and no-shows are at 7:30 pm** (was 8 pm). That keeps the same half hour after closing, so a student who is late or stuck in a queue still gets their bag (Prakash chose 7:30 over 7:00). A day now has 21 ten-minute times, not 24, and walk-ins stop at 7 (W3). Packing is allowed from 12 pm until 7:30 pm (K1).

Changed: the sample settings (`app/sample_data.py`, used by the demo and a fresh database), README, CONSTRAINTS and the explainer pages that state the hours (each says "Updated 19 November" at the top). Records of past events (the load test, the old questions list, the overnight notes) keep the times they had. The tests use their own hours (`TEST_SETTINGS`), so none of them changed.

**Not changed: the working database.** Its hours are settings. The coordinator can change them on the Settings page, and days already made keep the hours they were made with (S5).

## 2026-11-19: Pickup days for the time, Book for the food

Prakash, trying the demo: Pickup days and Book showed the same page before a time was tapped, and holding 4:00, going back to Pickup days, seeing 4:00 "Full" and tapping 4:10 still left him on 4:00. He chose: **Pickup days is where a time is chosen, Book is the food and the booking.**

- **Pickup days, for a logged-in student:** the MCP first (L10), then the times. A tapped time is held and Book opens on Choose your food. Visitors still see the introduction, the times (a tap goes to Log in) and the food list; students don't, since Book shows the food.
- **The time they hold says "Your time"** (filled claret), with "You're holding Monday at 4:20 p.m." and Continue at the top. Tapping another time moves the hold (the server always did: one hold per student). Before, their own held time showed as Full, and a tap on the home page reopened the old hold without a word: that was the 4:00/4:10 bug.
- **Change time** on Choose your food goes back to Pickup days **with the time still held**, so it isn't lost if the new one is taken. Before, it let the time go.
- **Book with nothing held:** "No booking in progress" and Choose a time. **Booked:** Pickup days says "You're booked for ..." with View your booking, and the times are only to look at (grey). **A time that ran out** opens Pickup days with "Hold 4:20 p.m. again". **Cancelling** opens Pickup days with "Your booking has been cancelled."
- **Online booking paused:** a card with an icon instead of one line at the top of an empty page: what happened, that walk-ins still work, the date it comes back, and that a volunteer can turn it back on sooner. On Pickup days the days are under it, to look at (walk-in hours); on Book it has a link to them.
- **A time held without an MCP check on this phone** (another phone, or the 2 hours are over): the MCP comes first, or a tap on another time would only be refused.
- Logging in, and choosing a password from the email, now open Pickup days.

**Why not hide Pickup days for students, or show the times only on Book:** Prakash chose this one. It also makes the steps match the pages: step 1 on Pickup days, steps 2 and 3 on Book.

Checked: 71 page tests, 24 browser tests (1 new: hold one time, go back, choose another, and the hold moves).

## 2026-11-19: professional wording, and no Link2Feed on the website

From Prakash's demo test: explanations students don't need ("We check it with Link2Feed ... It isn't saved", "The check lasts 2 hours"), long counter hints, Link2Feed named on screens, and messages that read like notes ("let go", "Is the server running?"). He asked for professional, consistent wording across the **whole app**. The rules are now in `docs/WRITING.md`.

- **No Link2Feed on the website,** anywhere: not in hints, messages, or the success screens ("Pickup recorded.", "Walk-in recorded."). Fix a pickup no longer says "Not in Link2Feed yet". The volunteer's mismatch message is "The MCP number doesn't match this student's record. Check both cards and try again. If they aren't registered yet, register them first."
- **Log in** has "Forgot password?" under the password field, and "New to the Campus Food Bank?" with **Set up your password** below. Both open the same page, titled "Reset your password" or "Set up your password". Its explanation is gone; the note at the bottom says to register at the counter first.
- **The password page says what happened (L8 changed, Prakash's choice):** the link was sent ("Check your email"), the numbers don't match, the record has no email, or a link was sent a moment ago. The one answer for everything confused real students. The cost, said to Prakash before he chose: someone holding both of a student's cards could learn whether they use the food bank. Wrong tries are still limited (5 per 15 minutes). The email is now "Set your Campus Food Bank password".
- **Fix a pickup:** every row has a tag in the same place: Picked up, No-show, or **Fixed pickup** (a new `fixed` flag: picked up after the day ended, which only a fix can do). Under it: "Marked as picked up at 3:35 p.m. by Staff", or "on Thursday, November 19 at 8:05 p.m." for a fix.
- **The wrong wording in scene 5b** ("handed over with both cards checked" for a fixed pickup) is now "Bag K3P's pickup has been recorded, so it can't be changed."
- **Server messages** (about 90 of them) and **page words** follow the same rules: "Booking closed" not "Booking over", "items" not "things", "Enter" not "Type", "released" not "let go", "couldn't be found. Please reload the page." for a missing record, "12 months" not "a year".

Checked: 751 server tests (1 new: the fixed flag; the password tests now check each answer), 71 page tests, 24 browser tests.

## 2026-11-19: smooth movement for Back, the folded days and messages

From Prakash's demo test: the browser's Back button, the folded pickup days and the new screens changed with no movement.

- **Back and Forward:** React finishes an update made during the browser's Back at once (it checks for a `popstate` event), so `<ViewTransition>` never runs there. `Layout.tsx` now makes the new page rise in by itself, like the tab slide (420 ms). Not on the first page, and not with less movement asked for.
- **Folded pickup days** open and close smoothly to their own height (`::details-content` and `interpolate-size` in polish.css). Edge and Chrome animate it; other browsers open it at once, as before.
- **Messages** (a refusal, a done box, a notice, a status card) slide down a little and fade in when they appear, instead of popping up.
- **Already sliding, now tested:** the MCP Continue button and Send link on the password page (one view transition each).

Checked: 71 page tests, 28 browser tests (4 new in motion.e2e.ts).

## 2026-11-19: paused booking says what to do, and turning it back on asks first

Prakash, after the re-test:
- **The student is told what to do,** not who can do it: "Want to book online again sooner? Please visit the counter and speak with a volunteer." (Prakash then took out "They can turn online booking back on for you.") The server's paused message ends the same way: "To book online sooner, please visit the counter and speak with a volunteer."
- **Turn online booking back on asks first** at the walk-in desk: "Turn online booking back on?", "They can book online again straight away, and their 3 missed pickups will no longer count. This is logged with your name." with **Yes, turn it on** or **Not yet**. It can't be taken back, like recording a walk-in.

Checked: the missed-pickup server tests (1 check added), 71 page tests, 28 browser tests (the walk-in test now tries Not yet first).

## 2026-11-20: two safety checks for the live server, and a few missing tests

From a check of the existing system (no new features until the board decides):
- **The easy-password accounts need `DEV_ACCOUNTS=true` in backend/.env.** `app.dev_accounts` refused any database not on this computer, but on the planned live server the database is on the same computer, so that check alone wouldn't have stopped it. Now it also needs the line in .env, which only a laptop has.
- **Password emails are refused while `SITE_URL` still says localhost on a server reached from elsewhere.** Every link would point at the student's own phone, nobody could set a password, and nothing would say why. Now the student sees "Something went wrong on our side", and errors.log says to set SITE_URL. Refused before anything is counted or saved. The request's address is only compared, never put in the link (password-reset poisoning stays impossible). The tests use `https://foodbank.example.ca`, like a live server.
- **Tests added** for rules that worked but weren't tested: another time on a day already booked, a day cancelled for them (not by them) can't be booked again, a miss forgiven at the counter can't be excused, and excusing twice is logged once.
- README: visits at any food bank count (not "the old system"), and the test counts.

Checked: 757 server tests, ruff, 71 page tests.

## 2026-11-20: fixes from the walk-through of the Link2Feed version

Every page as a student, volunteer and coordinator, on a phone and a laptop, with an accessibility check (axe) and wrong inputs on purpose. Nothing crashed and the Link2Feed checks all worked. Prakash said yes to all of these:
- **The MCP box shows the days under it,** to look at: when booking opens and which times are left. Before, a student saw nothing but the box. "Enter your MCP number to choose a pickup time."
- **Times a student can't take right now** (they have a bag, or booking is paused) have no border: a white box with a border looked like a button that did nothing.
- **The staff menu on a phone fades out at an edge with more tabs past it.** The scrollbar is hidden, so nothing said Packing and Stock were there to swipe to.
- **No "Canned" filter:** Canned has been a category since 15 November, with its own button, so Choose your food had two "Canned" buttons. Vegetarian and Gluten-free stay.
- **A wrong MCP at a hand-over** says "Check both cards and try again." without "If they aren't registered yet, register them first.": the student was checked when they booked, so it's most likely a typo. Walk-ins keep it, since a first-timer may not be registered.
- **Packing says "4 items",** not "4 things" (docs/WRITING.md). README too.
- **Accessibility:** the Book page has its "Your booking" heading when booking is paused, and the days' dates are h2 when the page's own h1 is right above them (h3 under the home page's "Pickup days" h2). They look the same.

Checked: counter and Link2Feed server tests, 71 page tests, 28 browser tests, axe clean on every page.
