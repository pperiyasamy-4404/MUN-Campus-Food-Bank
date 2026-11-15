import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { send, type Answer, type Bag, type BagFood, type PackingPlan, type WhoIsPacking } from '../api.ts'
import { Problem } from '../forms.tsx'
import { DeskDone } from '../ui/DeskCard.tsx'
import { prefersLessMotion } from '../ui/hooks.ts'
import { useMe } from '../me.ts'
import { showClock, showDate } from '../time.ts'
import {
  foodKey,
  forgetProgress,
  foundAfterAll,
  keepProgress,
  lookedKey,
  needsALook,
  startingProgress,
  STATUS_WORDS,
  stillToTick,
  linesToTick,
  substituteKey,
  withMissing,
  withNotOnShelf,
  withPicked,
  type Findings,
  type Picked,
} from './packingTools.ts'
import { BagAsItIs } from './BagAsItIs.tsx'
import { FoodRow, SubstituteRow } from './PackingLines.tsx'
import { StickyNote } from './StickyNote.tsx'
import { PageHeading } from '../PageHeading.tsx'
import { Loading } from '../ui/Loading.tsx'
import { Progress } from '../ui/Progress.tsx'

// Packing one bag (U4-U8). The volunteer taps "Picked" as each thing goes in the
// bag, and "Out of stock" for anything that isn't there. After each Out of stock
// the server works out what goes in instead (the refill rule) and what to write on
// the sticky note. Nothing is saved until Packed, so a wrong tap is just tapped
// again. Packed waits until every line is Picked or Out of stock (decided 11 Nov).
// Food another volunteer marked out of stock opens marked, but needs one look:
// Still out of stock, or Found it (decided 12 Nov). Found it takes the warning
// off every other bag too, once this one is Packed (decided 12 Nov, later).
// Every tap is kept on this phone until Packed, so a reload doesn't lose them.

type Load = { state: 'loading' } | { state: 'failed'; message: string } | { state: 'ready'; bag: Bag }

export function PackBag() {
  const { bookingId } = useParams()
  const { forget } = useMe()
  const [load, setLoad] = useState<Load>({ state: 'loading' })
  const [version, setVersion] = useState(0)
  // Something to tell the volunteer after the bag changes, like "Packed is undone."
  const [notice, setNotice] = useState<string | null>(null)
  // Just packed: the tick and "Bag K3P packed", like after a hand-over (15 Nov, Prakash).
  const [justPacked, setJustPacked] = useState(false)
  const askAgain = useCallback(() => setVersion((old) => old + 1), [])

  useEffect(() => {
    let stillWanted = true
    fetch(`/api/packing/bags/${bookingId}`)
      .then(async (response) => {
        if (response.status === 401) return stillWanted && forget()
        if (response.status === 404) throw new Error("There's no bag with that number.")
        if (!response.ok) throw new Error('Could not get the bag. Is the server running?')
        const bag = (await response.json()) as Bag
        if (stillWanted) setLoad({ state: 'ready', bag })
      })
      .catch((error: Error) => {
        if (stillWanted) setLoad({ state: 'failed', message: error.message })
      })
    return () => {
      stillWanted = false
    }
  }, [bookingId, version, forget])

  if (load.state === 'loading') return <Loading shape="rows" />
  if (load.state === 'failed') {
    return (
      <div>
        <BackToQueue />
        <p className="problem">{load.message}</p>
      </div>
    )
  }

  const { bag } = load
  return (
    <div>
      <BackToQueue />
      <PageHeading>
        Bag <span className="bag-code">{bag.code}</span>
      </PageHeading>
      <p className="lead">
        Pickup {showDate(bag.pickup_date)} at {showClock(bag.starts_at)} · {STATUS_WORDS[bag.status] ?? bag.status}
      </p>
      {notice && <p className="notice">{notice}</p>}
      {justPacked && bag.status === 'packed' && (
        <div className="packed-done">
          <DeskDone title={`Bag ${bag.code} packed`}>
            <p>Put it with the bags for {showClock(bag.starts_at)}, with its sticky note if it has one.</p>
            <div className="desk-actions">
              <Link className="button" to="/packing">
                Next bag
              </Link>
            </div>
          </DeskDone>
        </div>
      )}
      {bag.status === 'booked' && bag.can_pack ? (
        <SomeoneElseFirst key={bag.id} bag={bag} onChanged={askAgain} onLoggedOut={forget}>
          <Packer
            key={bag.id}
            bag={bag}
            onPacked={(packed) => {
              setNotice(null)
              setJustPacked(true)
              setLoad({ state: 'ready', bag: packed })
              // The Packed button was at the bottom: the tick is at the top.
              window.scrollTo({ top: 0, behavior: prefersLessMotion() ? 'auto' : 'smooth' })
            }}
            onChanged={askAgain}
            onLoggedOut={forget}
          />
        </SomeoneElseFirst>
      ) : (
        <BagAsItIs
          bag={bag}
          onUnpacked={(unpacked) => {
            setNotice(
              'Packed is undone. Take the substitutes out and put them back on the shelf, and throw away the ' +
                'sticky note. The bag is back in the queue, to pack again.',
            )
            setJustPacked(false)
            setLoad({ state: 'ready', bag: unpacked })
            // The message is at the top, and the Undo button was at the bottom.
            window.scrollTo(0, 0)
          }}
          onLoggedOut={forget}
        />
      )}
    </div>
  )
}

function BackToQueue() {
  return (
    <p className="back">
      <Link to="/packing">← Packing queue</Link>
    </p>
  )
}

// ---------- who is packing it (decided 12 Nov) ----------

type Start = { state: 'asking' } | { state: 'yours' } | { state: 'someone else'; who: WhoIsPacking }

/**
 * Tells the server this volunteer is packing the bag, so the queue says
 * "Sam is packing". If someone else opened it first, it warns before showing
 * the packing page, so nobody fills a second bag for the same booking.
 */
function SomeoneElseFirst({
  bag,
  onChanged,
  onLoggedOut,
  children,
}: {
  bag: Bag
  onChanged: () => void
  onLoggedOut: () => void
  children: ReactNode
}) {
  const [start, setStart] = useState<Start>({ state: 'asking' })
  const [problem, setProblem] = useState<string | null>(null)

  function answered(answer: Answer<WhoIsPacking>) {
    if (answer.ok) {
      return setStart(answer.data.yours ? { state: 'yours' } : { state: 'someone else', who: answer.data })
    }
    if (answer.status === 401) return onLoggedOut()
    // 409: packed already, by someone else. Show the bag as it is now.
    if (answer.status === 409) return onChanged()
    setProblem(answer.message)
  }

  // Once, when the bag opens.
  useEffect(() => {
    let stillWanted = true
    send<WhoIsPacking>(`/api/packing/bags/${bag.id}/start`, { anyway: false }).then((answer) => {
      if (!stillWanted) return
      // The same as answered() below, written out: an effect may only use what it lists.
      if (answer.ok) {
        return setStart(answer.data.yours ? { state: 'yours' } : { state: 'someone else', who: answer.data })
      }
      if (answer.status === 401) return onLoggedOut()
      if (answer.status === 409) return onChanged()
      setProblem(answer.message)
    })
    return () => {
      stillWanted = false
    }
  }, [bag.id, onChanged, onLoggedOut])

  async function packAnyway() {
    answered(await send<WhoIsPacking>(`/api/packing/bags/${bag.id}/start`, { anyway: true }))
  }

  if (problem) return <p className="problem">{problem}</p>
  if (start.state === 'asking') return <Loading shape="rows" />
  if (start.state === 'yours') return <>{children}</>
  const { who } = start
  return (
    <section className="undo-box card" role="alert">
      <h2 className="in-card">{who.by} is packing this bag</h2>
      <p>
        {/* No full stop after the time: it ends in "p.m." already. */}
        {who.by} opened it at {showClock(who.since)} Check with {who.by} before you pack it, so the student doesn't
        get two bags' worth of food.
      </p>
      <p className="actions">
        <button type="button" className="danger" onClick={() => void packAnyway()}>
          Pack it anyway
        </button>
        <Link to="/packing">Back to the queue</Link>
      </p>
    </section>
  )
}

// ---------- packing it ----------

function Packer({
  bag,
  onPacked,
  onChanged,
  onLoggedOut,
}: {
  bag: Bag
  onPacked: (bag: Bag) => void
  onChanged: () => void
  onLoggedOut: () => void
}) {
  // The taps kept on this phone if the page reloaded, or a fresh start.
  const [start] = useState(() => startingProgress(bag))
  const [findings, setFindings] = useState<Findings>(start.findings)
  // What's in the bag so far. Not sent to the server, so ticking asks for no new plan.
  const [picked, setPicked] = useState<Picked>(start.picked)
  // The server's plan, and which findings it was worked out for.
  const [plan, setPlan] = useState<{ for: Findings; plan: PackingPlan } | null>(null)
  const [planVersion, setPlanVersion] = useState(0)
  const [problem, setProblem] = useState<string | null>(null)
  const [sending, setSending] = useState(false)

  // Each change asks the server what goes in instead. If the volunteer taps
  // quickly, only the answer for the latest findings is kept.
  useEffect(() => {
    let stillWanted = true
    send<PackingPlan>(`/api/packing/bags/${bag.id}/plan`, findings).then((answer) => {
      if (!stillWanted) return
      if (answer.ok) return setPlan({ for: findings, plan: answer.data })
      if (answer.status === 401) return onLoggedOut()
      setProblem(answer.message)
      // 409: someone else packed this bag. Show it as it is now.
      if (answer.status === 409) onChanged()
    })
    return () => {
      stillWanted = false
    }
  }, [bag.id, findings, planVersion, onLoggedOut, onChanged])

  // Every tap is kept on this phone until Packed, so a reload doesn't lose it.
  useEffect(() => keepProgress(bag.id, findings, picked), [bag.id, findings, picked])

  // Packed only goes with a plan worked out for exactly what's on screen.
  const current = plan !== null && plan.for === findings ? plan.plan : null

  const toTick = current === null ? null : stillToTick(bag, findings, current, picked)

  // A line that changes between Picked and Out of stock is unticked: whatever
  // the volunteer finds next, they tap again.
  function change(next: Findings, untick: string) {
    setProblem(null)
    setFindings(next)
    setPicked((old) => withPicked(old, untick, false))
  }

  /** A change to a booked food line. Any change means the volunteer has looked at the shelf. */
  function changeFood(next: Findings, varietyId: number) {
    change(next, foodKey(varietyId))
    setPicked((old) => withPicked(old, lookedKey(varietyId), true))
  }

  function tick(key: string, on: boolean) {
    setProblem(null)
    setPicked((old) => withPicked(old, key, on))
  }

  async function packed() {
    if (current === null) return
    setSending(true)
    const answer = await send<Bag>(`/api/packing/bags/${bag.id}/packed`, {
      ...findings,
      uses: current.uses,
      found: foundAfterAll(bag, findings),
    })
    setSending(false)
    if (answer.ok) {
      forgetProgress(bag.id)
      return onPacked(answer.data)
    }
    if (answer.status === 401) return onLoggedOut()
    setProblem(answer.message)
    // 409: the plan changed (another bag took the last of a substitute), or someone else
    // packed this bag. Ask again: the new plan says what to put in now, or the bag shows as packed.
    if (answer.status === 409) {
      setPlanVersion((old) => old + 1)
      onChanged()
    }
  }

  const howManyMissing = (line: BagFood) =>
    findings.missing.find((missing) => missing.variety_id === line.variety_id)?.how_many ?? 0

  return (
    <>
      <section className="card">
        <h2 className="in-card">1. Put in the food</h2>
        <p className="muted">Tap "Picked" as each thing goes in the bag, or "Out of stock" if it isn't there.</p>
        <ul className="pack-list">
          {bag.food.map((line) => (
            <FoodRow
              key={line.variety_id}
              line={line}
              missing={howManyMissing(line)}
              picked={picked.has(foodKey(line.variety_id))}
              toLook={needsALook(line, findings, picked)}
              onPicked={(on) => tick(foodKey(line.variety_id), on)}
              onStillOut={() => tick(lookedKey(line.variety_id), true)}
              onChange={(howMany) => changeFood(withMissing(findings, line.variety_id, howMany), line.variety_id)}
            />
          ))}
        </ul>
      </section>

      <section className="card">
        <h2 className="in-card">2. Substitutes, best first</h2>
        {bag.substitutes.length === 0 ? (
          <p className="muted">The student didn't list any.</p>
        ) : (
          <ol className="ranked">
            {bag.substitutes.map((line) => (
              <SubstituteRow
                key={line.variety_id}
                line={line}
                plan={current}
                picked={picked.has(substituteKey(line.variety_id))}
                onPicked={(on) => tick(substituteKey(line.variety_id), on)}
                onNone={(none) =>
                  change(withNotOnShelf(findings, line.variety_id, none), substituteKey(line.variety_id))
                }
              />
            ))}
          </ol>
        )}
      </section>

      <section className="card">
        <h2 className="in-card">3. The sticky note</h2>
        <StickyNote plan={current} />
      </section>

      {/* Slim since 15 Nov (Prakash: the old three-line bar hid the food lines): a thin
          line that fills up, then one row with the counts and Packed, like the Book bar. */}
      <div className="book-bar pack-bar">
        <Problem message={problem} />
        {current && toTick !== null && (
          <Progress
            done={linesToTick(bag, current, picked) - toTick}
            total={linesToTick(bag, current, picked)}
            words={`${linesToTick(bag, current, picked) - toTick} of ${linesToTick(bag, current, picked)} lines ticked`}
          />
        )}
        <div className="book-row">
          {current && (
            <span className="pack-bar-words">
              <strong>
                {current.in_bag} of {current.booked} in the bag
              </strong>
              {toTick !== null && toTick > 0 && (
                <span className="pack-bar-left"> · {toTick === 1 ? '1 line' : `${toTick} lines`} to tick</span>
              )}
            </span>
          )}
          <button type="button" onClick={packed} disabled={current === null || toTick !== 0 || sending} aria-busy={sending}>
            {sending ? 'Saving...' : 'Packed'}
          </button>
        </div>
      </div>
    </>
  )
}
