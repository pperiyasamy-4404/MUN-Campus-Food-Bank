import { useEffect, useState, type FormEvent } from 'react'
import { send, type IssuedCode, type Volunteer } from '../api.ts'
import { Field, Problem, SetupCodeBox } from '../forms.tsx'
import { useValues } from '../useValues.ts'
import { useMe } from '../me.ts'
import { showDay, showDayAndClock } from '../time.ts'
import { ConfirmDialog } from '../ui/ConfirmDialog.tsx'
import { Icon } from '../ui/Icon.tsx'
import { Loading } from '../ui/Loading.tsx'

// Staff accounts (R3), on the Accounts card since 15 Nov (pages/Accounts.tsx): every volunteer and coordinator. A coordinator adds a
// volunteer, gives a new setup code, makes someone a coordinator or a volunteer
// (several coordinators since 11 Nov), or switches an account off when someone
// leaves. Their own row has no buttons: another coordinator changes it.

// Why a setup code was given: the words around it change.
type Why = 'added' | 'new code' | 'switched back on'

type List = { state: 'loading' } | { state: 'failed' } | { state: 'ready'; volunteers: Volunteer[] }

// A change waiting for "Are you sure?" in the app's own box (UX review, 15 Nov; was confirm()).
type Asking = { volunteer: Volunteer; change: 'switch off' | 'coordinator' | 'volunteer' }

export function StaffAccounts() {
  const { forget } = useMe()
  const [list, setList] = useState<List>({ state: 'loading' })
  const [problem, setProblem] = useState<string | null>(null)
  // The code just given, who it's for, and why. Shown once, until Done.
  const [issued, setIssued] = useState<{ username: string; code: IssuedCode; why: Why } | null>(null)
  const [asking, setAsking] = useState<Asking | null>(null)
  const [sending, setSending] = useState(false)

  // Each change adds 1, which asks for the list again.
  const [version, setVersion] = useState(0)
  const refresh = () => setVersion((old) => old + 1)

  useEffect(() => {
    // If the page goes away before the answer comes, drop the answer.
    let stillWanted = true
    fetch('/api/volunteers')
      .then(async (response) => {
        if (response.status === 401) return stillWanted && forget()
        if (!response.ok) throw new Error(`The server answered ${response.status}`)
        const volunteers = (await response.json()) as Volunteer[]
        if (stillWanted) setList({ state: 'ready', volunteers })
      })
      .catch(() => {
        if (stillWanted) setList({ state: 'failed' })
      })
    return () => {
      stillWanted = false
    }
  }, [version, forget])

  async function newCode(volunteer: Volunteer) {
    const answer = await send<IssuedCode>(`/api/volunteers/${volunteer.id}/setup-code`)
    if (!answer.ok) {
      if (answer.status === 401) forget()
      return setProblem(answer.message)
    }
    setProblem(null)
    setIssued({ username: volunteer.username, code: answer.data, why: 'new code' })
    refresh()
  }

  /** Switch off, or make coordinator or volunteer, once the box said yes. */
  async function makeChange({ volunteer, change }: Asking) {
    setSending(true)
    const path = change === 'switch off' ? 'switch-off' : `make-${change}`
    const answer = await send<Volunteer>(`/api/volunteers/${volunteer.id}/${path}`)
    setSending(false)
    setAsking(null)
    if (!answer.ok) {
      if (answer.status === 401) forget()
      return setProblem(answer.message)
    }
    setProblem(null)
    refresh()
  }

  async function switchOn(volunteer: Volunteer) {
    const answer = await send<{ volunteer: Volunteer; code: IssuedCode }>(`/api/volunteers/${volunteer.id}/switch-on`)
    if (!answer.ok) {
      if (answer.status === 401) forget()
      return setProblem(answer.message)
    }
    setProblem(null)
    setIssued({ username: volunteer.username, code: answer.data.code, why: 'switched back on' })
    refresh()
  }

  return (
    <div>
      <p className="muted small-print">
        They choose their own password with a setup code; you never see it. To add a coordinator, add them as a
        volunteer, then make them a coordinator.
      </p>

      {issued && (
        <SetupCodeBox
          title={
            issued.why === 'switched back on'
              ? `${issued.username} is switched back on`
              : `Setup code for ${issued.username}`
          }
          code={issued.code}
          onDone={() => setIssued(null)}
        >
          <p>
            Give it to {issued.username} with their username. They choose a password on the Log in page,
            under Staff, then "Choose your password".
            {issued.why === 'new code' && ' Their old password keeps working until they use this code.'}
            {issued.why === 'switched back on' && ' Their old password no longer works.'}
          </p>
        </SetupCodeBox>
      )}

      <AddVolunteer
        onAdded={(username, code) => {
          setIssued({ username, code, why: 'added' })
          refresh()
        }}
        onLoggedOut={forget}
      />

      <h2>Everyone</h2>
      <Problem message={problem} />
      {list.state === 'loading' && <Loading shape="rows" />}
      {list.state === 'failed' && <p className="problem">We couldn't load the staff list. Please try again in a moment.</p>}
      {list.state === 'ready' && (
        <table className="people">
          <thead>
            <tr>
              <th scope="col">Username and role</th>
              <th scope="col">Account</th>
              <th scope="col">
                <span className="visually-hidden">Changes</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {list.volunteers.map((volunteer) => (
              <tr key={volunteer.id} className={volunteer.switched_off_at ? 'switched-off' : undefined}>
                <th scope="row">
                  {volunteer.username}
                  {/* Under the name, not in its own column, so the table still fits a phone. */}
                  <span className="role-line">
                    {volunteer.role === 'coordinator' ? 'Coordinator' : 'Volunteer'}
                    {volunteer.you && ' (you)'}
                  </span>
                </th>
                <td>{accountState(volunteer)}</td>
                <td>
                  {volunteer.you ? (
                    <span className="muted">That's you</span>
                  ) : volunteer.switched_off_at ? (
                    <div className="row-actions">
                      <button type="button" className="secondary" onClick={() => switchOn(volunteer)}>
                        Switch back on
                      </button>
                    </div>
                  ) : (
                    <div className="row-actions">
                      <button type="button" className="secondary" onClick={() => newCode(volunteer)}>
                        New setup code
                      </button>
                      <button
                        type="button"
                        className="secondary"
                        onClick={() =>
                          setAsking({ volunteer, change: volunteer.role === 'coordinator' ? 'volunteer' : 'coordinator' })
                        }
                      >
                        {volunteer.role === 'coordinator' ? 'Make volunteer' : 'Make coordinator'}
                      </button>
                      <button type="button" className="danger" onClick={() => setAsking({ volunteer, change: 'switch off' })}>
                        <Icon name="warning" className="button-icon" /> Switch off
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {asking && <AreYouSure asking={asking} sending={sending} onYes={() => makeChange(asking)} onNo={() => setAsking(null)} />}
    </div>
  )
}

function AreYouSure({
  asking: { volunteer, change },
  sending,
  onYes,
  onNo,
}: {
  asking: Asking
  sending: boolean
  onYes: () => void
  onNo: () => void
}) {
  const name = volunteer.username
  if (change === 'switch off') {
    return (
      <ConfirmDialog title={`Switch off ${name}?`} yes={`Switch off ${name}`} danger busy={sending} onYes={onYes} onNo={onNo}>
        <p>They'll be logged out straight away, and can't log in until you switch them back on.</p>
      </ConfirmDialog>
    )
  }
  if (change === 'coordinator') {
    return (
      <ConfirmDialog title={`Make ${name} a coordinator?`} yes="Make coordinator" busy={sending} onYes={onYes} onNo={onNo}>
        <p>They'll be able to close days, change settings and manage staff, using their current password.</p>
      </ConfirmDialog>
    )
  }
  return (
    <ConfirmDialog title={`Make ${name} a volunteer?`} yes="Make volunteer" busy={sending} onYes={onYes} onNo={onNo}>
      <p>They'll lose access to the coordinator pages immediately.</p>
    </ConfirmDialog>
  )
}

function accountState(volunteer: Volunteer): string {
  if (volunteer.switched_off_at) return `Switched off on ${showDay(volunteer.switched_off_at)}`
  if (volunteer.password_set) return 'Ready'
  if (volunteer.setup_code_expires_at) {
    return `Waiting for them to set a password. Their code expires ${showDayAndClock(volunteer.setup_code_expires_at)}`
  }
  return 'No password yet, and their code has expired. Please give them a new one.'
}

function AddVolunteer({
  onAdded,
  onLoggedOut,
}: {
  onAdded: (username: string, code: IssuedCode) => void
  onLoggedOut: () => void
}) {
  const { values, set, clear } = useValues({ username: '' })
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [sending, setSending] = useState(false)

  async function add(event: FormEvent) {
    event.preventDefault()
    setSending(true)
    const answer = await send<{ volunteer: Volunteer; code: IssuedCode }>('/api/volunteers', {
      username: values.username,
    })
    setSending(false)
    if (!answer.ok) {
      if (answer.status === 401) onLoggedOut()
      setProblem(answer.message)
      setFields(answer.fields)
      return
    }
    setProblem(null)
    setFields({})
    clear()
    onAdded(answer.data.volunteer.username, answer.data.code)
  }

  return (
    <form className="desk-panel add-form" onSubmit={add} noValidate autoComplete="off">
      <h2>Add a volunteer</h2>
      <Problem message={problem} />
      <Field
        label="Username"
        hint="A first name or a nickname, like Sam. Add an initial if two people share a name."
        value={values.username}
        onChange={set('username')}
        error={fields.username}
        required
      />
      <button type="submit" disabled={sending} aria-busy={sending}>
        {sending ? 'Adding...' : 'Add and give a setup code'}
      </button>
    </form>
  )
}
