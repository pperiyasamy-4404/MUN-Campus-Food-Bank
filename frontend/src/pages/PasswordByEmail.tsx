import { useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { send, type Me } from '../api.ts'
import { Field, NewPasswordFields, Problem } from '../forms.tsx'
import { useValues } from '../useValues.ts'
import { useMe } from '../me.ts'
import { PageHeading } from '../PageHeading.tsx'
import { showDayAndClock } from '../time.ts'
import { Loading } from '../ui/Loading.tsx'
import { WelcomeSplash } from '../ui/WelcomeSplash.tsx'
import logoFull from '../assets/logo-full.png'

// A first or forgotten password, by email (L7, L8, 19 Nov). No setup code, and no
// trip to the counter: the student types their MUN number and MCP, Link2Feed checks
// they match, and a one-time link goes to the email on their Link2Feed record.
// The page says the same thing whatever happened, so it tells nobody whether
// someone uses a food bank.

/** "New here, or forgot your password?": the MUN number and MCP, then a link by email. */
export function PasswordLink() {
  const location = useLocation()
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
    if (answer.ok) return setSent(answer.data.message)
    setProblem(answer.message)
    setFields(answer.fields)
  }

  return (
    <div className="auth">
      <section className="auth-card">
        <img className="auth-logo" src={logoFull} alt="MUN Campus Food Bank" width="640" height="409" />
        <PageHeading>Get a password link</PageHeading>
        <p className="auth-lead">
          New here, or forgot your password? We check your numbers with Link2Feed, the records the food banks share,
          and email a link to the address on your record.
        </p>
        {sent ? (
          <>
            <p className="done-box" role="status">
              {sent}
            </p>
            {/* Until there's a real email service (app/mail.py): the demo's inbox. */}
            <p className="auth-small">
              Demo: the email is in the <Link to="/pretend-inbox">pretend inbox</Link>.
            </p>
          </>
        ) : (
          <form onSubmit={ask} noValidate>
            <Problem message={problem} />
            <Field
              label="ID number"
              hint="The 9 digits on your MUN card."
              inputMode="numeric"
              autoComplete="username"
              value={values.id_number}
              onChange={set('id_number')}
              error={fields.id_number}
              required
            />
            <Field
              label="MCP number"
              hint="The 12 digits on your MCP card (your health card). It isn't saved."
              inputMode="numeric"
              autoComplete="off"
              maxLength={20}
              value={values.mcp}
              onChange={set('mcp')}
              error={fields.mcp}
              required
            />
            <button type="submit" className="auth-submit" disabled={sending} aria-busy={sending}>
              {sending ? 'Checking...' : 'Email me a link'}
            </button>
          </form>
        )}
        <div className="auth-divider">
          <span>Already have a password?</span>
        </div>
        <Link className="button ghost auth-secondary" to="/login" state={location.state}>
          Log in
        </Link>
        <p className="auth-small">
          Never been to the food bank? Come to the counter first: a volunteer signs you up, with your email.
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
  const [gone, setGone] = useState<string | null>(secret === '' ? 'This link is missing its last part.' : null)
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
        onDone={() => navigate('/book', { replace: true })}
      />
    )
  }

  async function choose(event: FormEvent) {
    event.preventDefault()
    if (values.password !== values.again) {
      setProblem('Please fix the boxes marked in red.')
      setFields({ again: "The two passwords aren't the same." })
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
              Get a new link
            </Link>
          </>
        ) : (
          <>
            <p className="auth-lead">You'll log in with your MUN number and this password.</p>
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
                {sending ? 'Saving...' : 'Save my password and log in'}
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
      {failed && <p className="problem">Could not get the emails. Is the server running?</p>}
      {emails === null && !failed && <Loading shape="page" />}
      {emails?.length === 0 && <p className="muted">Nothing sent yet.</p>}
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
