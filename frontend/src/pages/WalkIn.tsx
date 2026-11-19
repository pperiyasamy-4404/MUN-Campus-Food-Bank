import { useState, type FormEvent } from 'react'
import { send, type CounterPage, type IssuedCode, type WalkInCheck, type WalkInDone } from '../api.ts'
import {
  Field,
  OldSystemPickup,
  Problem,
} from '../forms.tsx'
import { NO_OLD_SYSTEM_ANSWER, oldSystemAnswer, oldSystemProblem, type OldSystem } from '../oldSystem.ts'
import { useMe } from '../me.ts'
import { showDate, todayInNewfoundland } from '../time.ts'
import { useValues } from '../useValues.ts'
import { useCounterPage } from './counterTools.ts'
import { ConfirmDialog } from '../ui/ConfirmDialog.tsx'
import { DeskCard, DeskDone } from '../ui/DeskCard.tsx'
import { nextStep, useTopOnNewStep } from '../ui/hooks.ts'
import { Loading } from '../ui/Loading.tsx'
import { Reveal } from '../ui/Reveal.tsx'
import { StudentCodeBox } from './SetupCode.tsx'

// A walk-in (W1, W3, W4): a student served without a booking, in their own line.
// 1. Check their MUN card: the pickup gap, with no exception. A pickup in the
//    old system counts too: the volunteer gives its date, or says none (decided 12 Nov).
// 2. Record it. Their next pickup is 30 days from today, online or in person.
// They choose their food from the shelf in person. The volunteer doesn't list it here
// since 19 Nov (the user's call: searching and ticking every item was slow, busy work
// while the student stood there). The limits are shown as a reminder instead.
// Its own tab since 14 Nov (the user's wish), not a small link under the counter.
// A card in the middle since 15 Nov, like Setup code, with the steps lighting up.

export function WalkIn() {
  const { forget } = useMe()
  const [version, setVersion] = useState(0)
  const load = useCounterPage(version, forget)
  const { values, set, clear } = useValues({ id_number: '', again: '' })
  const [oldSystem, setOldSystem] = useState<OldSystem>(NO_OLD_SYSTEM_ANSWER)
  // The old-system question, only for a card new here (15 Nov, Prakash). A student who
  // booked online or came before has an account, and their pickups here count, so
  // nobody looks them up in the old records. The server says when it's needed.
  const [askOldSystem, setAskOldSystem] = useState(false)
  const [checked, setChecked] = useState<WalkInCheck | null>(null)
  const [done, setDone] = useState<WalkInDone | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [sending, setSending] = useState(false)
  // A setup code given straight after a first walk-in (review S-3, 14 Nov).
  const [issued, setIssued] = useState<IssuedCode | null>(null)

  async function check(event: FormEvent) {
    event.preventDefault()
    setProblem(null)
    setFields({})
    // Typed twice: a typo would record the walk-in under someone else's number,
    // and block them for 30 days instead of this student.
    if (values.id_number.replace(/[\s-]/g, '') !== values.again.replace(/[\s-]/g, '')) {
      setProblem('Please fix the boxes marked in red.')
      setFields({ again: "The two numbers aren't the same. Check the card again." })
      return
    }
    const notAnswered = askOldSystem ? oldSystemProblem(oldSystem) : null
    if (notAnswered) {
      setProblem('Please fix the boxes marked in red.')
      setFields({ old_system_pickup_on: notAnswered })
      return
    }
    setSending(true)
    const answer = await send<WalkInCheck>('/api/walk-ins/check', {
      id_number: values.id_number,
      ...(askOldSystem ? oldSystemAnswer(oldSystem) : {}),
    })
    setSending(false)
    if (answer.ok) return nextStep(() => setChecked(answer.data))
    if (answer.status === 401) return forget()
    // A new card isn't a mistake: the question opens with a calm note, like Setup code,
    // and red only if they check again without answering.
    if ('old_system_pickup_on' in answer.fields && !askOldSystem) {
      setAskOldSystem(true)
      return
    }
    setProblem(answer.message)
    setFields(answer.fields)
  }

  function nextStudent() {
    // The number leaves the screen, and the shelf is asked for again.
    nextStep(() => {
      clear()
      setOldSystem(NO_OLD_SYSTEM_ANSWER)
      setAskOldSystem(false)
      setChecked(null)
      setDone(null)
      setIssued(null)
      setProblem(null)
      setFields({})
      setVersion((old) => old + 1)
    })
  }

  /** The number checked twice for the walk-in is still here, so it isn't typed again (review S-3). */
  async function giveSetupCode() {
    setProblem(null)
    setSending(true)
    const answer = await send<IssuedCode>('/api/student-setup-codes', { id_number: values.id_number })
    setSending(false)
    if (answer.ok) return nextStep(() => setIssued(answer.data))
    if (answer.status === 401) return forget()
    setProblem(answer.message)
  }

  // Which step is lit up: check the card, record it.
  // Done: every step gets its tick, "Record it" too (UX review, 15 Nov).
  const step = done ? 3 : checked?.can_serve ? 2 : 1
  // Each step starts at the top (18 Nov), and so does what's shown inside one:
  // "Can't be served" and the setup code are their own steps here.
  useTopOnNewStep(
    done && issued ? 'code' : done ? 'done' : checked === null ? 'check' : checked.can_serve ? 'record' : 'refused',
  )

  if (load.state === 'loading') return <Loading shape="page" />
  if (load.state === 'failed') return <p className="problem">Could not get the counter. Is the server running?</p>
  const { page } = load

  return (
    <DeskCard
      icon="person"
      title="Walk-in"
      lead="A student without a booking. Check their card, then record the visit."
      steps={['Check their MUN card', 'Record it']}
      step={step}
    >
      {!page.walk_ins_open && <p className="notice">{page.walk_ins_why_not}</p>}
      {/* Paused by missed pickups (18 Nov): shown whether or not they can be served today. */}
      {checked?.booking_paused && !done && (
        <BookingPausedBox idNumber={values.id_number} paused={checked.booking_paused} onLoggedOut={forget} />
      )}

      {done && issued ? (
        <StudentCodeBox issued={issued} justMade={done?.new_account} onDone={nextStudent} />
      ) : done ? (
        <DeskDone title="Walk-in recorded">
          {done.new_account && <p>An account was made for their card. To book online, they need a setup code.</p>}
          {done.cancelled && (
            <p>
              Their booking for {showDate(done.cancelled.pickup_date)} (bag {done.cancelled.code}) was cancelled.
            </p>
          )}
          <p>Their next pickup can be on {showDate(done.next_pickup_on)}.</p>
          <Problem message={problem} />
          <div className="desk-actions">
            {done.new_account && (
              <button type="button" onClick={giveSetupCode} disabled={sending} aria-busy={sending}>
                {sending ? 'Giving a code...' : 'Give them a setup code now'}
              </button>
            )}
            <button type="button" className={done.new_account ? 'secondary' : undefined} onClick={nextStudent}>
              Next student
            </button>
          </div>
        </DeskDone>
      ) : checked === null ? (
        <form onSubmit={check} noValidate autoComplete="off">
          <Problem message={problem} />
          <Field
            label="ID number on their MUN card"
            hint="Type it from the card itself. No card, no food: a student who lost it gets a new MUN card first."
            inputMode="numeric"
            value={values.id_number}
            onChange={(value) => {
              // Another card: whether it's new here is asked again.
              set('id_number')(value)
              setAskOldSystem(false)
            }}
            error={fields.id_number}
          />
          <Field label="Re-enter ID number" inputMode="numeric" value={values.again} onChange={set('again')} error={fields.again} />
          {askOldSystem && (
            <Reveal>
              <p className="notice gentle-note">This card is new here: one more question.</p>
              <OldSystemPickup
                answer={oldSystem}
                onChange={setOldSystem}
                error={fields.old_system_pickup_on}
                today={todayInNewfoundland()}
              />
            </Reveal>
          )}
          <button type="submit" className="auth-submit" disabled={sending || !page.walk_ins_open} aria-busy={sending}>
            {sending ? 'Checking...' : 'Check the card'}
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
          oldSystem={askOldSystem ? oldSystem : null}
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
  oldSystem,
  checked,
  limits,
  onDone,
  onStartAgain,
  onLoggedOut,
}: {
  idNumber: string
  // Only for a card new here: null when it wasn't asked.
  oldSystem: OldSystem | null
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
      ...(oldSystem ? oldSystemAnswer(oldSystem) : {}),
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
        {checked.new_account && ' This is their first visit: recording it makes an account for their card.'}
      </div>
      <p>
        They choose from the shelf themselves: up to {limits.item_limit} things, at most {limits.max_per_item} of any one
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

  async function turnOn() {
    setProblem(null)
    setState('sending')
    const answer = await send('/api/walk-ins/turn-booking-back-on', { id_number: idNumber })
    if (answer.ok) return setState('on')
    setState('paused')
    if (answer.status === 401) return onLoggedOut()
    setProblem(answer.message)
  }

  if (state === 'on') {
    return (
      <p className="done-box" role="status">
        Online booking is back on. Their missed pickups don't count any more.
      </p>
    )
  }
  return (
    <div className="notice booking-paused" role="status">
      <p>
        <strong>Their online booking is paused:</strong> {paused.missed} missed pickups in the last year. It comes back
        by itself on {showDate(paused.back_on)}.
      </p>
      <p>Have a quick word: if they can't come, they can cancel before booking closes. Then you can turn it back on.</p>
      <Problem message={problem} />
      <button
        type="button"
        className="secondary"
        onClick={turnOn}
        disabled={state === 'sending'}
        aria-busy={state === 'sending'}
      >
        {state === 'sending' ? 'Turning it on...' : 'Turn online booking back on'}
      </button>
    </div>
  )
}
