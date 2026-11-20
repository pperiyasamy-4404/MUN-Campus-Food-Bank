import { useState, type FormEvent } from 'react'
import { send, type CounterPage, type WalkInCheck, type WalkInDone } from '../api.ts'
import { Field, Problem } from '../forms.tsx'
import { useMe } from '../me.ts'
import { showDate } from '../time.ts'
import { useValues } from '../useValues.ts'
import { useCounterPage } from './counterTools.ts'
import { ConfirmDialog } from '../ui/ConfirmDialog.tsx'
import { DeskCard, DeskDone } from '../ui/DeskCard.tsx'
import { nextStep, useTopOnNewStep } from '../ui/hooks.ts'
import { Loading } from '../ui/Loading.tsx'

// A walk-in (W1, W3, W4): a student served without a booking, in their own line.
// 1. Check their cards (L15, 19 Nov): the MUN card and the MCP card. Link2Feed's record
//    for the MCP must have the same MUN number, and their last visit at any food bank
//    counts toward the pickup gap, with no exception. A typo in either number doesn't
//    match, so the number isn't typed twice any more. No old-system question:
//    Link2Feed is the old system. Someone not in Link2Feed signs up there first (L4).
// 2. Record it. The visit is saved in Link2Feed by itself (L13). Their next pickup
//    is 30 days from today, online or in person.
// They choose their food from the shelf in person. The volunteer doesn't list it here
// since 19 Nov (the user's call: searching and ticking every item was slow, busy work
// while the student stood there). The limits are shown as a reminder instead.
// Its own tab since 14 Nov (the user's wish), not a small link under the counter.
// A card in the middle since 15 Nov, like Setup code, with the steps lighting up.

export function WalkIn() {
  const { forget } = useMe()
  const [version, setVersion] = useState(0)
  const load = useCounterPage(version, forget)
  const { values, set, clear } = useValues({ id_number: '', mcp: '' })
  const [checked, setChecked] = useState<WalkInCheck | null>(null)
  const [done, setDone] = useState<WalkInDone | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [sending, setSending] = useState(false)

  async function check(event: FormEvent) {
    event.preventDefault()
    setProblem(null)
    setFields({})
    setSending(true)
    const answer = await send<WalkInCheck>('/api/walk-ins/check', { id_number: values.id_number, mcp: values.mcp })
    setSending(false)
    if (answer.ok) return nextStep(() => setChecked(answer.data))
    if (answer.status === 401) return forget()
    setProblem(answer.message)
    setFields(answer.fields)
  }

  function nextStudent() {
    // The number leaves the screen, and the shelf is asked for again.
    nextStep(() => {
      clear()
      setChecked(null)
      setDone(null)
      setProblem(null)
      setFields({})
      setVersion((old) => old + 1)
    })
  }

  // Which step is lit up: check the card, record it.
  // Done: every step gets its tick, "Record it" too (UX review, 15 Nov).
  const step = done ? 3 : checked?.can_serve ? 2 : 1
  // Each step starts at the top (18 Nov), and so does what's shown inside one:
  // "Can't be served" is its own step here.
  useTopOnNewStep(done ? 'done' : checked === null ? 'check' : checked.can_serve ? 'record' : 'refused')

  if (load.state === 'loading') return <Loading shape="page" />
  if (load.state === 'failed') return <p className="problem">We couldn't load the counter. Please try again in a moment.</p>
  const { page } = load

  return (
    <DeskCard
      icon="person"
      title="Walk-in"
      lead="For a student without a booking. Check their MUN card and MCP card, then record the visit."
      steps={['Check their cards', 'Record it']}
      step={step}
    >
      {!page.walk_ins_open && <p className="notice">{page.walk_ins_why_not}</p>}
      {/* Paused by missed pickups (18 Nov): shown whether or not they can be served today. */}
      {checked?.booking_paused && !done && (
        <BookingPausedBox idNumber={values.id_number} paused={checked.booking_paused} onLoggedOut={forget} />
      )}

      {done ? (
        <DeskDone title="Walk-in recorded">
          {done.cancelled && (
            <p>
              Their booking for {showDate(done.cancelled.pickup_date)} (bag {done.cancelled.code}) was cancelled.
            </p>
          )}
          <p>Walk-in recorded. Their next pickup can be on {showDate(done.next_pickup_on)}.</p>
          <div className="desk-actions">
            <button type="button" onClick={nextStudent}>
              Next student
            </button>
          </div>
        </DeskDone>
      ) : checked === null ? (
        <form onSubmit={check} noValidate autoComplete="off">
          <Problem message={problem} />
          <Field
            label="ID number on their MUN card"
            hint="Enter the number from the card. A MUN card is required."
            inputMode="numeric"
            value={values.id_number}
            onChange={set('id_number')}
            error={fields.id_number}
          />
          <Field
            label="MCP number on their MCP card"
            inputMode="numeric"
            value={values.mcp}
            onChange={set('mcp')}
            error={fields.mcp}
            maxLength={20}
          />
          <button type="submit" className="auth-submit" disabled={sending || !page.walk_ins_open} aria-busy={sending}>
            {sending ? 'Checking...' : 'Check the cards'}
          </button>
        </form>
      ) : !checked.can_serve ? (
        <div className="refused-box" role="alert">
          <h2>Can't be served today</h2>
          <p>{checked.why_not}</p>
          <div className="desk-actions">
            <button type="button" onClick={nextStudent}>
              Next student
            </button>
          </div>
        </div>
      ) : (
        <RecordWalkIn
          idNumber={values.id_number}
          mcp={values.mcp}
          checked={checked}
          limits={page.limits}
          onDone={setDone}
          onStartAgain={nextStudent}
          onLoggedOut={forget}
        />
      )}
    </DeskCard>
  )
}

/**
 * They can be served: they choose from the shelf in person, and one button records
 * the visit (19 Nov). The limits are shown so the volunteer can say them, nothing to tick.
 * Recording asks "Record this walk-in?" first (Prakash, 19 Nov): it starts their pickup
 * gap and can't be undone, so it waits until the student has their food.
 */
function RecordWalkIn({
  idNumber,
  mcp,
  checked,
  limits,
  onDone,
  onStartAgain,
  onLoggedOut,
}: {
  idNumber: string
  mcp: string
  checked: WalkInCheck
  limits: CounterPage['limits']
  onDone: (done: WalkInDone) => void
  onStartAgain: () => void
  onLoggedOut: () => void
}) {
  const [cancelBooking, setCancelBooking] = useState(false)
  const [asking, setAsking] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const [sending, setSending] = useState(false)

  async function record() {
    setProblem(null)
    setSending(true)
    const answer = await send<WalkInDone>('/api/walk-ins', {
      id_number: idNumber,
      mcp,
      cancel_booking: cancelBooking,
    })
    setSending(false)
    if (answer.ok) return nextStep(() => onDone(answer.data))
    setAsking(false)
    if (answer.status === 401) return onLoggedOut()
    setProblem(answer.message)
  }

  return (
    <>
      <div className="done-box" role="status">
        They can be served.
      </div>
      <p>
        They choose from the shelf themselves: up to {limits.item_limit} items, at most {limits.max_per_item} of any one
        food, plus one of each extra.
      </p>
      {checked.cancels && (
        <div className="notice">
          <p>
            They have a booking for {showDate(checked.cancels.pickup_date)} (bag {checked.cancels.code}). Serving them now
            cancels it, and its food and time go back for someone else.
          </p>
          <label className="check">
            <input type="checkbox" checked={cancelBooking} onChange={(event) => setCancelBooking(event.target.checked)} />
            Cancel that booking and serve them now
          </label>
        </div>
      )}

      <Problem message={problem} />
      <div className="desk-actions">
        <button
          type="button"
          onClick={() => setAsking(true)}
          disabled={sending || (checked.cancels !== null && !cancelBooking)}
        >
          Record the walk-in
        </button>
        <button type="button" className="link-button" onClick={onStartAgain}>
          Start again
        </button>
      </div>

      {asking && (
        <ConfirmDialog
          title="Record this walk-in?"
          yes={sending ? 'Recording...' : 'Yes, record it'}
          no="Not yet"
          busy={sending}
          onYes={record}
          onNo={() => setAsking(false)}
        >
          <p>
            Please confirm that the student has collected their food. Once recorded, this can't be undone
            {checked.next_pickup_on ? `, and their next pickup will be on ${showDate(checked.next_pickup_on)}.` : '.'}
          </p>
          {checked.cancels && (
            <p>
              Their booking for {showDate(checked.cancels.pickup_date)} (bag {checked.cancels.code}) will be cancelled.
            </p>
          )}
        </ConfirmDialog>
      )}
    </>
  )
}

/**
 * Online booking paused by missed pickups (the president's ask, 18 Nov). Any volunteer
 * can turn it back on after a quick word: they're the ones who meet the student.
 * Their misses so far stop counting. Logged with the volunteer's name.
 */
function BookingPausedBox({
  idNumber,
  paused,
  onLoggedOut,
}: {
  idNumber: string
  paused: NonNullable<WalkInCheck['booking_paused']>
  onLoggedOut: () => void
}) {
  const [state, setState] = useState<'paused' | 'sending' | 'on'>('paused')
  const [problem, setProblem] = useState<string | null>(null)
  // "Turn online booking back on?" first (19 Nov, Prakash): it can't be taken back.
  const [asking, setAsking] = useState(false)

  async function turnOn() {
    setProblem(null)
    setState('sending')
    const answer = await send('/api/walk-ins/turn-booking-back-on', { id_number: idNumber })
    setAsking(false)
    if (answer.ok) return setState('on')
    setState('paused')
    if (answer.status === 401) return onLoggedOut()
    setProblem(answer.message)
  }

  if (state === 'on') {
    return (
      <p className="done-box" role="status">
        Online booking is back on. Their missed pickups no longer count.
      </p>
    )
  }
  return (
    <div className="notice booking-paused" role="status">
      <p>
        <strong>Their online booking is paused.</strong> They've missed {paused.missed} pickups in the last 12 months.
        It will be available again on {showDate(paused.back_on)}.
      </p>
      <p>Please remind them to cancel before booking closes if they can't make it, then turn online booking back on.</p>
      <Problem message={problem} />
      <button type="button" className="secondary" onClick={() => setAsking(true)} disabled={state === 'sending'}>
        Turn online booking back on
      </button>
      {asking && (
        <ConfirmDialog
          title="Turn online booking back on?"
          yes={state === 'sending' ? 'Turning it on...' : 'Yes, turn it on'}
          no="Not yet"
          busy={state === 'sending'}
          onYes={turnOn}
          onNo={() => setAsking(false)}
        >
          <p>
            They can book online again straight away, and their {paused.missed} missed pickups will no longer count. This
            is logged with your name.
          </p>
        </ConfirmDialog>
      )}
    </div>
  )
}
