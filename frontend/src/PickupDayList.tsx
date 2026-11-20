import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useServerData, type BookingStatus, type PickupDay, type Slot } from './api.ts'
import { inOrder } from './dayOrder.ts'
import { useAccount } from './me.ts'
import { showClock, showDate, showDayAndClock } from './time.ts'
import { wantSlot } from './wantedSlot.ts'
import { Empty } from './ui/Empty.tsx'
import { useNow } from './ui/hooks.ts'
import { Loading } from './ui/Loading.tsx'
import { untilText } from './ui/timing.ts'

const STATUS_TEXT: Record<BookingStatus, string> = {
  not_open_yet: 'Booking not open yet',
  open: 'Booking open',
  booking_over: 'Booking closed',
  day_closed: 'Day closed',
}

/**
 * The pickup days and their times, to look at. On the home page for visitors (a free
 * time can be tapped, to log in and book it) and staff. A logged-in student sees it
 * only when they can't choose a time: booked (their time says "Your time") or paused.
 * heading: false when the page has its own "Pickup days" heading already.
 * lookOnly: a student who can't book now: free times are grey, like times not open yet.
 */
export function PickupDayList({
  heading = true,
  lookOnly = false,
  yourSlotStartsAt = null,
}: { heading?: boolean; lookOnly?: boolean; yourSlotStartsAt?: string | null } = {}) {
  const days = useServerData<PickupDay[]>('/api/pickup-days')

  return (
    <section>
      {heading && <h2>Pickup days</h2>}
      {days.state === 'loading' && <Loading shape="days" label="Loading pickup days" />}
      {days.state === 'failed' && (
        <p className="problem">We couldn't load the pickup days. Please try again in a moment.</p>
      )}
      {days.state === 'ready' && days.data.length === 0 && (
        <Empty icon="calendar" title="No pickup days coming up">
          New pickup days are added a week ahead. Please check back soon.
        </Empty>
      )}
      {days.state === 'ready' &&
        inOrder(days.data).map((day, index) => (
          <PickupDayCard
            key={day.pickup_date}
            day={day}
            // Under our own "Pickup days" (h2), the days are h3. Without it they come
            // straight under the page's h1, so they're h2 (accessibility check, 20 Nov).
            titleLevel={heading ? 3 : 2}
            folded={index > 0}
            lookOnly={lookOnly}
            yourSlotStartsAt={yourSlotStartsAt}
          />
        ))}
    </section>
  )
}

/**
 * One day. Only the first is open on the home page; the others are folded to their
 * date and status, and open with a tap (UX review, 15 Nov: three days of 24 times
 * each made the home page 14,500 pixels long on a phone).
 */
function PickupDayCard({
  day,
  titleLevel,
  folded,
  lookOnly,
  yourSlotStartsAt,
}: {
  day: PickupDay
  titleLevel: 2 | 3
  folded: boolean
  lookOnly: boolean
  yourSlotStartsAt: string | null
}) {
  const Title = titleLevel === 2 ? 'h2' : 'h3'
  const header = (
    <>
      {/* .day-title: looks the same at either level. */}
      <Title className="day-title">{showDate(day.pickup_date)}</Title>
      <span className={`status status-${day.booking_status}`}>{STATUS_TEXT[day.booking_status]}</span>
    </>
  )
  if (folded) {
    return (
      <details className="card day-fold">
        <summary className="card-header">
          {header}
          <span className="fold-hint" aria-hidden="true" />
        </summary>
        <DayBody day={day} lookOnly={lookOnly} yourSlotStartsAt={yourSlotStartsAt} />
      </details>
    )
  }
  return (
    <article className="card">
      <header className="card-header">{header}</header>
      <DayBody day={day} lookOnly={lookOnly} yourSlotStartsAt={yourSlotStartsAt} />
    </article>
  )
}

function DayBody({ day, lookOnly, yourSlotStartsAt }: { day: PickupDay; lookOnly: boolean; yourSlotStartsAt: string | null }) {
  return (
    <>
      {day.closed_reason !== null ? (
        <p>This day is closed: {day.closed_reason}</p>
      ) : day.booking_status === 'booking_over' ? (
        // No "Free" times on a day nobody can book any more (UX review B9, 15 Nov).
        <WalkInsOnly day={day} />
      ) : (
        <>
          {/* No full stop at the end: the time already ends in one ("12:00 p.m."). */}
          <p className="muted">
            Booking opens {showDayAndClock(day.booking_opens_at)} and closes{' '}
            {showDayAndClock(day.booking_closes_at)}
            {day.booking_status === 'not_open_yet' && (
              <OpensIn key={day.seconds_until_booking_opens} seconds={day.seconds_until_booking_opens} />
            )}
          </p>
          <ul className="slots">
            {day.slots.map((slot) => (
              <SlotChip
                key={slot.starts_at}
                day={day}
                slot={slot}
                bookable={day.booking_status === 'open' && !lookOnly}
                yours={yourSlotStartsAt !== null && sameMoment(slot.starts_at, yourSlotStartsAt)}
              />
            ))}
          </ul>
        </>
      )}
    </>
  )
}

/** A day whose booking is over: no times, only when walk-ins are served. */
export function WalkInsOnly({ day }: { day: PickupDay }) {
  return (
    <p className="muted">
      Online booking for this day has closed. You can still come as a walk-in from {showClock(day.pickup_starts_at)}{' '}
      to {showClock(day.pickup_ends_at)}
    </p>
  )
}

// Green "1 place" only while booking is open. Before it opens or after it
// closes, the places show in grey, since nobody can take them right now.
//
// Since 13 Nov night a free time can be tapped here before logging in: Log in, and
// then straight on to that time. Since 19 Nov a logged-in student chooses times on
// their own Pickup days page (Book.tsx), so here only visitors can tap. Staff only look.
function SlotChip({ day, slot, bookable, yours }: { day: PickupDay; slot: Slot; bookable: boolean; yours: boolean }) {
  const account = useAccount()
  const navigate = useNavigate()
  const full = !slot.free
  // Free is the plain look, so only taken times get a word (UX review, 15 Nov: 24 green
  // "Free" labels). Screen readers still hear "free".
  const places = yours ? (
    <span className="slot-places">Your time</span>
  ) : full ? (
    <span className="slot-places">Full</span>
  ) : (
    <span className="visually-hidden">, available</span>
  )
  const tappable = bookable && !full && account === null

  if (tappable) {
    const label = `${showDate(day.pickup_date)} at ${showClock(slot.starts_at)}`
    const choose = () => {
      const state = wantSlot(slot.id, label)
      navigate('/login', { state })
    }
    return (
      <li>
        <button type="button" className="slot-button" onClick={choose}>
          <span className="slot-time">{showClock(slot.starts_at)}</span>
          {places}
          <span className="visually-hidden">. Log in to book this time</span>
        </button>
      </li>
    )
  }

  const className = yours ? 'slot slot-yours' : full ? 'slot slot-full' : bookable ? 'slot' : 'slot slot-not-bookable'
  return (
    <li className={className}>
      <span className="slot-time">{showClock(slot.starts_at)}</span>
      {places}
    </li>
  )
}

/**
 * " (opens in 2 h 14 min)", counting down while the page is open (13 Nov). It
 * starts from the server's count, not the phone's clock, which may be wrong.
 */
function OpensIn({ seconds }: { seconds: number }) {
  const [loadedAt] = useState(() => Date.now())
  const now = useNow(1000)
  const left = seconds * 1000 - (now - loadedAt)
  if (left <= 0) return <span className="countdown"> (open now. Refresh the page to book)</span>
  return (
    <>
      {' '}
      (opens <span className="countdown">{untilText(left)}</span>)
    </>
  )
}

/** The same moment, whatever offset each was written with. */
function sameMoment(one: string, other: string): boolean {
  return new Date(one).getTime() === new Date(other).getTime()
}
