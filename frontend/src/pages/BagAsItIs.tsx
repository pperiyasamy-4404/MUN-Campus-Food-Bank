import { useState } from 'react'
import { Link } from 'react-router'
import { send, type Bag } from '../api.ts'
import { Problem } from '../forms.tsx'
import { showClock } from '../time.ts'
import { NoteLines } from './StickyNote.tsx'

// Split out of PackBag.tsx (review M3, 15 Nov). Unchanged.

// ---------- packed already, or can't be packed yet ----------

export function BagAsItIs({
  bag,
  onUnpacked,
  onLoggedOut,
}: {
  bag: Bag
  onUnpacked: (bag: Bag) => void
  onLoggedOut: () => void
}) {
  const packed = bag.packed_at !== null
  return (
    <>
      {packed && bag.packed_at && (
        <p className="done-box" role="status">
          {/* No full stop: the time ends in "p.m." already. */}
          Packed by {bag.packed_by} at {showClock(bag.packed_at)}
        </p>
      )}
      {!packed && bag.why_not && <p className="notice">{bag.why_not}</p>}

      <section className="card">
        <h2 className="in-card">Food</h2>
        <ul className="pack-list">
          {bag.food.map((line) => (
            <li key={line.variety_id} className={line.missing > 0 ? 'pack-row pack-row-missing' : 'pack-row'}>
              <span className="pack-name">
                <strong>{line.variety}</strong>
                <span className="muted">{line.item}</span>
                {line.is_extra && <span className="tag">Extra</span>}
                {line.quantity > 1 && <span>× {line.quantity}</span>}
                {line.missing > 0 && (
                  <span className="pack-state">
                    {line.missing === line.quantity ? 'Out of stock' : `${line.missing} out of stock`}
                  </span>
                )}
              </span>
            </li>
          ))}
        </ul>
      </section>

      {bag.substitutes.length > 0 && (
        <section className="card">
          <h2 className="in-card">Substitutes</h2>
          <ol className="ranked">
            {bag.substitutes.map((line) => (
              <li key={line.variety_id} className={line.replaced ? 'pack-row-use' : undefined}>
                <span className="pack-name">
                  <strong>{line.variety}</strong>
                  <span className="muted">{line.item}</span>
                  {line.replaced && <span className="pack-state pack-state-use">Went in, for {line.replaced}</span>}
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}

      {packed && (
        <section className="card">
          <h2 className="in-card">The sticky note</h2>
          {bag.sticky_note.length === 0 ? <p>Nothing was swapped.</p> : <NoteLines lines={bag.sticky_note} />}
        </section>
      )}

      <p>
        <Link className="button" to="/packing">
          Back to the packing queue
        </Link>
      </p>

      {bag.can_unpack && <UndoPacked bag={bag} onUnpacked={onUnpacked} onLoggedOut={onLoggedOut} />}
    </>
  )
}

/** Packed the wrong bag? Undo it, until the bag is handed over (decided 7 Nov). Asks first. */
function UndoPacked({
  bag,
  onUnpacked,
  onLoggedOut,
}: {
  bag: Bag
  onUnpacked: (bag: Bag) => void
  onLoggedOut: () => void
}) {
  const [asking, setAsking] = useState(false)
  const [sending, setSending] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)

  async function undo() {
    setSending(true)
    const answer = await send<Bag>(`/api/packing/bags/${bag.id}/unpack`)
    setSending(false)
    if (answer.ok) return onUnpacked(answer.data)
    if (answer.status === 401) return onLoggedOut()
    setProblem(answer.message)
  }

  if (!asking) {
    return (
      <p className="after-form">
        Pressed Packed on the wrong bag?{' '}
        <button type="button" className="link-button" onClick={() => setAsking(true)}>
          Undo Packed
        </button>
      </p>
    )
  }
  return (
    <div className="card undo-box">
      <p>
        <strong>Undo Packed on bag {bag.code}?</strong> It goes back to the queue, to pack again. Its substitutes go
        back on the shelf. This is logged with your name.
      </p>
      <Problem message={problem} />
      <p className="actions">
        <button type="button" className="danger" onClick={undo} disabled={sending} aria-busy={sending}>
          {sending ? 'Undoing...' : 'Yes, undo Packed'}
        </button>
        <button type="button" className="link-button" onClick={() => setAsking(false)}>
          Cancel
        </button>
      </p>
    </div>
  )
}
