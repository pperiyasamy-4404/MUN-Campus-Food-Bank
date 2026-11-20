import { useEffect, useLayoutEffect, useRef, useState, ViewTransition, type ReactNode } from 'react'
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate, useNavigationType } from 'react-router'
import { useMe } from './me.ts'
import { PageHeading } from './PageHeading.tsx'
import logoMark from './assets/logo-mark-white.png'
import { goToTheTop, prefersLessMotion, useOnline } from './ui/hooks.ts'
import { LineIcon, type LineShape } from './ui/LineIcon.tsx'
import { Loading } from './ui/Loading.tsx'
import { SiteFooter } from './ui/SiteFooter.tsx'
import { WelcomeSplash } from './ui/WelcomeSplash.tsx'

// Browsers that can't do a smooth change between pages (React's <ViewTransition>)
// get the old fade-in on each new page instead.
const smoothPageChanges = typeof document !== 'undefined' && 'startViewTransition' in document
// How long the goodbye screen takes to cover the page (its fade in is 140 ms).
const GOODBYE_COVERS_MS = 250

/** The bar at the top of every page, and the page under it. */
export function Layout() {
  const { me, logOut } = useMe()
  const navigate = useNavigate()
  const location = useLocation()
  const online = useOnline()
  const account = me.state === 'ready' ? me.me : null
  // The browser's Back and Forward (19 Nov, Prakash: "no transition, harsh"). React
  // finishes an update made during Back at once, with no view transition, so the new
  // page rises in by itself, like the tab slide (page-rise in polish.css). Not the very
  // first page, and not with less movement asked for. No fill, so no transform stays.
  const navigationType = useNavigationType()
  const page = useRef<HTMLElement>(null)
  const firstPage = useRef(true)
  useLayoutEffect(() => {
    if (firstPage.current) {
      firstPage.current = false
      return
    }
    if (navigationType !== 'POP' || prefersLessMotion()) return
    page.current?.firstElementChild?.animate(
      [
        { opacity: 0, transform: 'translateY(16px)' },
        { opacity: 1, transform: 'none' },
      ],
      { duration: 420, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
    )
  }, [location.key, navigationType])
  // On the Log in and Set up pages, the Log in button up top would only point at the page itself.
  const onLogInPage = /^\/(staff\/)?(login|setup)$/.test(location.pathname)
  // Logging out shows a goodbye screen (13 Nov night), so it feels like something happened.
  const [leaving, setLeaving] = useState(false)
  // Every page opens at the top (18 Nov, Prakash: pages opened scrolled to the bottom).
  // Changing page here only swaps what's under the header, so the browser kept the
  // old place: a tab clicked at the end of a long page opened the next one at the
  // same height, which on a shorter page is its bottom. The Back button too: main.tsx
  // tells the browser not to put back the old place. Steps inside a page: useTopOnNewStep.
  useLayoutEffect(() => goToTheTop(), [location.pathname])
  // On a phone the tabs are one row that scrolls sideways (UX review, 15 Nov): the tab
  // you're on is brought into view, so Stock or Coordinator isn't hidden off the edge.
  const tabs = useRef<HTMLElement>(null)
  useEffect(() => {
    const row = tabs.current
    const active = row?.querySelector<HTMLElement>('a.active')
    if (!row || !active || row.scrollWidth <= row.clientWidth) return
    const left = active.offsetLeft - row.offsetLeft
    if (left < row.scrollLeft || left + active.offsetWidth > row.scrollLeft + row.clientWidth) {
      row.scrollLeft = left - 16
    }
  }, [location.pathname])
  // And the row fades out at an edge with more tabs past it (20 Nov): the scrollbar is
  // hidden, so without it nothing said Packing and Stock were there to swipe to.
  useEffect(() => {
    const row = tabs.current
    if (!row) return
    const show = () => {
      row.dataset.moreLeft = String(row.scrollLeft > 1)
      row.dataset.moreRight = String(row.scrollLeft + row.clientWidth < row.scrollWidth - 1)
    }
    show()
    row.addEventListener('scroll', show, { passive: true })
    window.addEventListener('resize', show)
    return () => {
      row.removeEventListener('scroll', show)
      window.removeEventListener('resize', show)
    }
    // Who is logged in decides which tabs there are, and so how wide the row is.
  }, [account?.kind])

  // The goodbye screen covers everything first; only then does the logging out
  // happen underneath it, so the page never jumps to Log in before the goodbye.
  // Under the cover it goes straight to the pickup days, then logs out there, so the
  // Log in page never shows on the way (13 Nov night).
  function logOutAndLeave() {
    setLeaving(true)
    window.setTimeout(() => {
      navigate('/')
      void logOut()
    }, GOODBYE_COVERS_MS)
  }

  return (
    <>
      {/* A claret bar (decided 12 Nov night): the name, the tabs with icons like the
          my.mun.ca portal, and the account links on the right, in one row. */}
      <header className="top">
        <div className={account?.kind === 'staff' ? 'top-inner top-staff' : 'top-inner'}>
          {/* The food bank's logo, in white so it shows on the claret bar (13 Nov). Only the
              MUN shape: its small "Campus Food Bank" lettering can't be read this size, so
              the name stays as text. alt="" because the words next to it say it already. */}
          <Link to="/" className="brand">
            <img className="brand-mark" src={logoMark} alt="" width="80" height="45" />
            {/* Staff have six tabs: on a narrower screen the name hides (still read out). */}
            <span className="brand-name">Campus Food Bank</span>
          </Link>
          <nav aria-label="Account" className="account-links">
            {/* Only Log in up here (13 Nov night): setting up an account is a one-time
                thing, so its link lives on the Log in page instead. */}
            {account === null && me.state !== 'loading' && !onLogInPage && (
              <NavLink to="/login" className="header-login">
                Log in
              </NavLink>
            )}
            {account !== null && (
              <>
                {account.kind === 'staff' && <span className="who">{account.username}</span>}
                <button type="button" className="header-logout" onClick={logOutAndLeave} disabled={leaving}>
                  Log out
                </button>
              </>
            )}
          </nav>
          <nav aria-label="Main" className="tabs" ref={tabs}>
            <Tab to="/" end shape="calendar">
              Pickup days
            </Tab>
            {account?.kind === 'student' && (
              <Tab to="/book" shape="bag">
                Book
              </Tab>
            )}
            {account?.kind === 'staff' && (
              <Tab to="/counter" shape="card">
                Counter
              </Tab>
            )}
            {account?.kind === 'staff' && (
              <Tab to="/walk-in" shape="person">
                Walk-in
              </Tab>
            )}
            {/* Coordinators only since 19 Nov: students' setup codes went (L7). */}
            {account?.kind === 'staff' && account.role === 'coordinator' && (
              <Tab to="/accounts" shape="key">
                Accounts
              </Tab>
            )}
            {account?.kind === 'staff' && (
              <Tab to="/packing" shape="box">
                Packing
              </Tab>
            )}
            {account?.kind === 'staff' && (
              <Tab to="/stock" shape="list">
                Stock
              </Tab>
            )}
            {account?.kind === 'staff' && account.role === 'coordinator' && (
              <Tab to="/coordinator" shape="sliders">
                Coordinator
              </Tab>
            )}
          </nav>
        </div>
      </header>
      {!online && (
        <p className="offline-banner" role="status">
          You're offline. Nothing can be saved until your connection is back.
        </p>
      )}
      {me.state === 'failed' && online && (
        <p className="problem banner">We can't connect right now. Please try again in a moment.</p>
      )}
      {/* Changing page (13 Nov night): the old page fades and lifts away, and the new one
          rises in (React's <ViewTransition>, styled as "page" in motion.css). The header
          stays put. The key makes each address a fresh page. */}
      <ViewTransition default="page">
        <main ref={page}>
          <div key={location.pathname} className={smoothPageChanges ? undefined : 'page-enter'}>
            <Outlet />
          </div>
        </main>
      </ViewTransition>
      <SiteFooter />
      {leaving && (
        <WelcomeSplash
          goodbye
          words="See you soon"
          sub="You're logged out"
          onDone={() => setLeaving(false)}
        />
      )}
    </>
  )
}

/**
 * One tab in the header. The white line under the tab you're on slides across
 * to the new tab when you change page (a shared <ViewTransition> name, 13 Nov night).
 */
function Tab({ to, end = false, shape, children }: { to: string; end?: boolean; shape: LineShape; children: ReactNode }) {
  return (
    <NavLink to={to} end={end}>
      {({ isActive }) => (
        <>
          <LineIcon shape={shape} className="tab-icon" />
          {children}
          {isActive ? (
            <ViewTransition name="tab-bar" share="tab-bar">
              <span className="tab-bar" aria-hidden="true" />
            </ViewTransition>
          ) : (
            <span className="tab-bar tab-bar-hover" aria-hidden="true" />
          )}
        </>
      )}
    </NavLink>
  )
}

/**
 * Why the login page is showing, when a login ran out on a page (UX review B8, 15 Nov):
 * it says so, and staff go back to the page they were on.
 */
function loggedOutState(ranOut: boolean | undefined, from?: string) {
  return ranOut ? { loggedOut: true, from } : undefined
}

/** Only a logged-in student sees what's inside. Anyone else is sent to the student login page. */
export function StudentOnly({ children }: { children: ReactNode }) {
  const { me } = useMe()
  if (me.state === 'loading') return <Loading label="Checking who's logged in" />
  if (me.state === 'failed') return null
  if (me.me?.kind !== 'student') return <Navigate to="/login" replace state={loggedOutState(me.ranOut)} />
  return children
}

/**
 * Only staff see what's inside. Anyone else is sent to the staff login page.
 *
 * This only decides what the page shows. The server checks every request on its
 * own, so changing the page in the browser gets nobody any further.
 */
export function StaffOnly({ coordinator = false, children }: { coordinator?: boolean; children: ReactNode }) {
  const { me } = useMe()
  const location = useLocation()
  if (me.state === 'loading') return <Loading label="Checking who's logged in" />
  if (me.state === 'failed') return null
  if (me.me?.kind !== 'staff') return <Navigate to="/staff/login" replace state={loggedOutState(me.ranOut, location.pathname)} />
  if (coordinator && me.me.role !== 'coordinator') {
    // A heading and a way back, not one bare line (UX review B12, 15 Nov).
    return (
      <div>
        <PageHeading>For coordinators only</PageHeading>
        <p className="problem">Only a coordinator can see this page. Ask a coordinator if you need something here.</p>
        <p>
          <Link className="button" to="/counter">
            Back to the counter
          </Link>
        </p>
      </div>
    )
  }
  return children
}
