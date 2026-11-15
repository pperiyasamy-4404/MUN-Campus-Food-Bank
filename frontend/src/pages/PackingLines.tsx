import type { BagFood, BagSubstitute, PackingPlan } from '../api.ts'
import { showClock } from '../time.ts'
import { outcomeWords } from './packingTools.ts'

// Split out of PackBag.tsx (review M3, 15 Nov). Booked extras labelled since 15 Nov.

/**
 * Ticks a line as in the bag. It's a toggle, so a screen reader says "pressed"
 * once it's ticked, and tapping again unticks it.
 */
export function PickedButton({ name, picked, onPicked }: { name: string; picked: boolean; onPicked: (on: boolean) => void }) {
  return (
    <button
      type="button"
      className={picked ? undefined : 'secondary'}
      aria-pressed={picked}
      aria-label={`Picked: ${name}`}
      onClick={() => onPicked(!picked)}
    >
      {picked && <span aria-hidden="true">✓ </span>}
      Picked
    </button>
  )
}

export function FoodRow({
  line,
  missing,
  picked,
  toLook,
  onPicked,
  onStillOut,
  onChange,
}: {
  line: BagFood
  missing: number
  picked: boolean
  // Another volunteer marked it out of stock, and nobody has looked on this bag yet.
  toLook: boolean
  onPicked: (on: boolean) => void
  onStillOut: () => void
  onChange: (howMany: number) => void
}) {
  const onShelf = line.quantity - missing
  const allOut = missing === line.quantity
  const rowClass = allOut || (missing > 0 && !picked) ? 'pack-row pack-row-missing' : picked ? 'pack-row pack-row-use' : 'pack-row'
  return (
    <li className={rowClass}>
      <span className="pack-name">
        <strong>{line.variety}</strong>
        <span className="muted">{line.item}</span>
        {line.is_extra && <span className="tag">Extra</span>}
        {line.quantity > 1 && <span>× {line.quantity}</span>}
        {picked && !allOut && <span className="pack-state pack-state-use">In the bag</span>}
        {missing > 0 && (
          <span className="pack-state">
            {toLook
              ? 'Marked out of stock earlier'
              : allOut
                ? line.is_extra
                  ? 'Out of stock: the bag goes without it'
                  : 'Out of stock'
                : `${missing} out of stock`}
          </span>
        )}
      </span>
      {line.quantity === 1 ? (
        allOut ? (
          <span className="pack-buttons">
            {toLook && <StillOutButton name={line.variety} onStillOut={onStillOut} />}
            <button type="button" className="secondary" aria-label={`Found it: ${line.variety}`} onClick={() => onChange(0)}>
              Found it
            </button>
          </span>
        ) : (
          <span className="pack-buttons">
            <PickedButton name={line.variety} picked={picked} onPicked={onPicked} />
            {!picked && (
              <button
                type="button"
                className="secondary"
                aria-label={`Out of stock: ${line.variety}`}
                onClick={() => onChange(1)}
              >
                Out of stock
              </button>
            )}
          </span>
        )
      ) : (
        <span className="pack-buttons">
          <label className="on-shelf">
            On the shelf{' '}
            <select value={onShelf} onChange={(event) => onChange(line.quantity - Number(event.target.value))}>
              {Array.from({ length: line.quantity + 1 }, (_, n) => line.quantity - n).map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          {toLook && <StillOutButton name={line.variety} onStillOut={onStillOut} />}
          {onShelf > 0 && <PickedButton name={line.variety} picked={picked} onPicked={onPicked} />}
        </span>
      )}
      {line.ran_out_at && (
        <span className="hint pack-hint">
          {/* No full stop after the time: it ends in "a.m." or "p.m." already. */}
          A volunteer marked this out of stock at {showClock(line.ran_out_at)}{' '}
          {toLook
            ? line.quantity === 1
              ? 'Have a quick look on the shelf, then tap Still out of stock or Found it.'
              : 'Have a quick look on the shelf, then tap Still out of stock or choose how many are there.'
            : missing === 0
              ? 'You found it, so Packed takes this warning off every other bag too.'
              : line.quantity === 1
                ? 'If there is some, tap Found it.'
                : 'If there is some, choose how many are on the shelf.'}
        </span>
      )}
    </li>
  )
}

/** For food someone else marked out of stock: "I looked, and there's still none." */
export function StillOutButton({ name, onStillOut }: { name: string; onStillOut: () => void }) {
  return (
    <button type="button" className="secondary" aria-label={`Still out of stock: ${name}`} onClick={onStillOut}>
      Still out of stock
    </button>
  )
}

export function SubstituteRow({
  line,
  plan,
  picked,
  onPicked,
  onNone,
}: {
  line: BagSubstitute
  plan: PackingPlan | null
  picked: boolean
  onPicked: (on: boolean) => void
  onNone: (none: boolean) => void
}) {
  const planned = plan?.substitutes.find((substitute) => substitute.variety_id === line.variety_id)
  const outcome = planned?.outcome
  const goesIn = outcome === 'use'
  // Picked earlier, but the plan changed (say the booked food was found after all).
  const takeOut = picked && planned !== undefined && !goesIn
  const rowClass = takeOut || outcome === 'not_on_shelf' ? 'pack-row-missing' : goesIn ? 'pack-row-use' : undefined
  return (
    <li className={rowClass}>
      <span className="pack-name">
        <strong>{line.variety}</strong>
        <span className="muted">{line.item}</span>
        {takeOut ? (
          <span className="pack-state">Not needed now: take it out of the bag</span>
        ) : (
          planned && (
            <span className={goesIn ? 'pack-state pack-state-use' : 'pack-state pack-state-skip'}>
              {goesIn && picked ? `In the bag, for ${planned.replaces}` : outcomeWords(planned.outcome, line.item, planned.replaces)}
            </span>
          )
        )}
      </span>
      {goesIn && (
        <span className="pack-buttons">
          <PickedButton name={line.variety} picked={picked} onPicked={onPicked} />
          {!picked && (
            <button
              type="button"
              className="secondary"
              aria-label={`Out of stock: ${line.variety}`}
              onClick={() => onNone(true)}
            >
              Out of stock
            </button>
          )}
        </span>
      )}
      {takeOut && (
        <button type="button" className="secondary" onClick={() => onPicked(false)}>
          Taken out
        </button>
      )}
      {outcome === 'not_on_shelf' && (
        <button type="button" className="secondary" aria-label={`Found it: ${line.variety}`} onClick={() => onNone(false)}>
          Found it
        </button>
      )}
    </li>
  )
}
