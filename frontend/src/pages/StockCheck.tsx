import { useId, useState, type FormEvent } from 'react'
import type { StockCategory, StockPage, StockVariety } from '../api.ts'
import { showDate, showDayAndClock } from '../time.ts'
import { change, needsCounting, pickFood, type StockTools } from './stockTools.ts'

// The Stock page's "Check the shelf" tab (15 Nov): the check before booking opens (I8).
// Category headings (Breakfast, Canned...), and under each one box per food (Cereal,
// Jam...), each with only its own varieties: what it is, its stock now, when it was last checked, and four buttons. Nothing else: names, photos and tags are on the Food list tab.

export function CheckShelf({
  page,
  tools,
  search,
  onClearSearch,
}: {
  page: StockPage
  tools: StockTools
  search: string
  onClearSearch: () => void
}) {
  const [onlyToCheck, setOnlyToCheck] = useState(false)
  const picking = { search, withHidden: false, onlyToCheck, lastPickupEndedAt: page.last_pickup_ended_at }
  const food = pickFood(page.categories, { ...picking, isExtra: false })
  const extras = pickFood(page.categories, { ...picking, isExtra: true })
  const toCheck = page.categories
    .flatMap((category) => category.items.flatMap((item) => item.varieties))
    .filter((variety) => needsCounting(variety, page.last_pickup_ended_at)).length

  return (
    <>
      <div className={toCheck > 0 ? 'notice stock-notice' : 'notice stock-notice stock-notice-done'}>
        <div>
          <p>
            <strong>{whenBookingOpens(page)}</strong>
          </p>
          <p>
            {toCheck === 0
              ? 'Everything is up to date.'
              : `${toCheck} ${toCheck === 1 ? 'food needs' : 'foods need'} checking: ${toCheck === 1 ? 'it was' : 'they were'} marked out of stock while packing, or counted before the last pickup.`}
          </p>
        </div>
        {(toCheck > 0 || onlyToCheck) && (
          <button type="button" className="secondary" aria-pressed={onlyToCheck} onClick={() => setOnlyToCheck(!onlyToCheck)}>
            {onlyToCheck ? 'Show all food' : 'Show only these'}
          </button>
        )}
      </div>

      {food.length + extras.length === 0 && search.trim() !== '' ? (
        <NoFoodMatches search={search} onClear={onClearSearch} />
      ) : (
        <>
          <CheckSection title="Food to book" categories={food} page={page} tools={tools} />
          <CheckSection title="Extras" categories={extras} page={page} tools={tools} />
        </>
      )}
    </>
  )
}

/**
 * One line when a search finds nothing, with a way back (UX review, 15 Nov: each
 * section said "Nothing here." on its own, so it said it twice).
 */
export function NoFoodMatches({ search, onClear }: { search: string; onClear: () => void }) {
  return (
    <div className="no-match" role="status">
      <p>No food matches “{search.trim()}”.</p>
      <button type="button" className="secondary" onClick={onClear}>
        Clear the search
      </button>
    </div>
  )
}

function whenBookingOpens(page: StockPage): string {
  const next = page.next_booking
  if (next === null) return 'No pickup days are coming up.'
  const day = showDate(next.pickup_date)
  if (next.booking_status === 'open') return `Booking for ${day} is open until ${showDayAndClock(next.booking_closes_at)}`
  // The time comes last: it ends in "p.m." already, so no full stop is added.
  return `Check the shelf before booking for ${day} opens, ${showDayAndClock(next.booking_opens_at)}`
}

function CheckSection({
  title,
  categories,
  page,
  tools,
}: {
  title: string
  categories: StockCategory[]
  page: StockPage
  tools: StockTools
}) {
  // A section with nothing in it is left out; when nothing at all matches a search,
  // the page says so once (NoFoodMatches).
  if (categories.length === 0) return null
  // Each category (Breakfast, Canned, Cooking...), and in it one box per food, with
  // only that food's varieties: all the cereals together, all the canned food together (15 Nov, Prakash).
  return (
    <section className="check-section">
      <h2>{title}</h2>
      {categories.map((category) => (
        <div className="check-category" key={category.id}>
          <h3 className="check-category-title">{category.name}</h3>
          {category.items.map((item) => (
            <article className="card check-box" key={item.id} aria-label={item.name}>
              <header className="card-header">
                <h4>{item.name}</h4>
                <span className="check-box-count">
                  {item.varieties.length} {item.varieties.length === 1 ? 'variety' : 'varieties'}
                </span>
              </header>
              <ul className="check-list">
                {item.varieties.map((variety) => (
                  <CheckRow
                    key={variety.id}
                    variety={variety}
                    tools={tools}
                    toCheck={needsCounting(variety, page.last_pickup_ended_at)}
                  />
                ))}
              </ul>
            </article>
          ))}
        </div>
      ))}
    </section>
  )
}

/** What the server says after a count. */
type Counted = { variety: StockVariety; short_by: number; being_packed_by: string[] }

/**
 * Someone has a bag with this food open while it was counted. Picked ticks stay
 * on their phone, so some may be in their bag, not on the shelf: the number
 * comes out a little low (on the safe side).
 */
function packingNow(counted: Counted): string {
  const who = counted.being_packed_by
  if (who.length === 0) return ''
  const names = who.length === 1 ? who[0] : `${who.slice(0, -1).join(', ')} and ${who[who.length - 1]}`
  const bags = who.length === 1 ? 'a bag' : 'bags'
  const presses = who.length === 1 ? 'presses' : 'press'
  return (
    ` ${names} ${who.length === 1 ? 'is' : 'are'} packing ${bags} with this right now, so some may be in ` +
    `${who.length === 1 ? 'that bag' : 'those bags'}, not on the shelf. Count again after ${names} ${presses} Packed.`
  )
}

function shortWords(short: number): string {
  if (short === 0) return ''
  return ` ${short} booked ${short === 1 ? 'one is' : 'ones are'} missing from the shelf: ${short === 1 ? 'that bag' : 'those bags'} will need a substitute.`
}

const LEVELS = ['In stock', 'Few left', 'Out of stock'] as const
type Level = (typeof LEVELS)[number]

/** Which button shows as pressed: one of the three, or Count for food with a number above 0. */
function pressed(variety: StockVariety): Level | 'Count' {
  if (variety.stock === 0) return 'Out of stock'
  if (variety.stock !== null) return 'Count'
  return variety.few_left ? 'Few left' : 'In stock'
}

function CheckRow({
  variety,
  tools,
  toCheck,
}: {
  variety: StockVariety
  tools: StockTools
  toCheck: boolean
}) {
  const [counting, setCounting] = useState(false)
  const [onShelf, setOnShelf] = useState('')
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<{ kind: 'saved' | 'problem'; text: string } | null>(null)
  const box = useId()
  const now = pressed(variety)

  async function count(event: FormEvent) {
    event.preventDefault()
    if (onShelf.trim() === '') return setMessage({ kind: 'problem', text: 'Enter how many are on the shelf.' })
    // Checked here too, so "2.5" gets the same words as "-3" (UX review B4, 15 Nov).
    if (!/^\d{1,3}$/.test(onShelf.trim())) return setMessage({ kind: 'problem', text: 'Type a whole number from 0 to 999.' })
    setSaving(true)
    const answer = await change<Counted>(tools, `/api/varieties/${variety.id}/count`, { on_shelf: Number(onShelf) })
    setSaving(false)
    if (!answer.ok) return setMessage({ kind: 'problem', text: answer.fields.on_shelf ?? answer.message })
    setOnShelf('')
    setCounting(false)
    setMessage({ kind: 'saved', text: `Counted: ${answer.data.variety.stock ?? 0} can be booked.${shortWords(answer.data.short_by)}${packingNow(answer.data)}` })
    tools.counted(answer.data.variety)
  }

  /** In stock or Few left: no number (decided 12 Nov). Out of stock is a count of 0. */
  async function mark(choice: Level) {
    setSaving(true)
    setCounting(false)
    const answer =
      choice === 'Out of stock'
        ? await change<Counted>(tools, `/api/varieties/${variety.id}/count`, { on_shelf: 0 })
        : await change<StockVariety>(tools, `/api/varieties/${variety.id}/in-stock`, { few_left: choice === 'Few left' })
    setSaving(false)
    if (!answer.ok) return setMessage({ kind: 'problem', text: answer.message })
    const counted = 'short_by' in answer.data ? answer.data : null
    setMessage({
      kind: 'saved',
      text: `Saved: ${choice.toLowerCase()}.${counted ? shortWords(counted.short_by) + packingNow(counted) : ''}`,
    })
    tools.counted(counted ? counted.variety : (answer.data as StockVariety))
  }

  return (
    <li className={toCheck ? 'check-row check-row-due' : 'check-row'}>
      <div className="check-food">
        <strong>{variety.name}</strong>
        {toCheck && <span className="due-badge">Check</span>}
      </div>

      <div className="check-now">
        <StockNow variety={variety} />
      </div>

      <div className={toCheck ? 'check-when check-when-due' : 'check-when'}>
        {variety.counted_at ? (
          <>
            Checked {showDayAndClock(variety.counted_at)}
            <span className="muted"> by {variety.counted_by}</span>
          </>
        ) : (
          'Never checked'
        )}
      </div>

      <div className="check-buttons" role="group" aria-label={`Stock of ${variety.name}`}>
        {LEVELS.map((choice) => (
          <button
            key={choice}
            type="button"
            className={now === choice ? 'level-button level-button-on' : 'level-button'}
            aria-pressed={now === choice}
            disabled={saving}
            onClick={() => mark(choice)}
          >
            {choice}
          </button>
        ))}
        <button
          type="button"
          className={now === 'Count' ? 'level-button level-button-on' : 'level-button'}
          aria-pressed={now === 'Count'}
          aria-expanded={counting}
          disabled={saving}
          onClick={() => (setCounting(!counting), setMessage(null))}
        >
          Count
        </button>
      </div>

      {(variety.ran_out_at || variety.found_at) && (
        <p className="check-note">
          {variety.found_at
            ? `Marked out of stock, then found while packing (${showDayAndClock(variety.found_at)}). Students can't book it until you choose In stock, Few left or Count.`
            : `Marked out of stock while packing (${showDayAndClock(variety.ran_out_at!)}). Choose In stock, Few left or Count to take the flag off other bags.`}
        </p>
      )}

      {counting && (
        <form className="check-count" onSubmit={count} noValidate>
          <label htmlFor={box}>How many {variety.name} are on the shelf now?</label>
          <input
            id={box}
            type="number"
            inputMode="numeric"
            min={0}
            max={999}
            value={onShelf}
            autoFocus
            onChange={(event) => setOnShelf(event.target.value)}
          />
          <button type="submit" disabled={saving}>
            {saving ? 'Saving...' : 'Save count'}
          </button>
          <button type="button" className="link-button" onClick={() => setCounting(false)}>
            Cancel
          </button>
        </form>
      )}

      {message && (
        <p className={message.kind === 'saved' ? 'check-saved' : 'field-error check-saved'} role="status">
          {message.text}
        </p>
      )}
    </li>
  )
}

/** "In stock", "Few left", "Out of stock" or "14 can be booked", and what's booked but not packed. */
function StockNow({ variety }: { variety: StockVariety }) {
  return (
    <>
      {/* In stock and Few left aren't said here: the ticked button next to it says it
          already (UX review, 15 Nov: every row said "In stock" twice). */}
      {variety.stock === null ? null : variety.stock === 0 ? (
        <span className="stock-out">Out of stock</span>
      ) : (
        <span>
          <strong>{variety.stock}</strong> can be booked
        </span>
      )}
      {variety.booked_not_packed > 0 && (
        <span className="muted check-booked">{variety.booked_not_packed} booked, not packed yet</span>
      )}
    </>
  )
}
