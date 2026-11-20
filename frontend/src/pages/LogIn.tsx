import { useState, type FormEvent } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router'
import { send, type Me } from '../api.ts'
import { Field, Problem } from '../forms.tsx'
import { useValues } from '../useValues.ts'
import { useMe } from '../me.ts'
import { AlreadyLoggedIn } from './AlreadyLoggedIn.tsx'
import { PageHeading } from '../PageHeading.tsx'
import { WelcomeSplash } from '../ui/WelcomeSplash.tsx'
import logoFull from '../assets/logo-full.png'
import { wantedSlot } from '../wantedSlot.ts'

// Logging in, for students (ID number) and for staff (username).

export function StudentLogIn() {
  return <LogIn who="student" />
}

export function StaffLogIn() {
  return <LogIn who="staff" />
}

function LogIn({ who }: { who: 'student' | 'staff' }) {
  const { me, loggedIn } = useMe()
  const navigate = useNavigate()
  const location = useLocation()
  // A time tapped on the home page before logging in: booked straight after (13 Nov night).
  const wanted = wantedSlot(location.state)
  const { values, set } = useValues({ name: '', password: '' })
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [sending, setSending] = useState(false)
  // After a good password: the welcome screen, then the person's page (13 Nov).
  const [welcome, setWelcome] = useState<{ words: string; sub: string; to: string } | null>(null)
  const [showPassword, setShowPassword] = useState(false)
  const student = who === 'student'
  // Sent here because the login ran out on a page (UX review B8, 15 Nov).
  const loggedOut = ranOut(location.state)

  // Before the "already logged in" check: by now they are logged in, and the welcome comes first.
  if (welcome !== null) {
    return (
      <WelcomeSplash
        words={welcome.words}
        sub={welcome.sub}
        // replace: the Back button skips the login page (UX review B5, 15 Nov).
        onDone={() =>
          navigate(welcome.to, { replace: true, state: welcome.to === '/' ? location.state : undefined })
        }
      />
    )
  }
  if (me.state === 'ready' && me.me !== null) {
    return <AlreadyLoggedIn me={me.me} />
  }

  async function logIn(event: FormEvent) {
    event.preventDefault()
    // Both boxes marked, not only the first (UX review, 15 Nov).
    const nameBox = student ? 'id_number' : 'username'
    const empty = {
      ...(values.name.trim() === '' && { [nameBox]: student ? 'Enter your ID number.' : 'Enter your username.' }),
      ...(values.password === '' && { password: 'Enter your password.' }),
    }
    if (Object.keys(empty).length > 0) {
      setProblem('Please correct the highlighted fields.')
      setFields(empty)
      return
    }
    setSending(true)
    const answer = await send<Me>(
      student ? '/api/student/login' : '/api/staff/login',
      student
        ? { id_number: values.name, password: values.password }
        : { username: values.name, password: values.password },
    )
    setSending(false)
    if (!answer.ok) {
      setProblem(answer.message)
      setFields(answer.fields)
      return
    }
    const account = answer.data
    setWelcome(
      account.kind === 'staff'
        ? {
            words: `Welcome back, ${account.username}`,
            sub: account.role === 'coordinator' ? 'Opening the counter. The Coordinator tab is at the top.' : 'Opening the counter',
            to: loggedOut?.from?.startsWith('/') ? loggedOut.from : '/counter',
          }
        : {
            words: 'Welcome back',
            sub: wanted ? `Holding ${wanted.label} for you` : "Let's get your pickup booked",
            // Pickup days, where a time is chosen (19 Nov). A wanted time is held there.
            to: '/',
          },
    )
    loggedIn(account)
  }

  return (
    <div className="auth">
      <section className="auth-card">
        <img className="auth-logo" src={logoFull} alt="MUN Campus Food Bank" width="640" height="409" />
        <PageHeading>Log in</PageHeading>
        <p className="auth-lead">
          {wanted
            ? `Log in to book ${wanted.label}`
            : student
              ? 'Log in to book a pickup and manage your booking.'
              : 'For food bank volunteers and coordinators.'}
        </p>
        {/* Two tabs, Student and Staff (decided 12 Nov): staff find their way in from
            the same page, without a link in the top bar or at the bottom. They're
            links, so /staff/login can still be bookmarked. */}
        <nav aria-label="Who is logging in" className="login-switch">
          <NavLink to="/login" end state={location.state}>
            Student
          </NavLink>
          <NavLink to="/staff/login" end>
            Staff
          </NavLink>
        </nav>
        {loggedOut && problem === null && (
          <p className="notice" role="status">
            Your session has ended. Please log in again.
          </p>
        )}
        <form onSubmit={logIn} noValidate>
          <Problem message={problem} />
          {student ? (
            <Field
              label="ID number"
              hint="The 9-digit number on your MUN card."
              inputMode="numeric"
              autoComplete="username"
              value={values.name}
              onChange={set('name')}
              error={fields.id_number}
              required
            />
          ) : (
            <Field
              label="Username"
              autoComplete="username"
              autoCapitalize="none"
              value={values.name}
              onChange={set('name')}
              error={fields.username}
              required
            />
          )}
          <Field
            label="Password"
            type={showPassword ? 'text' : 'password'}
            autoComplete="current-password"
            value={values.password}
            onChange={set('password')}
            error={fields.password}
            required
          />
          <div className="password-row">
            {/* Passphrases are easy to mistype on a phone (UX review, 15 Nov). */}
            <label className="check">
              <input type="checkbox" checked={showPassword} onChange={(event) => setShowPassword(event.target.checked)} />
              Show password
            </label>
            {/* Where most websites put it (19 Nov, Prakash: "phrase this like professional websites"). */}
            {student && (
              <Link className="forgot-link" to="/password-link" state={withReset(location.state)}>
                Forgot password?
              </Link>
            )}
          </div>
          <button type="submit" className="auth-submit" disabled={sending} aria-busy={sending}>
            {sending ? 'Checking...' : 'Log in'}
          </button>
        </form>

        {/* Setting up is a one-time thing, so it lives here, under the form, and not in
            the top bar (13 Nov night). */}
        <div className="auth-divider">
          <span>{student ? 'New to the Campus Food Bank?' : 'Have a setup code?'}</span>
        </div>
        {student ? (
          <>
            {/* By email since 19 Nov (L7): no setup code, no trip to the counter. */}
            <Link className="button ghost auth-secondary" to="/password-link" state={location.state}>
              Set up your password
            </Link>
            <p className="auth-small">
              Haven't visited the food bank yet? Please register at the counter first. A volunteer will set up your
              account.
            </p>
          </>
        ) : (
          <>
            <Link className="button ghost auth-secondary" to="/staff/setup">
              Set your staff password
            </Link>
            <p className="auth-small">Forgot your password? Ask a coordinator for a new setup code.</p>
          </>
        )}
      </section>
    </div>
  )
}

/** The page state for "Forgot password?": a reset, keeping a wanted time if there is one. */
function withReset(state: unknown): object {
  return { ...(typeof state === 'object' && state !== null ? state : {}), reset: true }
}

/** The login ran out on a page: where that page was, for staff to go back to. */
function ranOut(state: unknown): { from?: string } | null {
  if (typeof state !== 'object' || state === null || !('loggedOut' in state)) return null
  const from = (state as { from?: unknown }).from
  return { from: typeof from === 'string' ? from : undefined }
}
