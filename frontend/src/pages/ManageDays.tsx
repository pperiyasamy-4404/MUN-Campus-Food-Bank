import { useState, type FormEvent } from 'react'
import { send, type BookingStatus, type ClosedDay, type CoordinatorDay, type DaysPage } from '../api.ts'
import { Field, Problem } from '../forms.tsx'
import { useMe } from '../me.ts'
import { showClock, showDate, showDayAndClock } from '../time.ts'
import { CoordinatorNav } from './CoordinatorParts.tsx'
import { count, forTimeBox, sayWeekdays, useStaffData } from './coordinatorTools.ts'
import { PageHeading } from '../PageHeading.tsx'
import { ConfirmDialog } from '../ui/ConfirmDialog.tsx'
import { Icon } from '../ui/Icon.tsx'
import { Loading } from '../ui/Loading.tsx'

// The coordinator's pickup days: close a day for a holiday, bad weather or the
// Christmas break (S7), open it again, or move when booking opens and closes
// for one day (S9). Every change is logged with who made it.

const STATUS_TEXT: Record<BookingStatus, string> = {
  not_open_yet: 'Booking not open yet',
  open: 'Booking open',
  booking_over: 'Booking closed',
  day_closed: 'Closed',
}

export function ManageDays() {
  const { forget } = useMe()
  const [version, setVersion] = useState(0)
  const load = useStaffData<DaysPage>('/api/coordinator/days', version, forget)
  // What to tell the coordinator after a change, like "Monday, November 23 is closed. 3 bookings were cancelled."
  const [said, setSaid] = useState<string | null>(null)

  if (load.state === 'loading') return <Loading shape="days" />
  if (load.state === 'failed') return <p className="problem">We couldn't load the pickup days. Please try again in a moment.</p>
  const page = load.data

  function changed(message: string) {
    setSaid(message)
    setVersion((old) => old + 1)
  }

  return (
    <div>
      <CoordinatorNav />
      <PageHeading>Pickup days</PageHeading>
      <p className="lead">
        Close a day for a holiday, bad weather or the Christmas break, or move when booking opens and closes for one
        day. Days are made a week ahead. Every change is logged with your name.
      </p>
      {said && (
        <div className="done-box" role="status">
          {said}
        </div>
      )}
      {page.days.length === 0 && <p className="muted">No pickup days are coming up.</p>}
      {page.days.map((day) => (
        <DayCard key={day.pickup_date} day={day} today={page.today} onChanged={changed} onLoggedOut={forget} />
      ))}
      <CloseLater page={page} onChanged={changed} onLoggedOut={forget} />
    </div>
  )
}

function DayCard({
  day,
  today,
  onChanged,
  onLoggedOut,
}: {
  day: CoordinatorDay
  today: string
  onChanged: (message: string) => void
  onLoggedOut: () => void
}) {
  // Which form is open under the day, if any.
  const [open, setOpen] = useState<'close' | 'move' | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  const closed = day.closed_reason !== null

  // The card stays when the list comes back, so close its form here.
  function done(message: string) {
    setOpen(null)
    onChanged(message)
  }

  async function reopen() {
    setProblem(null)
    setSending(true)
    const answer = await send<CoordinatorDay>(`/api/coordinator/days/${day.pickup_date}/reopen`)
    setSending(false)
    if (answer.ok) return onChanged(`${showDate(day.pickup_date)} is open again.`)
    if (answer.status === 401) return onLoggedOut()
    setProblem(answer.message)
  }

  return (
    <article className="card">
      <header className="card-header">
        <h2 className="in-card">
          {showDate(day.pickup_date)}
          {day.pickup_date === today && <span className="tag today-tag">Today</span>}
        </h2>
        <span className={`status status-${day.booking_status}`}>{STATUS_TEXT[day.booking_status]}</span>
      </header>
      {closed && (
        <p>
          <strong>Closed:</strong> {day.closed_reason}
        </p>
      )}
      <dl className="day-facts">
        <dt>Booking</dt>
        <dd>
          {showDayAndClock(day.booking_opens_at)} until {showDayAndClock(day.booking_closes_at)}
        </dd>
        <dt>Pickup</dt>
        <dd>
          {showClock(day.pickup_starts_at)} to {showClock(day.pickup_ends_at)}, no-shows at {showClock(day.no_show_at)}
        </dd>
        {!closed && (
          <>
            <dt>Booked</dt>
            <dd>
              {count(day.booked, 'booking')}
              {day.packed > 0 && `, ${day.packed} packed`}
            </dd>
          </>
        )}
      </dl>
      <Problem message={problem} />

      {open === 'close' ? (
        <CloseForm day={day} onClosed={done} onCancel={() => setOpen(null)} onLoggedOut={onLoggedOut} />
      ) : open === 'move' ? (
        <MoveForm day={day} onMoved={done} onCancel={() => setOpen(null)} onLoggedOut={onLoggedOut} />
      ) : (
        <p className="actions">
          {!day.why_not_close && (
            <button type="button" className="danger" onClick={() => setOpen('close')}>
              <Icon name="warning" className="button-icon" /> Close this day
            </button>
          )}
          {!day.why_not_move && (
            <button type="button" className="secondary" onClick={() => setOpen('move')}>
              Move booking times
            </button>
          )}
          {closed && !day.why_not_reopen && (
            <button type="button" className="secondary" onClick={reopen} disabled={sending} aria-busy={sending}>
              {sending ? 'Opening...' : 'Open it again'}
            </button>
          )}
          {closed && day.why_not_reopen && <span className="muted">{day.why_not_reopen}</span>}
        </p>
      )}
    </article>
  )
}

/** Close one day, with the reason students will see. Says first what it will cancel. */
function CloseForm({
  day,
  onClosed,
  onCancel,
  onLoggedOut,
}: {
  day: CoordinatorDay
  onClosed: (message: string) => void
  onCancel: () => void
  onLoggedOut: () => void
}) {
  const [reason, setReason] = useState('')
  const [problem, setProblem] = useState<string | null>(null)
  const [reasonError, setReasonError] = useState<string | undefined>(undefined)
  const [sending, setSending] = useState(false)

  async function close(event: FormEvent) {
    event.preventDefault()
    setProblem(null)
    // The app's own red message, not the browser's bubble (UX review B10, 15 Nov).
    if (reason.trim() === '') {
      setReasonError(NEED_A_REASON)
      return setProblem('Please correct the highlighted fields.')
    }
    setReasonError(undefined)
    setSending(true)
    const answer = await send<ClosedDay>(`/api/coordinator/days/${day.pickup_date}/close`, { reason })
    setSending(false)
    if (answer.ok) return onClosed(closedMessage(answer.data))
    if (answer.status === 401) return onLoggedOut()
    setProblem(answer.message)
  }

  return (
    <form className="undo-box card" onSubmit={close} noValidate>
      <Field
        label="Why is it closed?"
        hint="Students see this, like “Snow storm” or “Christmas break”. Don't put anyone's name in it."
        value={reason}
        onChange={setReason}
        maxLength={200}
        error={reasonError}
        required
      />
      {day.booked > 0 ? (
        <p>
          <strong>
            This cancels {count(day.booked, 'booking')}
            {day.packed > 0 && `, ${day.packed} of them packed`}.
          </strong>{' '}
          {day.packed > 0 && 'Please unpack those bags. Their food goes back on the stock count. '}
          Those students can book another day. A day that cancelled bookings can't be opened again.
        </p>
      ) : (
        <p>Nobody has booked it yet, so it can be opened again later if you change your mind.</p>
      )}
      <Problem message={problem} />
      <p className="actions">
        <button type="submit" className="danger" disabled={sending} aria-busy={sending}>
          {sending ? 'Closing...' : `Close ${showDate(day.pickup_date)}`}
        </button>
        <button type="button" className="link-button" onClick={onCancel}>
          Cancel
        </button>
      </p>
    </form>
  )
}

function closedRangeMessage(range: ClosedRange): string {
  const days = range.closed
  const said =
    days.length === 0
      ? 'Nothing was closed.'
      : days.length === 1
        ? `${showDate(days[0])} is closed.`
        : `${days.length} pickup days are closed, ${showDate(days[0])} to ${showDate(days[days.length - 1])}.`
  const cancelled = range.cancelled > 0 ? ` ${count(range.cancelled, 'booking was', 'bookings were')} cancelled.` : ''
  const packed = range.were_packed > 0 ? ` Unpack the ${count(range.were_packed, 'packed bag')}.` : ''
  const skipped = range.skipped.length > 0 ? ` Left as they were: ${range.skipped.join(' ')}` : ''
  return `${said}${cancelled}${packed}${skipped}`
}

function closedMessage(closed: ClosedDay): string {
  const said = `${showDate(closed.day.pickup_date)} is closed.`
  if (closed.cancelled === 0) return said
  const packed = closed.were_packed > 0 ? ` Unpack the ${count(closed.were_packed, 'packed bag')}.` : ''
  return `${said} ${count(closed.cancelled, 'booking was', 'bookings were')} cancelled.${packed}`
}

/** Move when booking opens and closes for this day only (S9). Times are St. John's time. */
function MoveForm({
  day,
  onMoved,
  onCancel,
  onLoggedOut,
}: {
  day: CoordinatorDay
  onMoved: (message: string) => void
  onCancel: () => void
  onLoggedOut: () => void
}) {
  const [opensAt, setOpensAt] = useState(forTimeBox(day.booking_opens_at))
  const [closesAt, setClosesAt] = useState(forTimeBox(day.booking_closes_at))
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [sending, setSending] = useState(false)

  async function move(event: FormEvent) {
    event.preventDefault()
    setProblem(null)
    setSending(true)
    const answer = await send<CoordinatorDay>(
      `/api/coordinator/days/${day.pickup_date}/booking-times`,
      { opens_at: opensAt, closes_at: closesAt },
      'PUT',
    )
    setSending(false)
    if (answer.ok) {
      const moved = answer.data
      return onMoved(
        // No full stop after the time: it ends in "a.m." or "p.m." already (UX review B11, 15 Nov).
        `Booking for ${showDate(day.pickup_date)} now opens ${showDayAndClock(moved.booking_opens_at)} and closes ${showDayAndClock(moved.booking_closes_at)}`,
      )
    }
    if (answer.status === 401) return onLoggedOut()
    setFields(answer.fields)
    setProblem(answer.message)
  }

  return (
    <form className="undo-box card" onSubmit={move} noValidate>
      <p>
        For this day only. The settings, and the other days, stay as they are. Bookings already made stay. Times are St.
        John's time.
      </p>
      <div className="two-fields">
        <Field
          label="Booking opens"
          type="datetime-local"
          value={opensAt}
          onChange={setOpensAt}
          error={fields.opens_at && 'Enter a date and time.'}
          required
        />
        <Field
          label="Booking closes"
          hint={`By ${showClock(day.pickup_starts_at)}, when pickup starts`}
          type="datetime-local"
          value={closesAt}
          onChange={setClosesAt}
          error={fields.closes_at && 'Enter a date and time.'}
          required
        />
      </div>
      <Problem message={problem} />
      <p className="actions">
        <button type="submit" disabled={sending} aria-busy={sending}>
          {sending ? 'Saving...' : 'Save the new times'}
        </button>
        <button type="button" className="link-button" onClick={onCancel}>
          Cancel
        </button>
      </p>
    </form>
  )
}

type ClosedRange = { closed: string[]; cancelled: number; were_packed: number; skipped: string[] }

/**
 * Close one date or several, like a term break: every pickup day from the first
 * date to the last, made or not yet made, with one reason (decided 12 Nov).
 */
function CloseLater({
  page,
  onChanged,
  onLoggedOut,
}: {
  page: DaysPage
  onChanged: (message: string) => void
  onLoggedOut: () => void
}) {
  const [first, setFirst] = useState('')
  const [last, setLast] = useState('')
  const [reason, setReason] = useState('')
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [sending, setSending] = useState(false)
  // "Close 4 pickup days? This cancels 37 bookings": asked before anything is closed (UX review, 15 Nov).
  const [checking, setChecking] = useState(false)
  // Empty last date: just the first one.
  const until = last || first
  // Bookings on days already made in the range: closing cancels them.
  const inRange = page.days.filter(
    (day) => first !== '' && day.pickup_date >= first && day.pickup_date <= until && day.why_not_close === null,
  )
  const booked = inRange.reduce((sum, day) => sum + day.booked, 0)
  const packed = inRange.reduce((sum, day) => sum + day.packed, 0)

  /** The boxes checked here, with the app's own red messages (UX review B10, 15 Nov). */
  function check(event: FormEvent) {
    event.preventDefault()
    const wrong: Record<string, string> = {}
    if (first === '') wrong.first = 'Choose the first date.'
    else if (first < page.today) wrong.first = 'Choose today or a later date.'
    else if (first > page.close_until) wrong.first = `Choose a date up to ${showDate(page.close_until)}.`
    if (last !== '' && first !== '' && last < first) wrong.last = "The last date can't be before the first."
    else if (last > page.close_until) wrong.last = `Choose a date up to ${showDate(page.close_until)}.`
    if (reason.trim() === '') wrong.reason = NEED_A_REASON
    setFields(wrong)
    if (Object.keys(wrong).length > 0) return setProblem('Please correct the highlighted fields.')
    setProblem(null)
    setChecking(true)
  }

  async function close() {
    setProblem(null)
    setSending(true)
    const answer = await send<ClosedRange>('/api/coordinator/days/close-range', { first, last: until, reason })
    setSending(false)
    setChecking(false)
    if (answer.ok) {
      setFirst('')
      setLast('')
      setReason('')
      return onChanged(closedRangeMessage(answer.data))
    }
    if (answer.status === 401) return onLoggedOut()
    setFields(answer.fields)
    setProblem(answer.message)
  }

  const days = pickupDaysBetween(page, first, until)

  return (
    <section className="card">
      <h2 className="in-card">Close dates</h2>
      <p className="muted">
        One date, or a whole break, up to a year ahead. Every pickup day from the first date to the last is closed:
        pickups are on {sayWeekdays(page.pickup_weekdays)}. Dates further ahead are closed now, and stay closed when
        their time comes. Days already closed are left as they are.
      </p>
      <form className="narrow" onSubmit={check} noValidate>
        <Field
          label="First date"
          type="date"
          value={first}
          onChange={setFirst}
          min={page.today}
          max={page.close_until}
          error={fields.first}
          required
        />
        <Field
          label="Last date"
          hint="Leave it empty to close just the first date."
          type="date"
          value={last}
          onChange={setLast}
          min={first || page.today}
          max={page.close_until}
          error={fields.last}
        />
        <Field
          label="Why is it closed?"
          hint="Students see this. Don't put anyone's name in it."
          value={reason}
          onChange={setReason}
          maxLength={200}
          error={fields.reason}
          required
        />
        {booked > 0 && (
          <p>
            <strong>
              This cancels {count(booked, 'booking')}
              {packed > 0 && `, ${packed} of them packed`}.
            </strong>{' '}
            {packed > 0 && 'Please unpack those bags. Their food goes back on the stock count. '}
            Those students can book another day.
          </p>
        )}
        <Problem message={problem} />
        <button type="submit" className="danger" disabled={sending} aria-busy={sending}>
          <Icon name="warning" className="button-icon" /> {last && last !== first ? 'Close those dates' : 'Close that date'}
        </button>
      </form>
      {checking && (
        <ConfirmDialog
          title={days === 1 ? `Close ${showDate(first)}?` : `Close ${days} pickup days?`}
          yes={sending ? 'Closing...' : days === 1 ? 'Close it' : `Close ${days} days`}
          danger
          busy={sending}
          onYes={close}
          onNo={() => setChecking(false)}
        >
          <p>
            {days === 0
              ? `There are no pickup days from ${showDate(first)} to ${showDate(until)}, so nothing will close.`
              : days === 1
                ? `Students will see “${reason.trim()}”.`
                : `Every pickup day from ${showDate(first)} to ${showDate(until)}. Students will see “${reason.trim()}”.`}
          </p>
          {booked > 0 ? (
            <p>
              <strong>
                This cancels {count(booked, 'booking')}
                {packed > 0 && `, ${packed} of them packed`}.
              </strong>{' '}
              A day that cancelled bookings can't be opened again.
            </p>
          ) : (
            days > 0 && <p>Nobody has booked those days yet, so they can be opened again later.</p>
          )}
        </ConfirmDialog>
      )}
    </section>
  )
}

const NEED_A_REASON = 'Enter a reason. Students will see it.'

/**
 * How many pickup days closing first..until would close: days already made that
 * can still be closed, and later dates on a pickup weekday (S7).
 */
function pickupDaysBetween(page: DaysPage, first: string, until: string): number {
  if (first === '' || until < first) return 0
  const made = new Map(page.days.map((day) => [day.pickup_date, day]))
  const lastMade = page.days.length > 0 ? page.days[page.days.length - 1].pickup_date : page.today
  let howMany = 0
  // Noon UTC, so the date never slips.
  for (const on = new Date(`${first}T12:00:00Z`); ; on.setUTCDate(on.getUTCDate() + 1)) {
    const date = on.toISOString().slice(0, 10)
    if (date > until) break
    const day = made.get(date)
    const weekday = on.getUTCDay() || 7 // 1 is Monday, 7 is Sunday
    if (day ? day.why_not_close === null : date > lastMade && page.pickup_weekdays.includes(weekday)) howMany += 1
  }
  return howMany
}
