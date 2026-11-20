import { useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { send, type Me } from '../api.ts'
import { Field, NewPasswordFields, Problem } from '../forms.tsx'
import { useValues } from '../useValues.ts'
import { useMe } from '../me.ts'
import { PageHeading } from '../PageHeading.tsx'
import { showDayAndClock } from '../time.ts'
import { nextStep } from '../ui/hooks.ts'
import { Loading } from '../ui/Loading.tsx'
import { WelcomeSplash } from '../ui/WelcomeSplash.tsx'
import logoFull from '../assets/logo-full.png'

// A first or forgotten password, by email (L7, L8, 19 Nov). No setup code, and no
// trip to the counter: the student types their MUN number and MCP, the food bank's
// records are checked, and a one-time link goes to the email on their record.
// Since 19 Nov evening (Prakash) the page says what happened: sent, the numbers don't
// match, or no email on the record. Wrong tries are limited, like logging in.

/** Set up a first password, or reset a forgotten one: the MUN number and MCP, then a link by email. */
export function PasswordLink() {
  const location = useLocation()
  // From "Forgot password?" on Log in: a reset. Otherwise a first password.
  const reset = typeof location.state === 'object' && location.state !== null && 'reset' in location.state
  const { values, set } = useValues({ id_number: '', mcp: '' })
  const [sent, setSent] = useState<string | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [sending, setSending] = useState(false)

  async function ask(event: FormEvent) {
    event.preventDefault()
    setProblem(null)
    setFields({})
    setSending(true)
    const answer = await send<{ message: string }>('/api/password-link', values)
    setSending(false)
    if (answer.ok) return nextStep(() => setSent(answer.data.message))
    setProblem(answer.message)
    setFields(answer.fields)
  }

  return (
    <div className="auth">
      <section className="auth-card">
        <img className="auth-logo" src={logoFull} alt="MUN Campus Food Bank" width="640" height="409" />
        <PageHeading>{reset ? 'Reset your password' : 'Set up your password'}</PageHeading>
        {sent ? (
          <>
            <div className="done-box" role="status">
              <p>
                <strong>Check your email</strong>
              </p>
              <p className="done-detail">{sent}</p>
            </div>
            {/* Until there's a real email service (app/mail.py): the demo's inbox. */}
            <p className="auth-small">
              Demo: the email is in the <Link to="/pretend-inbox">pretend inbox</Link>.
            </p>
          </>
        ) : (
          <>
            <p className="auth-lead">Enter your MUN ID number and MCP number. We'll email you a link to set your password.</p>
            <form onSubmit={ask} noValidate>
              <Problem message={problem} />
              <Field
                label="ID number"
                hint="The 9-digit number on your MUN card."
                inputMode="numeric"
                autoComplete="username"
                value={values.id_number}
                onChange={set('id_number')}
                error={fields.id_number}
                required
              />
              <Field
                label="MCP number"
                hint="The 12-digit number on your MCP card."
                inputMode="numeric"
                autoComplete="off"
                maxLength={20}
                value={values.mcp}
                onChange={set('mcp')}
                error={fields.mcp}
                required
              />
              <button type="submit" className="auth-submit" disabled={sending} aria-busy={sending}>
                {sending ? 'Sending...' : 'Send link'}
              </button>
            </form>
          </>
        )}
        <div className="auth-divider">
          <span>Already have a password?</span>
        </div>
        <Link className="button ghost auth-secondary" to="/login" state={location.state}>
          Log in
        </Link>
        <p className="auth-small">
          Haven't visited the food bank yet? Please register at the counter first. A volunteer will add your email
          address.
        </p>
      </section>
    </div>
  )
}

/**
 * The link from the email. Its secret is after the # in the address: browsers never
 * send that part to a server, and it's taken out of the address bar at once, so it
 * isn't left in the history either.
 */
export function SetPassword() {
  const { loggedIn } = useMe()
  const navigate = useNavigate()
  const [secret] = useState(() => window.location.hash.slice(1))
  const { values, set } = useValues({ password: '', again: '' })
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [gone, setGone] = useState<string | null>(secret === '' ? 'This link is incomplete. Please use the full link from your email, or request a new one.' : null)
  const [sending, setSending] = useState(false)
  const [welcome, setWelcome] = useState(false)

  useEffect(() => {
    if (window.location.hash) window.history.replaceState(null, '', window.location.pathname)
  }, [])

  if (welcome) {
    return (
      <WelcomeSplash
        words="Welcome to the Campus Food Bank"
        sub="You're all set. Let's book your pickup"
        onDone={() => navigate('/', { replace: true })}
      />
    )
  }

  async function choose(event: FormEvent) {
    event.preventDefault()
    if (values.password !== values.again) {
      setProblem('Please correct the highlighted fields.')
      setFields({ again: "The passwords don't match." })
      return
    }
    setProblem(null)
    setFields({})
    setSending(true)
    const answer = await send<Me>('/api/set-password', { link: secret, new_password: values.password })
    setSending(false)
    if (answer.ok) {
      setWelcome(true)
      return loggedIn(answer.data)
    }
    if (answer.status === 410) return setGone(answer.message)
    setProblem(answer.message)
    setFields(answer.fields)
  }

  return (
    <div className="auth">
      <section className="auth-card">
        <img className="auth-logo" src={logoFull} alt="MUN Campus Food Bank" width="640" height="409" />
        <PageHeading>Choose your password</PageHeading>
        {gone ? (
          <>
            <p className="problem" role="alert">
              {gone}
            </p>
            <Link className="button auth-secondary" to="/password-link">
              Request a new link
            </Link>
          </>
        ) : (
          <>
            <p className="auth-lead">You'll use your MUN ID number and this password to log in.</p>
            <form onSubmit={choose} noValidate>
              <Problem message={problem} />
              <NewPasswordFields
                password={values.password}
                again={values.again}
                onPassword={set('password')}
                onAgain={set('again')}
                error={fields.new_password}
                againError={fields.again}
              />
              <button type="submit" className="auth-submit" disabled={sending} aria-busy={sending}>
                {sending ? 'Saving...' : 'Save password and log in'}
              </button>
            </form>
          </>
        )}
      </section>
    </div>
  )
}

type InboxEmail = { to: string; subject: string; body: string; sent_at: string }

/**
 * Until there's a real email service: what the pretend one "sent", so a demo can show
 * the password email arriving. It stands for the students' own inboxes.
 */
export function PretendInbox() {
  const [emails, setEmails] = useState<InboxEmail[] | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    fetch('/api/pretend-inbox')
      .then((response) => (response.ok ? response.json() : Promise.reject(new Error(String(response.status)))))
      .then((data: InboxEmail[]) => setEmails(data))
      .catch(() => setFailed(true))
  }, [])

  return (
    <div className="narrow-wide">
      <PageHeading>Pretend inbox</PageHeading>
      <p className="notice">
        Demo only. On the real website, each email goes to the student's own inbox, and this page goes away.
      </p>
      {failed && <p className="problem">We couldn't load the emails. Please try again.</p>}
      {emails === null && !failed && <Loading shape="page" />}
      {emails?.length === 0 && <p className="muted">No emails yet.</p>}
      {emails?.map((email) => (
        <article className="card pretend-email" key={`${email.sent_at}-${email.to}`}>
          <header className="card-header">
            <h2 className="in-card">{email.subject}</h2>
          </header>
          <p className="muted">
            To {email.to} · {showDayAndClock(email.sent_at)}
          </p>
          {email.body.split('\n').map((line, n) =>
            line.startsWith('http') ? (
              <p key={n}>
                <a href={line}>{line.includes('#') ? 'Choose your password' : line}</a>
              </p>
            ) : (
              line && <p key={n}>{line}</p>
            ),
          )}
        </article>
      ))}
    </div>
  )
}
