import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { send, type Me } from '../api.ts'
import { Field, NewPasswordFields, Problem } from '../forms.tsx'
import { useValues } from '../useValues.ts'
import { useMe } from '../me.ts'
import { AlreadyLoggedIn } from './AlreadyLoggedIn.tsx'
import { PageHeading } from '../PageHeading.tsx'
import { WelcomeSplash } from '../ui/WelcomeSplash.tsx'
import logoFull from '../assets/logo-full.png'

// Choosing a staff password with a setup code from a coordinator (R3). The same page
// resets a forgotten password: it's just a new code. Students had setup codes too until
// 19 Nov: their password comes by email now (pages/PasswordByEmail.tsx, L7).

export function StaffSetUp() {
  const { me, loggedIn } = useMe()
  const navigate = useNavigate()
  const { values, set } = useValues({ name: '', code: '', password: '', again: '' })
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [sending, setSending] = useState(false)
  // After the password is chosen: a welcome, then the counter (13 Nov).
  const [welcome, setWelcome] = useState<string | null>(null)

  if (welcome !== null) {
    return (
      <WelcomeSplash
        words={`You're all set, ${welcome}`}
        sub="Welcome to the team"
        // replace: the Back button skips the setup page (UX review B5, 15 Nov).
        onDone={() => navigate('/counter', { replace: true })}
      />
    )
  }
  if (me.state === 'ready' && me.me !== null) {
    return <AlreadyLoggedIn me={me.me} />
  }

  async function setUp(event: FormEvent) {
    event.preventDefault()
    // Checked here, because the server only ever sees one copy.
    if (values.password !== values.again) {
      setProblem('Please fix the boxes marked in red.')
      setFields({ again: "The two passwords aren't the same." })
      return
    }
    setSending(true)
    const answer = await send<Me>('/api/staff/setup', {
      username: values.name,
      setup_code: values.code,
      new_password: values.password,
    })
    setSending(false)
    if (!answer.ok) {
      setProblem(answer.message)
      setFields(answer.fields)
      return
    }
    const account = answer.data
    if (account.kind === 'staff') setWelcome(account.username)
    loggedIn(account)
  }

  return (
    <div className="auth">
      <section className="auth-card">
        <img className="auth-logo" src={logoFull} alt="MUN Campus Food Bank" width="640" height="409" />
        <PageHeading>Choose your staff password</PageHeading>
        <p className="auth-lead">Use the setup code a coordinator gave you.</p>
        <form onSubmit={setUp} noValidate>
          <Problem message={problem} />
          <Field
            label="Username"
            hint="The one a coordinator gave you."
            autoComplete="username"
            autoCapitalize="none"
            value={values.name}
            onChange={set('name')}
            error={fields.username}
            required
          />
          <Field
            label="Setup code"
            hint="8 letters and numbers, like K7QM-4TXP."
            autoComplete="one-time-code"
            autoCapitalize="characters"
            spellCheck={false}
            className="code-input"
            value={values.code}
            onChange={set('code')}
            error={fields.setup_code}
            required
          />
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

        <div className="auth-divider">
          <span>Already have a password?</span>
        </div>
        <Link className="button ghost auth-secondary" to="/staff/login">
          Log in
        </Link>
        <p className="auth-small">Code not working? Ask a coordinator for a new one.</p>
      </section>
    </div>
  )
}
