import { useCallback, useEffect, useRef, useState } from 'react'
import { send, type HeldTime } from '../api.ts'

// Idle release (18 Nov, Prakash: "like bank apps"). A student holding a time who
// does nothing on the page (no tap, mouse, scroll or key) for 3 minutes loses it,
// so it opens for others. A warning comes first, with a countdown and "I'm still here".
//
// The server decides (backend/app/services/booking.py, still_here): a locked phone
// stops this page's timers, so only the server can be sure. The page tells it the
// student is still there, at most once a minute while they use it, saying how long
// ago they last did something. The server keeps the time until 3 minutes after that,
// never past the 10 minutes. With no word from the page, it lets go by itself.
//
// Only while a time is held (Prakash, 18 Nov): nothing like this after booking.

/** How often, at most, the page tells the server the student is still there. */
export const SAY_EVERY_MS = 60_000
/**
 * The warning, this many seconds before the time is let go. 20, not the 15 first asked
 * for: people must get at least 20 seconds to keep a time limit going (WCAG 2.2.1).
 */
export const WARN_SECONDS = 20
/** Said a little before the warning would show, so a tap just before it never shows it. */
const SAY_BEFORE_SECONDS = WARN_SECONDS + 5
/** A "still here" that didn't reach the server (Wi-Fi gone for a moment) is tried again this soon. */
const RETRY_MS = 5_000
/**
 * What counts as doing something. Scrolling shows up as the wheel, a touch, a key or
 * the mouse on the scroll bar. Not 'scroll' itself: the page scrolls by itself too
 * (a new step opens at the top), and that isn't the student.
 */
const ACTIVITY = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart'] as const

/** Where things stand, in Date.now() milliseconds. */
export type Moment = {
  now: number
  /** When the server lets go of the time, as far as the page knows. */
  letGoAt: number
  /** The end of the 10 minutes. The countdown bar handles that one. */
  minutesEndAt: number
  /** The student's last tap, scroll or key. */
  lastActive: number
  /** When the page last told the server, or first showed. */
  lastSaid: number
  /** The warning is showing: then only its button counts. */
  warning: boolean
  /** A "still here" is on its way to the server. */
  saying: boolean
}

export type Move = 'say still here' | 'warn' | 'let go' | 'wait'

/**
 * What the page does this second. Examples, with 3 minutes:
 * - tapped 10 s ago, last told the server 61 s ago: say still here;
 * - nothing since it last told the server, 20 s left: warn;
 * - nothing since, 0 s left: let go;
 * - let go at the end of the 10 minutes anyway: wait, the countdown bar ends it.
 */
export function nextMove(m: Moment): Move {
  if (m.saying) return 'wait'
  // Kept until the 10 minutes end however busy they are: nothing to say, or warn about.
  if (m.letGoAt >= m.minutesEndAt - 1000) return 'wait'
  const secondsLeft = (m.letGoAt - m.now) / 1000
  const activeSinceSaid = m.lastActive > m.lastSaid
  if (activeSinceSaid && !m.warning && (m.now - m.lastSaid >= SAY_EVERY_MS || secondsLeft <= SAY_BEFORE_SECONDS)) {
    return 'say still here'
  }
  if (secondsLeft <= 0) return 'let go'
  if (secondsLeft <= WARN_SECONDS) return 'warn'
  return 'wait'
}

/** "You were inactive for 3 minutes, so your time was released." */
export function awaySaying(idleMinutes: number): string {
  return `You were inactive for ${idleMinutes === 1 ? '1 minute' : `${idleMinutes} minutes`}, so your time was released.`
}

/**
 * Watches for the student doing something while a time is held, keeps the server
 * told, and lets the time go when they're away. Returns what the warning shows.
 *
 * paused: while Book is on its way, nothing is let go under it.
 * onGone: the time was let go (or can't be booked any more), with why.
 * onChanged: the server says something else changed, like booked on another phone.
 */
export function useIdleRelease({
  hold,
  idleMinutes,
  paused,
  onGone,
  onChanged,
  onLoggedOut,
}: {
  hold: HeldTime
  idleMinutes: number
  paused: boolean
  onGone: (message: string) => void
  onChanged: () => void
  onLoggedOut: () => void
}): { warning: boolean; secondsToLetGo: number; stillHere: () => void } {
  const [warning, setWarning] = useState(false)
  const [secondsToLetGo, setSecondsToLetGo] = useState(hold.seconds_until_let_go)
  // Refs, not state: they change on every mouse move, and nothing on screen shows them.
  const moment = useRef<Moment | null>(null)
  const alive = useRef(true)
  const pausedNow = useRef(paused)
  pausedNow.current = paused
  // The latest callbacks, so the timer below never has to restart for new ones.
  const told = useRef({ onGone, onChanged, onLoggedOut })
  told.current = { onGone, onChanged, onLoggedOut }

  const say = useCallback(async (secondsSinceActive: number) => {
    const m = moment.current
    if (!m || m.saying) return
    m.saying = true
    m.lastSaid = Date.now()
    const answer = await send<HeldTime>('/api/holds/still-here', { seconds_since_active: secondsSinceActive })
    m.saying = false
    if (!alive.current) return
    if (answer.ok) {
      m.letGoAt = Date.now() + answer.data.seconds_until_let_go * 1000
      return
    }
    if (answer.status === 0) {
      m.lastSaid = Date.now() - SAY_EVERY_MS + RETRY_MS // no connection: again in a few seconds
      return
    }
    if (answer.status === 401) return told.current.onLoggedOut()
    if (answer.status === 410) return told.current.onGone(answer.message)
    told.current.onChanged()
  }, [])

  // The first showing: from the server's count, so a phone with a wrong clock still counts right.
  useEffect(() => {
    alive.current = true
    const shownAt = Date.now()
    moment.current = {
      now: shownAt,
      letGoAt: shownAt + hold.seconds_until_let_go * 1000,
      minutesEndAt: shownAt + hold.seconds_left * 1000,
      lastActive: shownAt,
      lastSaid: shownAt,
      warning: false,
      saying: false,
    }
    const active = () => {
      const m = moment.current
      if (m && !m.warning) m.lastActive = Date.now()
    }
    for (const kind of ACTIVITY) window.addEventListener(kind, active, { capture: true, passive: true })

    let lettingGo = false
    const timer = window.setInterval(() => {
      const m = moment.current
      if (!m || lettingGo || pausedNow.current) return
      m.now = Date.now()
      const move = nextMove(m)
      if (move === 'say still here') {
        void say(Math.min(300, Math.max(0, Math.round((m.now - m.lastActive) / 1000))))
      } else if (move === 'warn') {
        m.warning = true
        setWarning(true)
        setSecondsToLetGo(Math.max(0, Math.ceil((m.letGoAt - m.now) / 1000)))
      } else if (move === 'let go') {
        // The server let go by itself already. Saying so too keeps the two the same,
        // even if this phone's clock ran fast, so "Keep" below starts a fresh hold.
        lettingGo = true
        setWarning(false)
        void send('/api/holds', {}, 'DELETE').then((answer) => {
          if (!alive.current) return
          if (!answer.ok && answer.status === 401) told.current.onLoggedOut()
          else told.current.onGone(awaySaying(idleMinutes))
        })
      }
    }, 1000)

    return () => {
      alive.current = false
      window.clearInterval(timer)
      for (const kind of ACTIVITY) window.removeEventListener(kind, active, { capture: true })
    }
    // Once per held time: ChooseFood is shown afresh (a new key) for each one.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const stillHere = useCallback(() => {
    const m = moment.current
    if (!m) return
    m.warning = false
    m.lastActive = Date.now()
    setWarning(false)
    void say(0)
  }, [say])

  return { warning, secondsToLetGo, stillHere }
}
