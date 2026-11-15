import type { PackingPlan } from '../api.ts'

// Split out of PackBag.tsx (review M3, 15 Nov). Unchanged.

export function StickyNote({ plan }: { plan: PackingPlan | null }) {
  if (plan === null) return <p className="muted">Working it out...</p>
  if (plan.sticky_note.length === 0) return <p>Nothing was swapped, so the bag needs no note.</p>
  const short = plan.booked - plan.in_bag
  return (
    <>
      <p>Write this on a sticky note and put it on the bag:</p>
      <NoteLines lines={plan.sticky_note} />
      {short > 0 && (
        <p className="notice">
          The substitutes ran out too, so the bag is {short} short. At pickup, the student chooses{' '}
          {short === 1 ? 'something' : `${short} things`} from the shelf instead.
        </p>
      )}
    </>
  )
}

export function NoteLines({ lines }: { lines: string[] }) {
  return (
    <div className="sticky-note">
      {lines.map((line, n) => (
        <p key={n}>{line}</p>
      ))}
    </div>
  )
}
