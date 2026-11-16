import { useId, useState, type ReactNode } from 'react'
import { NavLink } from 'react-router'
import type { ShelfFood } from '../api.ts'
import { FoodPhoto, StockNote } from '../FoodCards.tsx'
import { byItem, shelfMatching, total, whyNotMore, type Chosen } from './counterTools.ts'

// Pieces the counter pages share.

/** The things done at the counter. */
export function CounterNav() {
  return (
    <nav className="sub-nav" aria-label="Counter">
      <NavLink to="/counter" end>
        Hand over a bag
      </NavLink>
      <NavLink to="/counter/fix">Fix a pickup</NavLink>
    </nav>
  )
}

/**
 * Food taken from the shelf: a walk-in's food (W1), or a student's choice for a
 * gap in their bag (U6). Only food nobody booked is listed, with how many are left.
 */
export function ShelfPicker({
  lines,
  chosen,
  onChange,
  room,
  maxPerItem,
  alreadyByItem = {},
}: {
  lines: ShelfFood[]
  chosen: Chosen
  onChange: (chosen: Chosen) => void
  room: number
  maxPerItem: number
  // What they have already of each item, by item id: a bag's contents.
  alreadyByItem?: Record<number, number>
}) {
  function change(line: ShelfFood, by: number) {
    onChange({ ...chosen, [line.variety_id]: Math.max(0, (chosen[line.variety_id] ?? 0) + by) })
  }

  if (lines.length === 0) return <p className="muted">Nothing is left on the shelf that nobody booked.</p>
  return (
    <ShelfList
      lines={lines}
      chosen={chosen}
      count={
        <>
          {total(chosen)} of {room} chosen
        </>
      }
      action={(line) => {
        const count = chosen[line.variety_id] ?? 0
        const whyNot = whyNotMore(line, chosen, lines, room, maxPerItem, alreadyByItem[line.item_id] ?? 0)
        if (count === 0 && whyNot !== null) return <span className="why-not">{whyNot}</span>
        return (
          <span className="choose-controls">
            {count > 0 && (
              <>
                <button type="button" className="secondary" onClick={() => change(line, -1)}>
                  −<span className="visually-hidden"> one {line.variety}</span>
                </button>
                <span className="count">{count}</span>
              </>
            )}
            <button
              type="button"
              className={count === 0 ? 'add-button' : 'secondary'}
              onClick={() => change(line, 1)}
              disabled={whyNot !== null}
            >
              {count === 0 ? 'Add' : '+'}
              <span className="visually-hidden"> {line.variety}</span>
            </button>
          </span>
        )
      }}
    />
  )
}

/**
 * The shelf as a short list, not photo cards (UX review, 15 Nov): a small photo, the
 * food, and one line per variety, with a search box on top. The list scrolls inside
 * its own box, so the card box and Hand over (or Record) stay a short way below,
 * where a volunteer with a queue can find them. Before, 31 big cards pushed them
 * 2,400 pixels down on a laptop and 8,400 on a phone.
 */
function ShelfList({
  lines,
  chosen,
  count,
  action,
}: {
  lines: ShelfFood[]
  // How many of each variety is chosen, to mark the chosen food.
  chosen: Record<number, number>
  count?: ReactNode
  action: (line: ShelfFood) => ReactNode
}) {
  const [search, setSearch] = useState('')
  const searchId = useId()
  const shown = shelfMatching(lines, search, chosen)
  return (
    <div className="shelf">
      <div className="shelf-tools">
        <label className="visually-hidden" htmlFor={searchId}>
          Find food on the shelf
        </label>
        <input
          id={searchId}
          type="search"
          placeholder="Find food, like beans"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          autoComplete="off"
        />
        {count && (
          <p className="shelf-count" role="status">
            {count}
          </p>
        )}
      </div>
      {shown.length === 0 ? (
        <p className="muted shelf-none">Nothing on the shelf matches “{search.trim()}”.</p>
      ) : (
        <ul className="shelf-list">
          {byItem(shown).map((group) => {
            const ofItem = group.lines.reduce((sum, line) => sum + (chosen[line.variety_id] ?? 0), 0)
            return (
              <li key={group.itemId} className={ofItem > 0 ? 'shelf-item shelf-item-chosen' : 'shelf-item'}>
                <FoodPhoto url={group.lines[0].photo_url} name="" />
                <div className="shelf-item-body">
                  <strong className="shelf-item-name">{group.item}</strong>
                  <ul className="shelf-varieties">
                    {group.lines.map((line) => (
                      <li key={line.variety_id} className="shelf-variety">
                        <span className="shelf-variety-about">
                          <span>{line.variety}</span>
                          <span className="food-row-note">
                            <StockNote stock={line.stock} fewLeft={line.few_left} />
                          </span>
                        </span>
                        {action(line)}
                      </li>
                    ))}
                  </ul>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}

/** Extras the student asks for: one of each extra item, like one bread (E3). Tap again to take it off. */
export function ExtrasPicker({
  lines,
  chosen,
  onChange,
}: {
  lines: ShelfFood[]
  chosen: Record<number, number>
  onChange: (chosen: Record<number, number>) => void
}) {
  if (lines.length === 0) return <p className="muted">No extras today.</p>
  // By variety, to mark what's chosen: chosen holds one variety per item.
  const byVariety = Object.fromEntries(Object.values(chosen).map((varietyId) => [varietyId, 1]))
  return (
    <ShelfList
      lines={lines}
      chosen={byVariety}
      action={(line) => {
        const picked = chosen[line.item_id] === line.variety_id
        return (
          <button
            type="button"
            className={picked ? 'chosen-button' : 'add-button'}
            aria-pressed={picked}
            onClick={() => {
              const next = { ...chosen }
              if (picked) delete next[line.item_id]
              else next[line.item_id] = line.variety_id
              onChange(next)
            }}
          >
            {picked ? '✓ Added' : 'Add'}
            <span className="visually-hidden"> {line.variety}</span>
          </button>
        )
      }}
    />
  )
}
