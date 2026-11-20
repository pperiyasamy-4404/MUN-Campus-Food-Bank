# Constraints

The rules the Campus Food Bank Booking System must follow.

This is a prototype with sample data. The real rules will be agreed with the Campus Food Bank later. There are two kinds of rule:

- **Fixed rules** are built into the code and the database. They don't change.
- **Settings** are numbers the coordinator can change without touching the code. The values below are samples.

Rules marked **(under review)** are waiting on a decision. See questions-and-issues.html. Rule numbers stay the same when a rule is removed, so some numbers are skipped.

## Fixed rules

### Identity and privacy

- **P1** One person has one identity: their MUN ID number. Only one kind of ID is accepted, so no one can have two identities.
- **P2** The ID number itself is never stored. Only a keyed hash (HMAC) is stored, and the secret key is kept outside the database.
- **P3** No student names, emails, phone numbers or MCP numbers are stored anywhere, including logs. Nor anything else Link2Feed answers with (L2). Volunteers have a username, which can be a first name or a nickname.
- **P4** Volunteers never see the ID number or its hash. They see a booking code and the items.
- **P5** Booking online doesn't prove eligibility. At pickup, the volunteer types the number from the student's MUN card and the system checks that it matches the booking. With Link2Feed, they type the number from the student's MCP card too, and Link2Feed's record for it must have the same MUN number (L12). A student without their code (a dead phone, say) can be found by the card number instead (decided 12 November).
- **P6** To book, view or cancel, the student logs in with their ID number and password.
- **P7** Booking details are deleted after the retention period. Only totals are kept, such as pickups per week and items given out. Each day's totals are saved just before its details are deleted.
- **P8** Passwords are stored only as a hash, never as text. The setup page asks students not to reuse their MUN password.
- **P9** Wrong passwords are limited per ID number, so nobody can guess a password by trying many. It slows tries down instead of locking the account, so nobody can lock a student out on purpose.
- **P10** The ID number never appears in web addresses, logs or error messages. A test checks this.
- **P11** The secret key is backed up somewhere safe, outside the database. Without it, no card can be matched to an account.
- **P12** The coordinator sees totals by week, and any number from 1 to 4 shows as "fewer than 5". 0 shows as 0. The server hides the small numbers, so the real number never reaches the browser.
- **P13** Accounts with no pickup for a year are deleted. An account that never had a pickup counts from when it was made. An account is kept while it has a booking or walk-in on record, or a setup code or password link that hasn't run out.
- **P14** For pausing online booking (B7), only the date of each missed pickup is kept, and it's deleted once it stops counting, a year after it (18 November). Nothing else about the miss.

### How often

- **F1** A pickup must be at least the pickup gap after the person's last pickup. Days are counted as calendar days in Newfoundland time, from the date of the last pickup to the date of the new slot. For example, with a 30-day gap, after a pickup on Thursday 1 October at 5 pm the gap ends on Saturday 31 October, so the first slot they can book is on Monday 2 November. With pickups on Mondays and Thursdays, that makes 31 or 32 days in practice. Their last visit at any food bank in St. John's, from Link2Feed, counts too (L11). From 12 to 19 November, before Link2Feed, a volunteer typed a new card's last pickup in the food bank's old system; a date already saved that way still counts, and nothing asks for one now. A no-show fixed to picked up cancels a later booking that is then too soon.
- **F2** A person has at most one upcoming booking.
- **F3** Cancellations, whether by the student or the food bank, don't count toward the pickup gap.

### Days and slots

- **S1** Slots exist only during pickup hours.
- **S2** A slot never goes over its capacity, even when many people book at once.
- **S5** Booking for a pickup day opens at the booking open time and closes at the booking close time. All of a day's slots open together. With the sample settings, Monday's slots can be booked from Saturday 5 pm until Monday 12 pm, and Thursday's from Tuesday 5 pm until Thursday 12 pm (2 days before, decided 15 November; it was 5 pm the day before).
- **S6** Students can cancel until the booking close time. The cancelled slot can be booked by someone else straight away. A student who cancels can't book again for that same pickup day.
- **S7** The coordinator can close a day for a holiday, bad weather or the Christmas break, with a reason students see. Every booking that day is cancelled, even if it's already packed, and those students can book again. Packed bags are unpacked so the shelf matches the stock count. Bags already handed over and walk-ins already served stay recorded. A day can be closed until its no-show time, and a date up to a year ahead can be closed before its day is made. A closed day can be opened again only if closing it cancelled no bookings, because those students couldn't book that day again. Several days can be closed at once, from a first date to a last, with one reason, like "Christmas break, back on 7 January". Days already closed or over are left as they are (decided 12 November).
- **S8** The student picks a slot first and then chooses items. **Two pages (19 November):** the time is chosen on Pickup days and the food on Book, which also shows the booking. The time they hold shows as "Your time" on Pickup days, and tapping another time moves the hold to it. The slot is held for them for the slot hold time, with a countdown on screen. If they don't book in that time, the slot is free again 5 seconds later (so a Book pressed at the last second still counts) and they choose a time again: their food list is kept in that browser tab, and they can hold the same time again if it's still free (14 November). **Idle release (18 November):** a student who does nothing on the page (no tap, mouse, scroll or key) for the idle time loses the held time sooner, so it opens for others. 20 seconds before, the page asks "Are you still there?" with an "I'm still here" button. The server decides, so a locked phone or another app open for that long loses the time too. Only while a time is held: nothing like this after booking. A student can hold only one slot at a time. Before holding, the system checks the pickup gap, that they have no other upcoming booking, and that they didn't cancel for this day. It checks again when they press Book. If booking closed or the day was closed in the meantime, Book takes them back to the times and says why (14 November).
- **S9** The coordinator can move one day's booking open and close times, for example if the website was down, without changing the settings for other days. Only until booking closes, because packing starts then. Booking must still close by the time pickup starts.

### Items and stock

- **I1** An item is a kind of food, such as oats, pasta or canned chicken. Each item has one or more varieties, such as quick oats and steel-cut oats. Stock is kept per variety. The number is optional: most food has none and is just "In stock" or "Few left" (any volunteer can mark it). Only food worth sharing out exactly, like 6 jars from one donation, is counted. Food with no number can be booked by any number of students, and nothing is taken off or put back for it. When a packer taps Out of stock, it becomes 0 until someone checks the shelf (decided 12 November).
- **I2** Every variety has a category and dietary tags (vegetarian, halal, gluten-free, contains nuts).
- **I3** Each booking is for one person. It has up to the item limit, and at most the per-item maximum of each item, counting all its varieties together. For example, one canned chicken, even if there are several kinds and plenty in stock.
- **I4** Stock never goes below zero, even when two students take the last one at the same moment.
- **I5** Items are reserved when the booking is confirmed, not while the student is choosing.
- **I6** Cancelled bookings and no-shows return their items to stock. Food with no number has nothing to return. Food marked out of stock while packing gets nothing back until someone checks the shelf, because the shelf was found empty (14 November).
- **I7** Once a booking is made, its items and substitutes can't be changed.
- **I8** Volunteers or the coordinator check the food before each booking window opens, for example to add new donations: food marked out of stock while packing, and food with a number that was counted before the last pickup. Existing bookings keep the items they booked.
- **I9** Any staff member can hide food (students stop seeing it; it can be shown again) or delete it, for example food added by mistake (15 November). Food never booked or given out is removed for good. Food with history is kept so old bookings and the weekly totals still show its name, but it's gone from every page. A deleted name can be used again. A category can be deleted once it has no food.

### Extras

- **E1** Extras, such as eggs, bread and chips, don't count toward the item limit. Since 15 November students book them online with their food, on top of the limit. An extra can't be a backup, and none fills an extra's place: if a booked extra has run out when the bag is packed, the bag goes without it, and the sticky note says so ("Dozen eggs → none left").
- **E2** The app shows today's extras with how many are left, like food. Extras with none left aren't shown.
- **E3** A student gets at most one variety of each extra item. For example, one bread, even if there are several kinds.
- **E4** Booked extras go in the bag and count in the weekly totals, like food (since 15 November). Extras handed out at the counter with a booked bag aren't recorded: the counter has no extras section since 13 November (decided then, to keep the counter quick). So the weekly totals don't count them, and one of each (E3) is the volunteer's job there. Extras given to a walk-in aren't recorded either, since 19 November (W1). (Review C7, 15 November: the words now match the app.) A booked extra counts as the one of each at the counter too.

### Substitutes

- **U1** Students choose a variety, such as sunflower oil. Any brand or size of sunflower oil counts as sunflower oil. A different variety, such as peanut oil, is never given in its place unless the student listed it as a substitute.
- **U2** Students can list up to the substitute limit, ranked in order. A substitute can be any variety that isn't an extra and isn't already in the order. For example rice, or vegetable oil in case the sunflower oil is gone.
- **U3** Substitutes aren't reserved. Reserving them would hold back more stock per student that usually isn't needed, and other students couldn't book it.
- **U4** When packing, missing varieties are refilled from the substitute list in rank order. A substitute is skipped if it's out of stock or would give the student a second of the same item. Refilling stops when the order is back to its original size.
- **U5** Volunteers never give anything the student didn't choose. This keeps allergens out: a student who picked gluten-free pasta never gets regular pasta.
- **U6** If the substitutes run out too, the volunteer asks the student at the counter to choose from what's on the shelf, within the same limits, and records what was given.
- **U7** When a volunteer marks a variety as out of stock, every other booking that reserved it is flagged in the packing queue. Each of those bags opens with it marked out of stock, but the volunteer still has to look once and tap "Still out of stock" or "Found it" before Packed, so one wrong tap doesn't spread to every bag (decided 12 November).
- **U8** Every swap is written on a sticky note on the bag, for example "Sunflower oil → rice".

### Packing

- **K1** Volunteers pack on the pickup day, from when booking closes until the no-show time: with the sample settings, 12 pm to 7:30 pm (said so since 15 November). Most bags are packed before pickup starts at 3:30 pm, but a bag that isn't packed by then can still be packed until the no-show time, while the student waits.
- **K2** When a volunteer opens a bag to pack it, the packing queue says "Sam is packing". Anyone else who opens it is warned first, and can still pack it anyway (Sam went home, say). Packed, or undoing Packed, clears it (decided 12 November).

### Walk-ins

- **W1** Walk-ins are recorded in the same system. The volunteer checks the student's MUN card and MCP card and enters both numbers, Link2Feed checks they belong to the same person, the system checks the pickup gap (with their visits at every food bank), and the volunteer records the walk-in with one button. The student chooses their food from the shelf in person, within the same limits as a booking (the volunteer's job, shown on the Walk-in page as a reminder). What they take isn't recorded (decided 19 November: searching and selecting every item was slow, busy work for the volunteer while the student stood there). A walk-in who hasn't reached the pickup gap is refused. There's no override. This keeps the pickup gap fair (nobody can walk in one week and book online the next). The visit is saved in Link2Feed by itself (L13, L15). Someone not in Link2Feed signs up there first (L4).
- **W3** Walk-ins are served in their own line, by their own volunteers, side by side with online pickups. They don't use slots. They are served only during pickup hours (3:30 to 7 pm, the food bank's hours). A student with a booking can still collect their bag until the no-show time.
- **W4** If a walk-in already has an upcoming booking, the volunteer cancels the booking and serves them now.

### Booking life

- **B1** A booking goes booked → packed → picked up, or ends as cancelled or no-show.
- **B2** Only these moves are allowed: booked → packed, packed → booked (a volunteer undoing Packed on the wrong bag, before it's handed over, logged), packed → picked up, booked or packed → cancelled, booked or packed → no-show, and a fix between no-show and picked up (B6). For example, a cancelled booking can't be marked picked up.
- **B3** Volunteers mark a booking picked up when they hand over the bag. Only a volunteer's click counts: students can't mark their own pickup. A booking that isn't picked up by the no-show time becomes a no-show. The system does this by itself. A closed day has no no-shows.
- **B4** Clicking "Book" twice creates only one booking.
- **B6** A volunteer can fix a mistake afterwards: change a no-show to picked up, or back. Every fix is logged with who made it. Fixes should be made before the next booking window opens, so the pickup gap and the stock count are right in time. Fixes start once the day is over, at the no-show time. A bag that was never packed can't be fixed to picked up. With Link2Feed: a bag handed over with both cards checked is in Link2Feed and can't be fixed back to a no-show, and a bag fixed to picked up waits for Link2Feed until the student next types their MCP (L14).
- **B7** Missed pickups pause online booking (the president's ask, 18 November). 3 no-shows in the last 12 months, rolling (each counts for 365 days after its pickup day), pause a student's online booking. Walk-ins still work, so nobody is refused food. Students are told before booking, get a note after a miss and a warning when one more would pause it. Any volunteer can turn online booking back on at the Walk-in desk, after a short chat, and the misses so far stop counting; otherwise it comes back by itself when the oldest is a year old. A coordinator can excuse one miss for a good reason on Fix a pickup: it stays a no-show in the totals but doesn't count. A no-show fixed to picked up doesn't count. No-shows from before 18 November don't count. The number and the days are settings; 0 turns it off. Cancelling before booking closes is never a miss.

### Roles

- **R1** Students sign up in Link2Feed at the counter (L4). Their account here is made by itself: the first time they're served, or when they ask for their first password. They get that password, and a forgotten one, by email: they type their MUN number and MCP, Link2Feed checks they match, and a link that works once, for an hour, goes to the email on their Link2Feed record (L7, L8). Nobody at the counter sees or sets a student's password, and there are no setup codes for students (19 November).
- **R2** Volunteers log in, see the packing queue for their shift, pack bags and apply substitutes, hand out booked bags, serve and record walk-ins, update stock counts, add and rename food, categories and tags, and mark bookings packed or picked up. Since 19 November they don't make student accounts or give students setup codes (R1).
- **R3** The coordinator logs in to manage items, stock, settings, closures and volunteer accounts, and sees totals only. The coordinator creates each volunteer account and gives a one-time setup code. The volunteer sets their own password with it. Volunteers log in with a username the coordinator gives them. A volunteer who also uses the food bank has a separate student account. The first coordinator account is created once, by a setup script, when the system is installed. There can be several coordinators: a coordinator makes a volunteer a coordinator, or a coordinator a volunteer, on the Staff page, and can give any other staff account a setup code or switch it off or on. Nobody can change their own account there, so there is always at least one coordinator (11 November).
- **R4** Every volunteer and coordinator has their own login. The system logs who created an account, issued a setup code, recorded a walk-in or marked a pickup. A student whose password was reset sees "password reset on DATE".

### Time

- **T1** Times are stored in UTC and shown in Newfoundland time (America/St_Johns: UTC−3:30, or UTC−2:30 in summer).

### Link2Feed (agreed and built 19 November, on the `feature/link2feed` branch)

The rules agreed with Prakash on 19 November, explained with examples in docs/explainers/link2feed-rules.html. Until the food bank has an API key, a pretend Link2Feed with made-up people answers (app/link2feed.py). Each rule says whether it's built. The rules above (R1, P3, P5, F1, W1, B6) say how they work with Link2Feed.

- **L1** Link2Feed is the main record book: name, email, MCP, MUN number, household, the privacy agreement, and every visit at every food bank. (Link2Feed's own.)
- **L2** Our system keeps nothing it gets from Link2Feed: no MCP, email, name, household size or Link2Feed number. Each is used for that moment and forgotten, and never written in a log. *Built for the MCP check (a test searches every answer, cookie, log line and row).*
- **L3** Bookings, cancellations and missed pickups stay in our system. Link2Feed only hears about a student when they get food in person. *Not built yet.*
- **L4** First-timers sign up in person, in Link2Feed only. Nobody makes a student account at the counter any more: our system makes its own record of the card (a keyed hash) the first time it serves them or they ask for a password link. *Built.*
- **L5** Students learn the website's address by email: one to everyone at go-live, then from the volunteer at each sign-up. (The food bank's, not code.)
- **L6** Students log in with their MUN number and password, as today, with no MCP. *As built.*
- **L7** A first or forgotten password comes by email: MUN number and MCP, Link2Feed checks they match, and a link goes to the email on the record, working once, for an hour, and replacing any earlier one. The first one makes the account (with no volunteer named). At most one email every 2 minutes for an account. The link's address comes from the SITE_URL setting, never from the request, and its secret is after a # so it never reaches a server log. Until there's an email service, a pretend one puts the email in a pretend inbox page (demo only). *Built.*
- **L8** **Changed 19 November (Prakash):** that page says what happened: the link was sent, the numbers don't match our records, or the record has no email (come to the counter to add one). The one answer for everything confused real students; the cost is that someone holding both of a student's cards could learn whether they use the food bank. The email is sent after the answer. Wrong tries: 5 per 15 minutes for a number and 50 for a computer, counted apart from logging in. *Built.*
- **L9** Wrong or missing details (no MUN number or email on the record, a typo) are fixed at the counter, in Link2Feed. *Built for the MCP check: a record with no MUN number never matches.*
- **L10** To book, the student types their MCP first. Link2Feed's record for it must have the MUN number they logged in with. The same words whether it's someone else's MCP or nobody's, and 5 wrong tries per 15 minutes per student, like passwords. A right one gives a pass for 2 hours, in an HttpOnly cookie signed with our secret key and good only for that student, and holding a time needs it (428 without). *Built.*
- **L11** The pickup gap (F1) counts their last visit at any food bank, from Link2Feed, as well as our own records: whichever allows the later date. *Built.*
- **L12** At hand-over the student brings their MUN card and MCP card, the volunteer types both, and the MCP's record must have that MUN number. Asked before anything changes, and not counted as wrong tries (the volunteer is logged in and has both cards). *Built.*
- **L13** Our system saves the visit in Link2Feed by itself: at hand-over and for walk-ins, saved there before ours is committed, so a refusal saves nothing on either side, and saving the same visit twice is one visit. *Built.*
- **L14** Fixing "missed" to "picked up" after the day marks the booking's visit "waiting" (bookings.link2feed_visit; no MCP kept). It's saved in Link2Feed, with its real date, the next time the student types a matching MCP: when booking, at a hand-over, or at the walk-in desk (even if they can't be served that day). Changing it back to "missed" only works while it's waiting. A bag handed over with both cards ("saved") can't be fixed back. Bags from before Link2Feed (empty) can, as before (B6). *Built.*
- **L15** Walk-ins show both cards. The Walk-in page checks Link2Feed (the match, and the gap with visits at every food bank) and saves the visit, in the same order as a hand-over (L13). No old-system question and no setup code. The ID number isn't typed twice any more: a typo in either card doesn't match Link2Feed. Someone not in Link2Feed signs up there first (L4). *Built.*
- **L16** The item limit follows the household size in Link2Feed, read at booking. *Waits for the president's rules.*

## Settings (sample values)

| Setting | Sample value |
|---|---|
| Pickup gap | 30 days |
| Pickup days and hours | Monday and Thursday, 3:30–7 pm (the food bank's real hours: 13 November, closing at 7 pm since 19 November) |
| Booking opens | 5 pm, 2 days before the pickup day (Saturday for Monday, Tuesday for Thursday) |
| Booking closes (and cancelling) | 12 pm on the pickup day |
| Slot length | 10 minutes |
| Slot capacity | 1 student |
| Slot hold time | 10 minutes |
| Let go if away (idle release) | 3 minutes (18 November; as long as the hold time turns it off) |
| Item limit | 13 per booking |
| Max of each item | 1 |
| Substitute limit | 5 per booking |
| Extras per student | 1 of each extra item |
| No-show time | 7:30 pm on the pickup day (half an hour after pickup ends) |
| No-shows count toward the pickup gap | No |
| Missed pickups that pause online booking | 3 in 365 days, rolling (18 November; 0 turns it off) |
| Retention period | 90 days |
| Category limits inside the item limit | None |
| Setup code lifetime | 7 days |
| Wrong password tries | 5 per 15 minutes per ID number |

Pickup days are made a week ahead, and each keeps the times it was made with. So a change to the booking times, pickup hours, slot length or no-show time reaches days made after it. Students per slot is the exception: it also changes on days already made, until their booking opens.

## Known issues

Problems we know about and accept for now.

- **The 5 pm rush.** Slots go to whoever is free when booking opens. Most of the university is done by 5 pm. We'll look again if MUN gets involved.
- **Password resets only at the counter.** Fixed with Link2Feed (19 November): a forgotten password comes by email, to the address on their Link2Feed record (L7). A student whose record has no email, or a wrong one, still goes to the counter, where a volunteer fixes it in Link2Feed (L9).
- **Closures can't reach students.** We keep no contact details, so we can't tell students their day was closed. With Link2Feed's emails and an email service, a closure email could be sent without keeping them (the president's "one-click email" ask, not built).
- **A coordinator could use a volunteer's setup code first.** The coordinator sees the code they give. We trust coordinators. Students have no setup codes since 19 November.
- **Internet down at the counter.** Volunteers can't check cards or the pickup gap. No paper plan: Prakash decided it isn't needed (13 November).
- **First visit in person.** A new student can't book online until they've signed up in Link2Feed at the counter (L4). They can take food as a walk-in on that visit.
- **A stranger guessing can delay logging in on a new phone.** If someone keeps guessing a student's password, the student's usual phone still gets in. A phone that has never logged in to the account shares the stranger's wrong-try count, so it may wait up to 15 minutes. A password link by email logs them in straight away, so a reset is never held up (19 November).
- **Food with a number can still be counted twice.** If a volunteer counts it after the no-show time (7:30 pm), before the jobs mark a bag as a no-show, the no-show adds the bag's food back on top of the count. Only food with a number, which is now a few foods at a time, and only in the minutes before the jobs run (they run every 15 minutes). Food with no number can't be counted twice (decided 12 November).
- **Walk-ins don't take counted food off.** Since 19 November a walk-in's food isn't recorded (W1), so food with a number can show more than the shelf has once walk-ins take some. A student could book the last jar that a walk-in already took. The packer taps Out of stock and a substitute goes in, and a recount on the Stock page puts the number right. Only food with a number, which is a few foods at a time. The weekly totals still count each walk-in, but not the food they took.
- **Still logged in on a shared computer.** A student login lasts 30 days. On a shared computer, the next person could see their booking if they don't press Log out. Left as it is: university computers log everyone out at the end of a session anyway (decided 12 November).
- **No "Delete my account" button.** A student account is deleted after a year with no pickup (P13), and not sooner. Left as it is: few students would ask (decided 12 November).
- **A fix to no-show can shorten the year rule.** Fixing a bag to no-show sets the pickup gap from the last pickup still on record. If the only earlier pickup is older than the retention period, its record is gone, and the year rule (P13) counts from when the account was made. Rare: the student would get a new account at the counter.

## Before going live

- Deciding where the system is hosted (where the data actually lives). Privacy rule (decided 12 November): only the coordinator sees sensitive data; volunteers see bag codes and food, never ID numbers (P4). Checked on 12 November: no volunteer page shows an ID number, a name, or a list of students.
- Whoever hosts it runs `python -m app.jobs` every 15 minutes with the server's own scheduler (like cron). It's safe to run twice at once, catches up after a missed run, and ends with error code 1 when a job fails, so their monitoring can alert them. This is the hosting team's job, not the coordinator's (decided 11 November).
- It will run on a cloud. With a cloud database service, its own backups are used. With the database on our own server (the plan in deploy-to-the-cloud.html), a nightly copy is made, encrypted, and every copy is deleted after 30 days, so booking details are gone at most 120 days after the pickup day (15 November). The secret key (`SECRET_KEY`, now in `backend/.env`) isn't in the database, so it goes in the cloud's secrets setting, kept apart from the database and its backups. Losing it means no card matches any account; stealing it with the database means ID numbers can be worked out (decided 11 November).
- **Link2Feed:** the food bank gets an API key and Link2Feed's manual. A real Link2Feed client replaces the pretend one in app/link2feed.py (the same three functions), tried first on Link2Feed's test site with made-up people. The manual answers questions P3 to P5 (other food banks' visits, what a visit needs, how many questions a minute), and the president P1, P2, P6 to P9 (docs/explainers/link2feed-rules.html). The load test is run again with Link2Feed's answers taking their real time.
- **Email:** a real email service replaces the pretend one in app/mail.py, sending from the address the food bank chooses (P9). The Pretend inbox page and its address go. `SITE_URL` is set to the real website's address, so the password links point there. Until it is, the server refuses to send password emails (20 November). `DEV_ACCOUNTS` is never set on the live server.
- **The MCP's length:** 12 digits is assumed (Newfoundland and Labrador's). To confirm with the food bank.
- Accessibility: automatic checks (axe, WCAG 2.1 AA) pass on every page (light colours only since the MUN theme, 12 November), booking works with the keyboard only, and every page fits a 320-pixel screen (10 November). A real screen reader test was dropped (decided 12 November).

## Not in the prototype

- Booking for a student at the counter: a student without a smartphone books on any computer, or comes as a walk-in (decided 12 November)
- A student who lost their MUN card: no card, no food. They get a new card first (decided 12 November)
- Checking MCP cards: the food bank does this its own way, to stop people also using other food banks
- Families: every booking is for one person
- Reminders sent by the system (email, text or calendar). A student can save a calendar file of their own booking, made on their phone (14 November)
- Picking up for someone else
- Students from other colleges
- Other campuses
- Other languages
- AI meal suggestions (to decide later)

## To ask the Campus Food Bank

- How is the 30-day rule checked today?
- We think nobody can pick up for someone else, and only MUN students are served. Is that right?
- When does new stock arrive each week?
- When do volunteers pack on pickup days? We assume 12–3 pm.
- How many students can the counter serve in 10 minutes?
