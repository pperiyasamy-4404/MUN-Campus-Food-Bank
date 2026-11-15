import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { send, type IssuedCode } from '../api.ts'
import {
  Field,
  OldSystemPickup,
  Problem,
  SetupCodeBox,
} from '../forms.tsx'
import { NO_OLD_SYSTEM_ANSWER, oldSystemAnswer, oldSystemProblem, type OldSystem } from '../oldSystem.ts'
import { useValues } from '../useValues.ts'
import { useMe } from '../me.ts'
import { showDate, todayInNewfoundland } from '../time.ts'

// At the counter: the volunteer checks a student's MUN card and gives them a
// setup code (R1). A new card gets an account. A card that has one gets a new
// code, which is how a forgotten password is reset.
// While the food bank switches over, the volunteer also types a new card's
// last pickup from the old records, so the 30 days count from it (decided 12 Nov).
// Since 14 Nov (review S-4) it's asked only when the server says the card is new.
// Its own tab since 13 Nov night (the user's wish), and part of Accounts since 15 Nov
// (pages/Accounts.tsx), which draws the card around it.

export function StudentCodes({ issued, onIssued }: { issued: IssuedCode | null; onIssued: (code: IssuedCode | null) => void }) {
  const { forget } = useMe()
  const { values, set, clear } = useValues({ id_number: '', again: '' })
  const [oldSystem, setOldSystem] = useState<OldSystem>(NO_OLD_SYSTEM_ANSWER)
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [sending, setSending] = useState(false)
  // "My flatmate knows my password": end every login of the account now (review X5d, 14 Nov).
  const [logOutEverywhere, setLogOutEverywhere] = useState(false)
  // The old-system question, only for a new card (review S-4, 14 Nov). A card with an
  // account answered it when the account was made, so a password reset skips it. The
  // server says when it's needed, under that box, and the page shows it then.
  const [askOldSystem, setAskOldSystem] = useState(false)

  async function giveCode(event: FormEvent) {
    event.preventDefault()
    setProblem(null)
    setFields({})
    // Typed twice: a typo would make an account for someone else's number, and
    // the student's code wouldn't work with their real one.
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
    const answer = await send<IssuedCode>('/api/student-setup-codes', {
      id_number: values.id_number,
      ...(askOldSystem ? oldSystemAnswer(oldSystem) : {}),
      log_out_everywhere: logOutEverywhere,
    })
    setSending(false)
    if (!answer.ok) {
      if (answer.status === 401) forget() // the 12 hours are over: back to the login page
      // A new card isn't a mistake: the question opens, with a calm note, and red
      // only if they press Give a setup code again without answering (15 Nov).
      if ('old_system_pickup_on' in answer.fields) {
        setAskOldSystem(true)
        return
      }
      setProblem(answer.message)
      setFields(answer.fields)
      return
    }
    // The number isn't needed any more, so it leaves the screen straight away.
    clear()
    setOldSystem(NO_OLD_SYSTEM_ANSWER)
    setAskOldSystem(false)
    setLogOutEverywhere(false)
    onIssued(answer.data)
  }

  if (issued) return <StudentCodeBox issued={issued} onDone={() => onIssued(null)} />

  return (
    <>
      <p className="muted small-print">The number is only used to find or make their account, and is never shown again.</p>
      <form onSubmit={giveCode} noValidate autoComplete="off">
        <Problem message={problem} />
        <Field
          label="ID number on the MUN card"
          hint="Type it from the card itself. No card, no food: a student who lost it gets a new MUN card first."
          inputMode="numeric"
          value={values.id_number}
          onChange={set('id_number')}
          error={fields.id_number}
          required
        />
        <Field
          label="Re-enter ID number"
          inputMode="numeric"
          value={values.again}
          onChange={set('again')}
          error={fields.again}
          required
        />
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
        <label className="check">
          <input type="checkbox" checked={logOutEverywhere} onChange={(event) => setLogOutEverywhere(event.target.checked)} />
          Log them out everywhere now (if someone else knows their password)
        </label>
        <button type="submit" className="auth-submit" disabled={sending} aria-busy={sending}>
          {sending ? 'Giving a code...' : 'Give a setup code'}
        </button>
      </form>
    </>
  )
}

/**
 * A student's new setup code, with what to tell them. Here, and on the Walk-in page
 * after a first visit (review S-3), so the volunteer doesn't type the number again.
 */
export function StudentCodeBox({ issued, onDone }: { issued: IssuedCode; onDone: () => void }) {
  return (
    <SetupCodeBox
      title={issued.new_account ? 'New account made' : 'New setup code for an existing account'}
      code={issued}
      onDone={onDone}
    >
      {!issued.new_account && <p>Their old password keeps working until they use this code.</p>}
      {issued.next_pickup_on && (
        <p className="notice">
          From their last pickup, they can't get food again until {showDate(issued.next_pickup_on)}. Tell them
          booking will wait until then.
        </p>
      )}
      <div className="tell">
        <p>
          <strong>Tell the student:</strong>
        </p>
        <ol>
          <li>On your own phone, open the food bank website and choose "Set up your account".</li>
          <li>Type your ID number and this code, then choose a password.</li>
          <li>Please don't use your MUN password.</li>
        </ol>
      </div>
    </SetupCodeBox>
  )
}

/**
 * Something new in a form that opens smoothly, instead of jumping in (15 Nov, Prakash:
 * the old-system question "showed up out of nowhere"). It grows to its height and fades
 * in, then scrolls into view if it's below the screen. With less motion asked for, it
 * just appears.
 */
function Reveal({ children }: { children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const timer = setTimeout(() => box.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }), 320)
    return () => clearTimeout(timer)
  }, [])
  return (
    <div className="reveal" ref={box}>
      <div className="reveal-inner">{children}</div>
    </div>
  )
}
