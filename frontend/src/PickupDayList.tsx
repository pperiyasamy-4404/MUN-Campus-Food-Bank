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
  booking_over: 'Booking over',
  day_closed: 'Day closed',
}

export function PickupDayList() {
  const days = useServerData<PickupDay[]>('/api/pickup-days')

  return (
    <section>
      <h2>Pickup days</h2>
      {days.state === 'loading' && <Loading shape="days" label="Getting the pickup days" />}
      {days.state === 'failed' && (
        <p className="problem">Could not get the pickup days. Is the server running?</p>
      )}
      {days.state === 'ready' && days.data.length === 0 && (
        <Empty icon="calendar" title="No pickup days coming up">
          New days appear a week ahead. Check back soon.
        </Empty>
      )}
      {days.state === 'ready' &&
        inOrder(days.data).map((day, index) => (
          <PickupDayCard key={day.pickup_date} day={day} folded={index > 0} />
        ))}
    </section>
  )
}

/**
 * One day. Only the first is open on the home page; the others are folded to their
 * date and status, and open with a tap (UX review, 15 Nov: three days of 24 times
 * each made the home page 14,500 pixels long on a phone).
 */
function PickupDayCard({ day, folded }: { day: PickupDay; folded: boolean }) {
  const header = (
    <>
      <h3>{showDate(day.pickup_date)}</h3>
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
        <DayBody day={day} />
      </details>
    )
  }
  return (
    <article className="card">
      <header className="card-header">{header}</header>
      <DayBody day={day} />
    </article>
  )
}

function DayBody({ day }: { day: PickupDay }) {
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
              <SlotChip key={slot.starts_at} day={day} slot={slot} bookable={day.booking_status === 'open'} />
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
      Booking for this day is over. Without a booking, you can come as a walk-in from {showClock(day.pickup_starts_at)}{' '}
      to {showClock(day.pickup_ends_at)}
    </p>
  )
}

// Green "1 place" only while booking is open. Before it opens or after it
// closes, the places show in grey, since nobody can take them right now.
//
// Since 13 Nov night a free time can be tapped here too, even before logging in:
// someone logged out goes to Log in, and then straight on to that time on the
// Book page; a student goes straight there. Staff only look, so theirs stay still.
function SlotChip({ day, slot, bookable }: { day: PickupDay; slot: Slot; bookable: boolean }) {
  const account = useAccount()
  const navigate = useNavigate()
  const full = !slot.free
  // Free is the plain look, so only taken times get a word (UX review, 15 Nov: 24 green
  // "Free" labels). Screen readers still hear "free".
  const places = full ? <span className="slot-places">Full</span> : <span className="visually-hidden">, free</span>
  const tappable = bookable && !full && account?.kind !== 'staff'

  if (tappable) {
    const label = `${showDate(day.pickup_date)} at ${showClock(slot.starts_at)}`
    const choose = () => {
      const state = wantSlot(slot.id, label)
      navigate(account?.kind === 'student' ? '/book' : '/login', { state })
    }
    return (
      <li>
        <button type="button" className="slot-button" onClick={choose}>
          <span className="slot-time">{showClock(slot.starts_at)}</span>
          {places}
          <span className="visually-hidden">. {account === null ? 'Log in to book this time' : 'Book this time'}</span>
        </button>
      </li>
    )
  }

  const className = full ? 'slot slot-full' : bookable ? 'slot' : 'slot slot-not-bookable'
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
  if (left <= 0) return <span className="countdown"> (open now: refresh to book)</span>
  return (
    <>
      {' '}
      (opens <span className="countdown">{untilText(left)}</span>)
    </>
  )
}
