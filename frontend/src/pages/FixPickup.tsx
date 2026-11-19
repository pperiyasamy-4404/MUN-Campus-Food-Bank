import { useState } from 'react'
import { send, type FixBag } from '../api.ts'
import { Problem } from '../forms.tsx'
import { useMe } from '../me.ts'
import { showClock, showDate, showDayAndClock } from '../time.ts'
import { CounterNav } from './CounterParts.tsx'
import { useFixPage } from './counterTools.ts'
import { PageHeading } from '../PageHeading.tsx'
import { Loading } from '../ui/Loading.tsx'

// Fixing a pickup marked wrong, once the day is over (B6). A bag handed over
// without pressing Hand over is a no-show at 6 pm: mark it picked up. A bag
// marked picked up that the student never took: mark it a no-show. Every fix
// is logged with who made it.
// Since 18 Nov a no-show counts toward pausing online booking, and a coordinator
// can excuse one for a good reason, like being sick.

export function FixPickup() {
  const { me, forget } = useMe()
  const coordinator = me.state === 'ready' && me.me?.kind === 'staff' && me.me.role === 'coordinator'
  const [day, setDay] = useState<string | null>(null)
  const [version, setVersion] = useState(0)
  const load = useFixPage(day, version, forget)
  // What to tell the volunteer after a fix, like "Bag K3P is now picked up."
  const [said, setSaid] = useState<string | null>(null)

  if (load.state === 'loading') return <Loading shape="rows" />
  if (load.state === 'failed') return <p className="problem">Could not get the pickups. Is the server running?</p>
  const { page } = load

  function fixed(bag: FixBag) {
    const now = `Bag ${bag.code} is now ${bag.status === 'picked_up' ? 'picked up' : 'a no-show'}.`
    // A later booking, now too soon after this pickup, was cancelled (decided 12 Nov).
    setSaid(bag.cancelled ? `${now} ${bag.cancelled}` : now)
    setVersion((old) => old + 1)
  }

  return (
    <div>
      <CounterNav />
      <PageHeading>Fix a pickup</PageHeading>
      <p className="lead">
        For a mistake found after the day is over: a bag handed over without pressing Hand over, or one marked picked up
        that the student never took. Every fix is logged with your name.
      </p>
      {page.fix_before && (
        <p className="notice">
          Fix mistakes before {showDayAndClock(page.fix_before)}, when booking opens for the next pickup day. Then the
          stock count and the pickup gap are right in time.
        </p>
      )}
      {said && (
        <div className="done-box" role="status">
          {said}
        </div>
      )}

      {page.day === null ? (
        <p className="muted">Nothing to fix yet: pickups can be fixed once their day is over, at 6 pm.</p>
      ) : (
        <>
          {page.days.length > 1 && (
            <div className="field narrow">
              <label>
                Pickup day
                <select
                  value={page.day}
                  onChange={(event) => {
                    setSaid(null)
                    setDay(event.target.value)
                  }}
                >
                  {page.days.map((date) => (
                    <option key={date} value={date}>
                      {showDate(date)}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          )}
          <section className="card">
            <h2 className="in-card">{showDate(page.day)}</h2>
            <ul className="pack-list">
              {page.bags.map((bag) => (
                <FixRow
                  key={bag.id}
                  bag={bag}
                  coordinator={coordinator}
                  onFixed={fixed}
                  onExcused={(bag) => {
                    setSaid(
                      bag.missed === 'excused'
                        ? `Bag ${bag.code}'s no-show is excused: it doesn't count toward pausing online booking.`
                        : `Bag ${bag.code}'s no-show counts again.`,
                    )
                    setVersion((old) => old + 1)
                  }}
                  onLoggedOut={forget}
                />
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  )
}

function FixRow({
  bag,
  coordinator,
  onFixed,
  onExcused,
  onLoggedOut,
}: {
  bag: FixBag
  coordinator: boolean
  onFixed: (bag: FixBag) => void
  onExcused: (bag: FixBag) => void
  onLoggedOut: () => void
}) {
  const [asking, setAsking] = useState(false)
  const [sending, setSending] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const toPickedUp = bag.status === 'no_show'

  async function fix() {
    setProblem(null)
    setSending(true)
    const answer = await send<FixBag>(`/api/fixes/${bag.id}/${toPickedUp ? 'picked-up' : 'no-show'}`)
    setSending(false)
    if (answer.ok) {
      // The row stays when the list comes back, so close the question here.
      setAsking(false)
      return onFixed(answer.data)
    }
    if (answer.status === 401) return onLoggedOut()
    setProblem(answer.message)
  }

  return (
    <li className="pack-row">
      <span className="pack-name">
        <span className="bag-code">{bag.code}</span>
        <span className="muted">{showClock(bag.starts_at)}</span>
        {bag.status === 'picked_up' ? (
          <span>
            {/* A fix made on a later day is when the fix was made, not when the student came
                (UX review B7, 15 Nov). Both times are St. John's time, so the first 10
                characters are the date there. */}
            {bag.picked_up_at && bag.picked_up_at.slice(0, 10) !== bag.starts_at.slice(0, 10)
              ? `Fixed to picked up${bag.picked_up_by ? ` by ${bag.picked_up_by}` : ''}, ${showDayAndClock(bag.picked_up_at)}`
              : `Picked up${bag.picked_up_at ? ` at ${showClock(bag.picked_up_at)}` : ''}${bag.picked_up_by ? ` by ${bag.picked_up_by}` : ''}`}
          </span>
        ) : (
          <span className="pack-state">No-show</span>
        )}
      </span>
      {bag.why_not ? (
        <span className="muted">{bag.why_not}</span>
      ) : asking ? (
        <div className="card undo-box">
          {toPickedUp ? (
            <p>
              <strong>Mark bag {bag.code} picked up?</strong> Its food comes off the stock count again, and the pickup
              gap counts from this pickup day. This is logged with your name.
            </p>
          ) : (
            <p>
              <strong>Mark bag {bag.code} a no-show?</strong> Its food, and anything given with it at the counter, goes
              back on the stock count. This is logged with your name.
            </p>
          )}
          <Problem message={problem} />
          <p className="actions">
            <button type="button" className="danger" onClick={fix} disabled={sending} aria-busy={sending}>
              {sending ? 'Saving...' : toPickedUp ? 'Yes, they took it' : "Yes, they didn't take it"}
            </button>
            <button type="button" className="link-button" onClick={() => setAsking(false)}>
              Cancel
            </button>
          </p>
        </div>
      ) : (
        <button type="button" className="link-button" onClick={() => setAsking(true)}>
          {toPickedUp ? 'They did take it' : "They didn't take it"}
        </button>
      )}
      {bag.missed && <MissedLine bag={bag} coordinator={coordinator} onExcused={onExcused} onLoggedOut={onLoggedOut} />}
      {/* L14: fixed to picked up after the day, so Link2Feed hasn't heard yet. */}
      {bag.status === 'picked_up' && bag.link2feed === 'waiting' && (
        <p className="muted link2feed-waiting">
          Not in Link2Feed yet: it's saved there, with this date, the next time they type their MCP.
        </p>
      )}
    </li>
  )
}

const MISSED_WORDS = {
  counts: 'Counts toward pausing their online booking.',
  excused: "Excused: doesn't count toward pausing their online booking.",
  forgiven: "Doesn't count: their online booking was turned back on at the counter.",
}

/**
 * Whether a no-show counts toward pausing online booking (18 Nov), and for a
 * coordinator, Excuse (for a good reason, like being sick) or Count it again.
 */
function MissedLine({
  bag,
  coordinator,
  onExcused,
  onLoggedOut,
}: {
  bag: FixBag
  coordinator: boolean
  onExcused: (bag: FixBag) => void
  onLoggedOut: () => void
}) {
  const [asking, setAsking] = useState(false)
  const [sending, setSending] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  if (!bag.missed) return null

  async function excuse(excused: boolean) {
    setProblem(null)
    setSending(true)
    const answer = await send<FixBag>(`/api/fixes/${bag.id}/excuse`, { excused })
    setSending(false)
    if (answer.ok) {
      setAsking(false)
      return onExcused(answer.data)
    }
    if (answer.status === 401) return onLoggedOut()
    setProblem(answer.message)
  }

  return (
    <div className="fix-missed">
      <span className="muted">{MISSED_WORDS[bag.missed]}</span>
      {coordinator && bag.missed === 'counts' && !asking && (
        <button type="button" className="link-button" onClick={() => setAsking(true)}>
          Excuse it
        </button>
      )}
      {coordinator && bag.missed === 'excused' && (
        <button type="button" className="link-button" onClick={() => excuse(false)} disabled={sending}>
          Count it again
        </button>
      )}
      {asking && (
        <div className="card undo-box">
          <p>
            <strong>Excuse bag {bag.code}'s no-show?</strong> For a good reason, like being sick. It stays a no-show in
            the weekly totals, but won't count toward pausing their online booking. This is logged with your name.
          </p>
          <Problem message={problem} />
          <p className="actions">
            <button type="button" onClick={() => excuse(true)} disabled={sending} aria-busy={sending}>
              {sending ? 'Saving...' : 'Yes, excuse it'}
            </button>
            <button type="button" className="link-button" onClick={() => setAsking(false)}>
              Cancel
            </button>
          </p>
        </div>
      )}
      {!asking && <Problem message={problem} />}
    </div>
  )
}
