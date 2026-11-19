import { useCallback, useEffect, useId, useRef, useState, type FormEvent } from 'react'
import { Link, useLocation } from 'react-router'
import {
  send,
  type BookingDetails,
  type BookingStatus,
  type Food,
  type HeldTime,
  type Link2FeedCheck,
  type MissedPickups,
  type MyBooking,
  type PickupDay,
  type Slot,
} from '../api.ts'
import { Field, Problem } from '../forms.tsx'
import { useMe } from '../me.ts'
import { showClock, showDate, showDayAndClock } from '../time.ts'
import { ChooseFood } from './ChooseFood.tsx'
import { FOOD_BANK } from '../foodBankInfo.ts'
import { inOrder } from '../dayOrder.ts'
import { WalkInsOnly } from '../PickupDayList.tsx'
import { PageHeading } from '../PageHeading.tsx'
import { BookingSteps } from '../ui/BookingSteps.tsx'
import { Empty } from '../ui/Empty.tsx'
import { nextStep, prefersLessMotion, useNow, useTopOnNewStep } from '../ui/hooks.ts'
import { Icon } from '../ui/Icon.tsx'
import { Loading } from '../ui/Loading.tsx'
import { untilText } from '../ui/timing.ts'
import { useToast } from '../ui/toast.ts'
import { firstTimeFor, wantedSlot } from '../wantedSlot.ts'
import { forgetDraft, loadDraft } from './bookingDraft.ts'
import { saveCalendarFile } from './calendarFile.ts'

// A student's booking page, in three stages (S8):
//   1. choose a time: it's held for them for 10 minutes. Before that, their MCP,
//      which Link2Feed checks (L10): it lasts 2 hours, so a reload doesn't ask again.
//   2. choose food, with a countdown, and press Book
//   3. their booking: the code to say at the counter, and Cancel
// The server decides which stage they're at, so a reload never loses their place.

type Data =
  | { state: 'loading' }
  | { state: 'failed' }
  | { state: 'ready'; mine: MyBooking; days: PickupDay[]; food: Food }

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(path)
  if (response.status === 401) throw new Error('logged out')
  if (!response.ok) throw new Error(`The server answered ${response.status}`)
  return (await response.json()) as T
}

/** Which stage the page shows: 'check', 'time', 'food' or 'booked', or 'loading' and 'failed'. */
function stageOf(data: Data): string {
  if (data.state !== 'ready') return data.state
  if (data.mine.booking) return 'booked'
  if (data.mine.hold) return 'food'
  return needsLink2FeedCheck(data.mine, data.days) ? 'check' : 'time'
}

/**
 * Link2Feed checks the student's MCP before they choose a time (L10), once there's a
 * day they could book: one open now, or opening later. Not for a student who can only
 * look (booking paused, every day too soon or cancelled): there's nothing to check for.
 */
function needsLink2FeedCheck(mine: MyBooking, days: PickupDay[]): boolean {
  if (mine.link2feed_checked_until !== null || mine.missed_pickups?.paused) return false
  return days.some(
    (day) =>
      (day.booking_status === 'open' || day.booking_status === 'not_open_yet') &&
      !tooSoon(day, mine.next_pickup_allowed_on) &&
      !mine.cancelled_days.some((one) => one.pickup_date === day.pickup_date),
  )
}

export function Book() {
  const { forget } = useMe()

  const [data, setData] = useState<Data>({ state: 'loading' })
  // What to ask the server for again (review H2, 14 Nov). /api/my-booking every time.
  // The food list, the biggest answer, once per visit, and again only when Book said
  // something changed (409). The times only when the student will choose one: not
  // after holding one or booking. At 5 pm that's about a third fewer requests.
  const [wanted, setWanted] = useState({ version: 0, days: true, food: true })
  const lastDays = useRef<PickupDay[] | null>(null)
  const lastFood = useRef<Food | null>(null)
  // Something to tell the student after the page changes stage, like "Your 10 minutes ran out."
  const [notice, setNotice] = useState<string | null>(null)
  // True right after pressing Book: the booking page celebrates once (13 Nov).
  const [justBooked, setJustBooked] = useState(false)
  // The time that just ran out, or couldn't be booked any more, and why (review S-1, S-5b).
  const [ranOut, setRanOut] = useState<{ hold: HeldTime; message: string } | null>(null)
  // The stage on screen: choose a time, choose your food, or booked. A new one slides
  // in like a new page (19 Nov); the same one refreshed (new times every 20 seconds) doesn't move.
  const stage = stageOf(data)
  const stageShown = useRef(stage)
  useEffect(() => {
    stageShown.current = stage
  }, [stage])
  const reload = useCallback(
    (also: { days?: boolean; food?: boolean } = {}) =>
      setWanted((old) => ({ version: old.version + 1, days: also.days ?? true, food: also.food ?? false })),
    [],
  )

  // Only the times, asked again while the student looks at them (review S-2).
  const refreshDays = useCallback(async () => {
    try {
      const days = await getJson<PickupDay[]>('/api/pickup-days')
      lastDays.current = days
      setData((old) => (old.state === 'ready' ? { ...old, days } : old))
    } catch {
      // Offline for a moment, or logged out: the next refresh or tap will say.
    }
  }, [])

  useEffect(() => {
    // An object, so the async load below sees the clean-up's change.
    const request = { stillWanted: true }
    async function load() {
      const [mine, freshDays, freshFood] = await Promise.all([
        getJson<MyBooking>('/api/my-booking'),
        wanted.days || lastDays.current === null ? getJson<PickupDay[]>('/api/pickup-days') : null,
        wanted.food || lastFood.current === null ? getJson<Food>('/api/food') : null,
      ])
      // The times weren't asked for, but there's a time to choose after all (the
      // hold ran out meanwhile): ask now, so the times shown are never old.
      const days =
        freshDays ??
        (mine.hold === null && mine.booking === null ? await getJson<PickupDay[]>('/api/pickup-days') : lastDays.current!)
      const food = freshFood ?? lastFood.current!
      lastDays.current = days
      lastFood.current = food
      if (!request.stillWanted) return
      const ready: Data = { state: 'ready', mine, days, food }
      const shown = stageShown.current
      if (shown !== 'loading' && shown !== stageOf(ready)) nextStep(() => setData(ready))
      else setData(ready)
    }
    load().catch((error: Error) => {
      if (!request.stillWanted) return
      if (error.message === 'logged out') forget()
      else setData({ state: 'failed' })
    })
    return () => {
      request.stillWanted = false
    }
  }, [wanted, forget])

  const timeUp = useCallback(
    (hold: HeldTime, message?: string) => {
      setNotice(null)
      setRanOut({ hold, message: message ?? 'Your time ran out, so it was let go.' })
      reload()
    },
    [reload],
  )

  // Booked (here or on another phone): the kept food list isn't needed any more.
  const booked = data.state === 'ready' && data.mine.booking !== null
  useEffect(() => {
    if (booked) forgetDraft()
  }, [booked])

  // Each stage starts at the top (18 Nov): a time tapped low on the list opens Choose
  // your food at its top, Book at the bottom opens "You're booked!", and a cancel or a
  // time running out opens the times with the message above them.
  useTopOnNewStep(stage)

  if (data.state === 'loading') return <Loading shape="days" label="Getting the pickup days" />
  if (data.state === 'failed') return <p className="problem">Could not get your booking. Is the server running?</p>

  const { mine, days, food } = data
  return (
    <div>
      {notice && <p className="notice">{notice}</p>}
      {mine.closed_day && !mine.booking && (
        <div className="problem" role="status">
          <p>
            <strong>The food bank closed {showDate(mine.closed_day.pickup_date)},</strong> so your booking for that day
            was cancelled. You can book another day.
          </p>
          <p>Why: {mine.closed_day.reason}</p>
        </div>
      )}
      {mine.booking ? (
        <YourBooking
          booking={mine.booking}
          missedPickupsCount={mine.missed_pickups !== null}
          celebrate={justBooked}
          onCancelled={() => {
            setJustBooked(false)
            // At the top, where the times open (UX review B6, 15 Nov; useTopOnNewStep since 18 Nov).
            setNotice('Your booking is cancelled. The food and the time went back for someone else.')
            reload()
          }}
          onLoggedOut={forget}
        />
      ) : mine.hold ? (
        <ChooseFood
          key={mine.hold.slot_id}
          hold={mine.hold}
          limits={mine.limits}
          food={food}
          onBooked={() => {
            setNotice(null)
            setRanOut(null)
            forgetDraft()
            setJustBooked(true)
            reload({ days: false })
          }}
          onTimeUp={timeUp}
          onStartOver={() => {
            setNotice(null)
            setRanOut(null)
            reload()
          }}
          onFoodChanged={() => reload({ days: false, food: true })}
          onLoggedOut={forget}
        />
      ) : mine.missed_pickups?.paused ? (
        // 3 missed pickups in a year (18 Nov): no times to choose, and why.
        <BookingPaused saying={mine.missed_pickups.saying ?? ''} />
      ) : stage === 'check' ? (
        <CheckMcp
          onChecked={() => {
            setNotice(null)
            reload({ days: false })
          }}
          onLoggedOut={forget}
        />
      ) : (
        <ChooseTime
          days={days}
          missed={mine.missed_pickups}
          allowedOn={mine.next_pickup_allowed_on}
          cancelledDays={mine.cancelled_days}
          holdMinutes={mine.limits.hold_minutes}
          idleMinutes={mine.limits.idle_minutes}
          ranOut={ranOut}
          onHeld={() => {
            setNotice(null)
            setRanOut(null)
            reload({ days: false })
          }}
          onTaken={() => reload()}
          onOpened={() => reload()}
          onRefresh={refreshDays}
          onCheckAgain={(message) => {
            // The 2 hours ran out, or they logged in as someone else: the MCP again.
            setRanOut(null)
            setNotice(message)
            reload({ days: false })
          }}
          onLoggedOut={forget}
        />
      )}
    </div>
  )
}

/**
 * The MCP, before the times (L10). Link2Feed says whether it's theirs (the MUN number
 * on that record must be the one they logged in with) and when they last had food at
 * any food bank (L11). The MCP is only in this box: it's cleared once checked, and the
 * server never keeps it (L2).
 */
function CheckMcp({ onChecked, onLoggedOut }: { onChecked: () => void; onLoggedOut: () => void }) {
  const [mcp, setMcp] = useState('')
  const [problem, setProblem] = useState<string | null>(null)
  const [wrong, setWrong] = useState<string | undefined>(undefined)
  const [checking, setChecking] = useState(false)

  async function check(event: FormEvent) {
    event.preventDefault()
    setProblem(null)
    setWrong(undefined)
    setChecking(true)
    const answer = await send<Link2FeedCheck>('/api/link2feed-check', { mcp })
    setChecking(false)
    if (answer.ok) {
      setMcp('')
      return onChecked()
    }
    if (answer.status === 401) return onLoggedOut()
    // "Enter the 12 digits" belongs under the box. "Doesn't match" and "Too many tries" above the form.
    if (answer.fields.mcp) setWrong(answer.fields.mcp)
    else setProblem(answer.message)
  }

  return (
    <div className="narrow-wide">
      <BookingSteps current={1} />
      <PageHeading>Book a pickup</PageHeading>
      <p className="lead">
        First, your MCP number. We check it with Link2Feed, the records the food banks in St. John's share, to see when
        you can book. It isn't saved.
      </p>
      <form onSubmit={check} noValidate>
        <Problem message={problem} />
        <Field
          label="MCP number"
          hint="The 12 digits on your MCP card (your health card)."
          inputMode="numeric"
          autoComplete="off"
          maxLength={20}
          value={mcp}
          onChange={setMcp}
          error={wrong}
          required
        />
        <button type="submit" disabled={checking} aria-busy={checking}>
          {checking ? 'Checking...' : 'Check and choose a time'}
        </button>
      </form>
      <p className="muted">The check lasts 2 hours on this phone, so you won't need to type it again before booking.</p>
    </div>
  )
}

/**
 * Online booking paused by missed pickups (the president's ask, 18 Nov). The server
 * says why, and when it comes back by itself. Walk-ins still work.
 */
function BookingPaused({ saying }: { saying: string }) {
  return (
    <>
      <PageHeading>Book a pickup</PageHeading>
      <div className="notice ran-out" role="status">
        <p>{saying}</p>
        <p className="actions">
          <Link className="button secondary" to="/">
            See the pickup days
          </Link>
        </p>
      </div>
    </>
  )
}

/**
 * A day this student can't book because of the pickup gap (F1). Only days that could
 * otherwise be booked: a closed or finished day says that instead.
 * Dates like "2026-11-09" compare correctly as text.
 */
function tooSoon(day: PickupDay, allowedOn: string | null): boolean {
  return (
    allowedOn !== null &&
    day.pickup_date < allowedOn &&
    (day.booking_status === 'open' || day.booking_status === 'not_open_yet')
  )
}

/** How often the times are asked for again while a day is open (review S-2). */
const REFRESH_EVERY_MS = 20_000
/** How long a time someone else just took says "Just taken". */
const JUST_TAKEN_MS = 4_000

// ---------- 1. choose a time ----------

const STATUS_TEXT: Record<BookingStatus, string> = {
  not_open_yet: 'Booking not open yet',
  open: 'Booking open',
  booking_over: 'Booking over',
  day_closed: 'Day closed',
}

function ChooseTime({
  days,
  missed,
  allowedOn,
  cancelledDays,
  holdMinutes,
  idleMinutes,
  ranOut,
  onHeld,
  onTaken,
  onOpened,
  onRefresh,
  onCheckAgain,
  onLoggedOut,
}: {
  days: PickupDay[]
  missed: MissedPickups | null
  allowedOn: string | null
  cancelledDays: MyBooking['cancelled_days']
  holdMinutes: number
  idleMinutes: number
  ranOut: { hold: HeldTime; message: string } | null
  onHeld: () => void
  onTaken: () => void
  onOpened: () => void
  onRefresh: () => void
  onCheckAgain: (message: string) => void
  onLoggedOut: () => void
}) {
  // The times change as others book. Before, they were asked for once, so at 5:02 a
  // student saw "Free" on times taken a minute ago, and each tap was refused (review S-2).
  // Now: every 20 seconds while a day is open and the page is in view, and again
  // when the student comes back to the tab.
  const someDayOpen = days.some((day) => day.booking_status === 'open')
  useEffect(() => {
    if (!someDayOpen) return
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') onRefresh()
    }, REFRESH_EVERY_MS)
    const backAgain = () => {
      if (document.visibilityState === 'visible') onRefresh()
    }
    document.addEventListener('visibilitychange', backAgain)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', backAgain)
    }
  }, [someDayOpen, onRefresh])

  // A time that was free and isn't now says "Just taken" for a moment, so it
  // doesn't change under the student's finger without a word.
  const [justTaken, setJustTaken] = useState<number[]>([])
  const wasFree = useRef<Set<number> | null>(null)
  useEffect(() => {
    const free = new Set(days.flatMap((day) => day.slots.filter((slot) => slot.free).map((slot) => slot.id)))
    const before = wasFree.current
    wasFree.current = free
    if (before === null) return
    const taken = [...before].filter((id) => !free.has(id))
    if (taken.length === 0) return
    setJustTaken((old) => [...old, ...taken])
    // No clean-up: a refresh within the 4 seconds mustn't leave them saying it for ever.
    setTimeout(() => setJustTaken((old) => old.filter((id) => !taken.includes(id))), JUST_TAKEN_MS)
  }, [days])

  // A refusal, shown in the card of the day that was tapped, where the student is looking (13 Nov).
  const [problem, setProblem] = useState<{ date: string; message: string } | null>(null)
  // The slot being held right now: it shows a spinner, and the others wait.
  const [holding, setHolding] = useState<number | null>(null)

  async function hold(day: PickupDay, slot: Slot) {
    setProblem(null)
    setHolding(slot.id)
    const answer = await send<HeldTime>('/api/holds', { slot_id: slot.id })
    setHolding(null)
    if (answer.ok) return onHeld()
    if (answer.status === 401) return onLoggedOut()
    if (answer.status === 428) return onCheckAgain(answer.message) // no MCP check with Link2Feed, or it ran out (L10)
    setProblem({ date: day.pickup_date, message: answer.message })
    if (answer.status === 409) onTaken() // someone else took it: show the times as they are now
  }

  // The time tapped on the home page: hold it now, just like a tap here. If it's gone,
  // or the student can't have it, the server says why in that day's card.
  // Used once per visit: "Choose a different time" later must not hold it again.
  const location = useLocation()
  const holdWanted = useRef(wantedSlot(location.state))
  useEffect(() => {
    const slotId = holdWanted.current?.slotId
    holdWanted.current = null
    if (slotId === undefined || !firstTimeFor(location.key)) return
    const day = days.find((one) => one.slots.some((slot) => slot.id === slotId))
    const slot = day?.slots.find((one) => one.id === slotId)
    if (day && slot) void hold(day, slot)
    // Only once, when the page first shows the times. Not again when new times
    // arrive every 20 seconds (review S-2): that would hold it a second time.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <>
      <BookingSteps current={1} />
      <PageHeading>Book a pickup</PageHeading>
      <p className="lead">
        Choose a time first. It's kept for you for {holdMinutes} minutes while you choose your food
        {/* Said before, not only in the warning (idle release, 18 Nov). Off when as long as the hold. */}
        {idleMinutes < holdMinutes && `, but let go if you do nothing for ${idleMinutes} minutes`}. All times are
        Newfoundland time.
      </p>
      {/* Missed pickups (18 Nov): said before it happens, so it's fair. A note after one,
          a warning when one more would pause online booking, or the rule itself. */}
      {missed?.saying ? (
        <p className="notice" role="status">
          {missed.level === 'warning' ? <strong>{missed.saying}</strong> : missed.saying}
        </p>
      ) : (
        missed && (
          <p className="muted">
            If you can't come, cancel before booking closes:{' '}
            {missed.limit === 1 ? 'a missed pickup pauses' : `${missed.limit} missed pickups in a year pause`} online
            booking.
          </p>
        )
      )}
      {ranOut && (
        <RanOut
          ranOut={ranOut}
          day={days.find((day) => day.slots.some((slot) => slot.id === ranOut.hold.slot_id)) ?? null}
          bookable={(day) =>
            day.booking_status === 'open' &&
            !cancelledDays.some((one) => one.pickup_date === day.pickup_date) &&
            (allowedOn === null || day.pickup_date >= allowedOn)
          }
          holding={holding}
          onKeep={hold}
        />
      )}
      {days.length === 0 && (
        <Empty icon="calendar" title="No pickup days coming up">
          New days appear a week ahead. Check back soon.
        </Empty>
      )}
      {/* Once, at the top, for a student inside the pickup gap (UX review B2, 15 Nov). */}
      {allowedOn !== null && days.some((day) => tooSoon(day, allowedOn)) && (
        <p className="notice" role="status">
          <strong>You can book again from {showDate(allowedOn)}.</strong> The days before that are too soon after your
          last pickup.
        </p>
      )}
      {inOrder(days).map((day) => (
        <article className="card" key={day.pickup_date}>
          <header className="card-header">
            <h2 className="in-card">{showDate(day.pickup_date)}</h2>
            {/* Not a green "Booking open" on a day this student can't book (UX review B2). */}
            {tooSoon(day, allowedOn) ? (
              <span className="status status-booking_over">Too soon for you</span>
            ) : (
              <span className={`status status-${day.booking_status}`}>{STATUS_TEXT[day.booking_status]}</span>
            )}
          </header>
          <DayChoices
            day={day}
            allowedOn={allowedOn}
            cancelled={cancelledDays.find((one) => one.pickup_date === day.pickup_date) ?? null}
            problem={problem?.date === day.pickup_date ? problem.message : null}
            holding={holding}
            justTaken={justTaken}
            onChoose={(slot) => hold(day, slot)}
            onOpened={onOpened}
          />
        </article>
      ))}
    </>
  )
}

function DayChoices({
  day,
  allowedOn,
  cancelled,
  problem,
  holding,
  justTaken,
  onChoose,
  onOpened,
}: {
  day: PickupDay
  allowedOn: string | null
  cancelled: MyBooking['cancelled_days'][number] | null
  problem: string | null
  holding: number | null
  justTaken: number[]
  onChoose: (slot: Slot) => void
  onOpened: () => void
}) {
  if (day.booking_status === 'day_closed') return <p>This day is closed: {day.closed_reason}</p>
  if (tooSoon(day, allowedOn)) {
    return <p className="muted">Too soon after your last pickup. You can book again from {showDate(allowedOn!)}.</p>
  }
  // No full stop after a time: it ends in "p.m." already.
  if (day.booking_status === 'not_open_yet') {
    return (
      <OpensIn
        key={day.seconds_until_booking_opens}
        opensAt={day.booking_opens_at}
        seconds={day.seconds_until_booking_opens}
        onOpened={onOpened}
      />
    )
  }
  if (day.booking_status === 'booking_over') return <WalkInsOnly day={day} />
  // Said before any tap, instead of times that would only be refused (S6, 13 Nov).
  if (cancelled !== null) {
    return (
      <p className="muted">
        {cancelled.you_cancelled ? 'You cancelled your booking for this day' : 'Your booking for this day was cancelled'}, so
        it can't be booked again. You can book a later day.
      </p>
    )
  }
  return (
    <>
      <p className="muted">Booking closes {showDayAndClock(day.booking_closes_at)}</p>
      {problem !== null && <DayProblem message={problem} />}
      <ul className="slots">
        {day.slots.map((slot) => (
          <li key={slot.id}>
            <button
              type="button"
              className={justTaken.includes(slot.id) ? 'slot-button slot-just-taken' : 'slot-button'}
              disabled={!slot.free || holding !== null}
              aria-busy={holding === slot.id}
              onClick={() => onChoose(slot)}
            >
              <span className="slot-time">{showClock(slot.starts_at)}</span>
              {/* Only taken times get a word: free is the plain look (UX review, 15 Nov). */}
              {slot.free ? (
                <span className="visually-hidden">, free</span>
              ) : (
                <span className="slot-places">{justTaken.includes(slot.id) ? 'Just taken' : 'Taken'}</span>
              )}
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}

/**
 * "Your time ran out" (review S-1, 14 Nov), at the top of the times, with what's kept:
 * the food list, and if the day can still be booked, a button to hold the same time
 * again. One more hold, like tapping it below (C6: a fresh 10 minutes, still one time).
 * Not offered when booking closed early: the reason says so instead (review S-5b).
 * Whether someone else took it in the meantime, the server says when it's tapped.
 */
function RanOut({
  ranOut,
  day,
  bookable,
  holding,
  onKeep,
}: {
  ranOut: { hold: HeldTime; message: string }
  day: PickupDay | null
  bookable: (day: PickupDay) => boolean
  holding: number | null
  onKeep: (day: PickupDay, slot: Slot) => void
}) {
  const slot = day?.slots.find((one) => one.id === ranOut.hold.slot_id)
  const draft = loadDraft()
  const listKept = Object.keys(draft.chosen).length + draft.substitutes.length > 0
  return (
    <div className="notice ran-out" role="status">
      <p>
        <strong>{ranOut.message}</strong>
        {listKept && ' Your food list is kept, so you won\'t need to choose it again.'}
      </p>
      {day && slot && bookable(day) && (
        <p className="actions">
          <button type="button" disabled={holding !== null} aria-busy={holding === slot.id} onClick={() => onKeep(day, slot)}>
            Keep {showClock(slot.starts_at)}
          </button>
          <span className="muted">or choose another time below.</span>
        </p>
      )}
    </div>
  )
}

/** A refusal, right above the times that were tapped, and scrolled into view so it's seen. */
function DayProblem({ message }: { message: string }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    box.current?.scrollIntoView({ behavior: prefersLessMotion() ? 'auto' : 'smooth', block: 'center' })
  }, [message])
  return (
    <div ref={box}>
      <Problem message={message} />
    </div>
  )
}

/**
 * "Booking opens Sunday, November 15 at 5:00 p.m. (in 2 h 14 min)", counting down.
 * When the moment comes, the page asks the server again, so the times appear by themselves.
 */
function OpensIn({ opensAt, seconds, onOpened }: { opensAt: string; seconds: number; onOpened: () => void }) {
  // From the server's count, not the phone's clock, which may be wrong.
  const [loadedAt] = useState(() => Date.now())
  const now = useNow(1000)
  const left = seconds * 1000 - (now - loadedAt)
  const opened = left <= 0
  useEffect(() => {
    if (opened) onOpened()
  }, [opened, onOpened])
  return (
    <p className="muted">
      Booking opens {showDayAndClock(opensAt)} (<span className="countdown">{untilText(left)}</span>)
    </p>
  )
}

// ---------- 3. your booking ----------

function YourBooking({
  booking,
  missedPickupsCount,
  celebrate,
  onCancelled,
  onLoggedOut,
}: {
  booking: BookingDetails
  // Missed pickups pause online booking (18 Nov): say that cancelling isn't one.
  missedPickupsCount: boolean
  celebrate: boolean
  onCancelled: () => void
  onLoggedOut: () => void
}) {
  const [problem, setProblem] = useState<string | null>(null)
  // "Cancel your booking?" (review S-5a): a box like "Ready to book?", not the browser's own.
  const [askingToCancel, setAskingToCancel] = useState(false)
  const [cancelling, setCancelling] = useState(false)
  const toast = useToast()
  // Just booked, it starts at the top with the code in view (15 Nov, Prakash): Book's
  // useTopOnNewStep does it, as for every stage.

  async function copyCode() {
    try {
      await navigator.clipboard.writeText(booking.code)
      toast(`Code ${booking.code} copied`)
    } catch {
      toast(`Couldn't copy it. Your code is ${booking.code}`, 'info')
    }
  }

  async function cancel() {
    setCancelling(true)
    const answer = await send('/api/my-booking/cancel')
    setCancelling(false)
    setAskingToCancel(false)
    if (answer.ok) return onCancelled()
    if (answer.status === 401) return onLoggedOut()
    setProblem(answer.message)
  }

  function addToCalendar() {
    saveCalendarFile(booking, showDayAndClock(booking.cancel_until))
    toast('Calendar file made. Open it to add the pickup to your calendar.', 'info')
  }

  return (
    <div className="narrow-wide">
      <BookingSteps current={3} />
      {celebrate ? (
        <div className="booked-hero">
          <svg className="booked-tick" viewBox="0 0 56 56" aria-hidden="true">
            <circle cx="28" cy="28" r="25" />
            <path d="M17 29l7 7 15-16" />
          </svg>
          <PageHeading>You're booked!</PageHeading>
        </div>
      ) : (
        <PageHeading>Your booking</PageHeading>
      )}
      {/* Where the bag is now, by the server's clock (UX review, 15 Nov). */}
      {booking.news && (
        <p className="notice booking-news" role="status">
          {booking.news}
        </p>
      )}
      <section className="code-box">
        <h2>Your code</h2>
        <div className="code-copy">
          <p className="code">{booking.code}</p>
          <button type="button" className="secondary" onClick={copyCode}>
            <Icon name="copy" className="button-icon" /> Copy code
          </button>
        </div>
        <p>
          <strong>{showDayAndClock(booking.starts_at)}</strong>
        </p>
        <p>Say this code at the counter, and bring your MUN card: the volunteer checks it before handing over your bag.</p>
        {/* Where to go (UX review, 15 Nov: a first-time booker had to guess). */}
        <p className="where-to-go">
          <strong>Where:</strong> {FOOD_BANK.room} ({FOOD_BANK.detail.toLowerCase()})
        </p>
        {/* A file for the student's own calendar, made on the phone (review S-5c, 14 Nov). */}
        <button type="button" className="secondary" onClick={addToCalendar}>
          <Icon name="calendar" className="button-icon" /> Add to calendar
        </button>
      </section>

      {booking.items.some((line) => !line.is_extra) && (
        <>
          <h2>Your food</h2>
          <ul className="booked-list">
            {booking.items
              .filter((line) => !line.is_extra)
              .map((line) => (
                <li key={line.variety}>
                  {line.variety}
                  {line.quantity > 1 && ` × ${line.quantity}`} <span className="muted">({line.item})</span>
                </li>
              ))}
          </ul>
        </>
      )}
      {booking.substitutes.length > 0 && (
        <>
          <h3>If something is gone, use these, in this order</h3>
          <ol className="booked-list">
            {booking.substitutes.map((line) => (
              <li key={line.rank}>
                {line.variety} <span className="muted">({line.item})</span>
              </li>
            ))}
          </ol>
        </>
      )}

      {/* Booked extras (since 15 Nov): on top of the food, with no backups. Last, after the backups. */}
      {booking.items.some((line) => line.is_extra) && (
        <>
          <h3>Extras</h3>
          <ul className="booked-list">
            {booking.items
              .filter((line) => line.is_extra)
              .map((line) => (
                <li key={line.variety}>
                  {line.variety} <span className="muted">({line.item})</span>
                </li>
              ))}
          </ul>
        </>
      )}
      <h2>Can't come?</h2>
      <Problem message={problem} />
      {booking.can_cancel ? (
        <>
          <p>
            You can cancel until {showDayAndClock(booking.cancel_until)}
            {missedPickupsCount && " Cancelling doesn't count as a missed pickup."}
          </p>
          <button type="button" className="danger" onClick={() => setAskingToCancel(true)}>
            <Icon name="warning" className="button-icon" /> Cancel this booking
          </button>
        </>
      ) : (
        // Before 15 Nov: "please tell the food bank", with no way to (UX review).
        <p>
          Cancelling has closed, because the bags are being packed.{' '}
          {booking.if_you_cant_come ?? "If you can't come, your food goes back on the shelf for others."}
        </p>
      )}
      <p className="muted">
        Questions? Email <a href={`mailto:${FOOD_BANK.email}`}>{FOOD_BANK.email}</a>
      </p>
      {askingToCancel && (
        <CancelBooking
          day={showDate(booking.pickup_date)}
          cancelling={cancelling}
          onConfirm={cancel}
          onBack={() => setAskingToCancel(false)}
        />
      )}
    </div>
  )
}

/**
 * "Cancel your booking?" (review S-5a, 14 Nov). Before, the browser's own confirm box,
 * which looks like a warning and on some phones shows the site's address as its title.
 * The same kind of box as "Ready to book?": Escape or a tap outside means Keep it.
 */
function CancelBooking({
  day,
  cancelling,
  onConfirm,
  onBack,
}: {
  day: string
  cancelling: boolean
  onConfirm: () => void
  onBack: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useId()

  useEffect(() => {
    const box = dialog.current
    if (box && !box.open) box.showModal()
  }, [])

  return (
    <dialog
      ref={dialog}
      className="confirm-dialog"
      aria-labelledby={title}
      onCancel={(event) => {
        if (cancelling) event.preventDefault()
      }}
      onClose={onBack}
      onClick={(event) => {
        if (event.target === dialog.current && !cancelling) dialog.current?.close()
      }}
    >
      <div className="confirm-body">
        <h2 id={title}>Cancel your booking?</h2>
        <p>
          Your food and your time for <strong>{day}</strong> go back for someone else.
        </p>
        <p>You won't be able to book that day again, but you can book a later day.</p>
        <div className="confirm-actions">
          <button type="button" className="secondary" disabled={cancelling} onClick={() => dialog.current?.close()}>
            Keep my booking
          </button>
          <button type="button" className="danger" disabled={cancelling} aria-busy={cancelling} onClick={onConfirm}>
            {cancelling ? 'Cancelling...' : 'Cancel booking'}
          </button>
        </div>
      </div>
    </dialog>
  )
}
