import { useCallback, useEffect, useRef, useState } from 'react'
import { send, type BookingDetails, type Food, type HeldTime, type Limits } from '../api.ts'
import { FoodCard, FoodRow, StockNote } from '../FoodCards.tsx'
import { Problem } from '../forms.tsx'
import { showDayAndClock } from '../time.ts'
import { PageHeading } from '../PageHeading.tsx'
import { countVarieties, filterFood, type Diet } from '../foodFilter.ts'
import { BookingSteps } from '../ui/BookingSteps.tsx'
import { DietFilters } from '../ui/DietFilters.tsx'
import { Empty } from '../ui/Empty.tsx'
import { Icon } from '../ui/Icon.tsx'
import { holdLevel, holdShare } from '../ui/timing.ts'
import { prefersLessMotion } from '../ui/hooks.ts'
import { onlyIfSaying, onlyReplaces } from './backupTools.ts'
import { fitDraft, goneSaying, listWords, loadDraft, saveDraft } from './bookingDraft.ts'
import { BackupOrder } from './BackupOrder.tsx'
import type { Line } from './chooseFoodLine.ts'
import { ConfirmBooking } from './ConfirmBooking.tsx'
import { asMinutes, timeLeftToSay, useCountdown } from './holdCountdown.ts'
import { useIdleRelease } from './idleRelease.ts'
import { StillHere } from './StillHere.tsx'

// Stage 2 of booking: the time is held, a countdown runs, and the student
// chooses food and substitutes, then presses Book (S8, I3, U2).
//
// The limits are checked here so the buttons can say no straight away, and
// again on the server, which is what really decides.


// What the food cards are for right now (14 Nov): adding food to the bag, or
// choosing backups (substitutes). The same cards, with different buttons.
type Mode = 'food' | 'backups'

export function ChooseFood({
  hold,
  limits,
  food,
  onBooked,
  onTimeUp,
  onStartOver,
  onFoodChanged,
  onLoggedOut,
}: {
  hold: HeldTime
  limits: Limits
  food: Food
  onBooked: () => void
  // The time can't be booked any more: it ran out, or the server said why (410).
  onTimeUp: (hold: HeldTime, message?: string) => void
  onStartOver: () => void
  onFoodChanged: () => void
  onLoggedOut: () => void
}) {
  const ranOut = useCallback(() => onTimeUp(hold), [onTimeUp, hold])
  const secondsLeft = useCountdown(hold.seconds_left, ranOut)
  // The list from before, if there was one: their 10 minutes ran out, they changed
  // time, or reloaded (review S-1, 14 Nov). Anything gone since is dropped, and said.
  const [kept] = useState(() => fitDraft(loadDraft(), food, limits))
  // How many of each variety, by variety id. Extras too (one each), since 15 Nov.
  const [chosen, setChosen] = useState<Record<number, number>>(kept.draft.chosen)
  // Variety ids, best first.
  const [substitutes, setSubstitutes] = useState<number[]>(kept.draft.substitutes)
  useEffect(() => saveDraft({ chosen, substitutes }), [chosen, substitutes])
  const keptSomething = Object.keys(kept.draft.chosen).length + kept.draft.substitutes.length > 0
  const [problem, setProblem] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  // "Ready to book?" (13 Nov night): Book opens a check first, so a stray tap never books.
  const [confirming, setConfirming] = useState(false)
  // The diet filters (13 Nov). They only change what's shown: chosen food stays chosen.
  const [diets, setDiets] = useState<Diet[]>([])
  const shown = filterFood(food.bookable, diets)
  const shownExtras = filterFood(food.extras, diets)
  const [mode, setMode] = useState<Mode>('food')
  const switchRef = useRef<HTMLDivElement>(null)
  // Doing nothing for 3 minutes lets the time go, after a warning (idle release, 18 Nov).
  const away = useIdleRelease({
    hold,
    idleMinutes: limits.idle_minutes,
    paused: sending,
    onGone: (message) => onTimeUp(hold, message),
    onChanged: onFoodChanged,
    onLoggedOut,
  })

  // Every bookable variety, with its item, in the order the server sent them (A to Z).
  const lines: Line[] = asLines(food.bookable)
  // The extras, booked too since 15 Nov: one of each, on top of the item limit (E1, E3).
  const extraLines: Line[] = asLines(food.extras)
  const total = lines.reduce((sum, line) => sum + (chosen[line.variety.id] ?? 0), 0)
  const chosenExtras = extraLines.filter((line) => line.variety.id in chosen)
  const ofItem = (itemKey: string) =>
    lines.filter((line) => line.itemKey === itemKey).reduce((sum, line) => sum + (chosen[line.variety.id] ?? 0), 0)

  function change(line: Line, by: number) {
    const now = chosen[line.variety.id] ?? 0
    const next = Math.max(0, now + by)
    setChosen((old) => {
      const updated = { ...old }
      if (next === 0) delete updated[line.variety.id]
      else updated[line.variety.id] = next
      return updated
    })
    // Something on the list can't also be a substitute (U2).
    if (next > 0) setSubstitutes((old) => old.filter((id) => id !== line.variety.id))
  }

  /** Why one more of this can't be added, or null if it can. */
  function whyNotMore(line: Line): string | null {
    const have = chosen[line.variety.id] ?? 0
    // No number (null): any number of students can book it (decided 12 Nov).
    if (line.variety.stock !== null && line.variety.stock <= have) return have === 0 ? 'Out of stock' : 'None left'
    if (ofItem(line.itemKey) >= limits.max_per_item) {
      return limits.max_per_item === 1 ? `Only 1 ${line.item} allowed` : `Only ${limits.max_per_item} ${line.item} allowed`
    }
    if (total >= limits.item_limit) return 'Your list is full'
    return null
  }

  /** Why this extra can't be added, or null if it can: one of each extra item (E3). */
  function whyNotExtra(line: Line): string | null {
    if (line.variety.stock === 0) return 'Out of stock'
    if (chosenExtras.some((other) => other.itemKey === line.itemKey)) return `Only 1 ${line.item} allowed`
    return null
  }

  async function book() {
    setSending(true)
    const answer = await send<BookingDetails>('/api/bookings', {
      items: Object.entries(chosen).map(([id, quantity]) => ({ variety_id: Number(id), quantity })),
      substitutes,
    })
    setSending(false)
    if (answer.ok) return onBooked()
    setConfirming(false)
    if (answer.status === 401) return onLoggedOut()
    // 410: the held time is gone (ran out, or booking closed early), so back to
    // choosing a time, with the server's reason (review S-5b).
    if (answer.status === 410) return onTimeUp(hold, answer.message)
    setProblem(answer.message)
    // 409: something changed while they chose, like food running out. Show the page as it is
    // now: their list stays, and if they turn out to be booked already, the booking shows.
    if (answer.status === 409) onFoodChanged()
  }

  // Change time (19 Nov): back to Pickup days with the time still held, so it isn't
  // lost if the new one is taken. Tapping another time there moves the hold.
  function startOver() {
    onStartOver()
  }

  // Which chosen food a substitute can only stand in for (14 Nov): none means it can replace anything.
  const replaces = (line: Line) => onlyReplaces(line, lines, chosen, limits.max_per_item)
  // 1 for the first backup, 0 if it isn't one.
  const backupNumber = (varietyId: number) => substitutes.indexOf(varietyId) + 1
  const backupsFull = substitutes.length >= limits.substitute_limit
  const rankedBackups = substitutes
    .map((id) => lines.find((line) => line.variety.id === id))
    .filter((line) => line !== undefined)

  function toggleBackup(line: Line) {
    setSubstitutes((old) =>
      old.includes(line.variety.id)
        ? old.filter((id) => id !== line.variety.id)
        : old.length >= limits.substitute_limit
          ? old
          : [...old, line.variety.id],
    )
  }

  /** Switch what the cards are for, and bring the switch into view, so the change is seen. */
  function switchTo(next: Mode) {
    setMode(next)
    const box = switchRef.current
    if (box && box.getBoundingClientRect().top < 0) box.scrollIntoView({ block: 'start' })
  }

  /** The button (or reason) on a variety's row while choosing backups. */
  function backupAction(line: Line) {
    const name = line.variety.name
    if (line.variety.id in chosen) return <span className="why-not">In your bag</span>
    const number = backupNumber(line.variety.id)
    if (number > 0) {
      return (
        <button type="button" className="chosen-button" onClick={() => toggleBackup(line)}>
          ✓ Backup {number}
          <span className="visually-hidden">. Remove {name} from your backups</span>
        </button>
      )
    }
    if (line.variety.stock === 0) return null
    if (backupsFull) return <span className="why-not">{limits.substitute_limit} backups already</span>
    return (
      <button type="button" className="backup-add" onClick={() => toggleBackup(line)}>
        <span aria-hidden="true">+ </span>Backup<span className="visually-hidden"> {name}</span>
      </button>
    )
  }
  const nothingChosen = total === 0 && chosenExtras.length === 0
  return (
    <div>
      <BookingSteps current={2} />
      <PageHeading>Choose your food</PageHeading>
      {(keptSomething || kept.dropped.length > 0) && (
        <p className="notice">
          {keptSomething ? "We've restored your earlier food choices." : 'Your earlier food choices are no longer available.'}{' '}
          {kept.dropped.length > 0 && `${goneSaying(kept.dropped)} Please choose something else.`}
        </p>
      )}
      {/* One slim bar since 13 Nov night (it was three lines and a link): the time, the
          minutes left, the count, and a thin line that runs down. It stays at the top.
          Not a live region: it changes every second, and a screen reader would read
          every change. The hidden line below speaks only at a few moments. */}
      <div className={`hold-bar ${holdLevel(secondsLeft)}`}>
        <p className="visually-hidden" role="status">
          {timeLeftToSay(secondsLeft, limits.hold_minutes)}
        </p>
        <div className="hold-row">
          <span className="hold-when">
            <Icon name="clock" className="hold-icon" />
            <span>
              <strong>{showDayAndClock(hold.starts_at)}</strong>
              <span className="hold-left">
                {' '}
                · kept{' '}
                <strong className={secondsLeft < 60 ? 'time-short' : undefined}>{asMinutes(secondsLeft)}</strong>
              </span>
            </span>
          </span>
          <span className="hold-count">
            {total}/{limits.item_limit} food · {substitutes.length}/{limits.substitute_limit} backups
          </span>
          <button type="button" className="link-button hold-change" onClick={startOver}>
            Change time
          </button>
        </div>
        <div className="hold-meter" aria-hidden="true">
          <div
            className={`hold-meter-fill ${holdLevel(secondsLeft)}`}
            style={{ width: `${holdShare(secondsLeft, limits.hold_minutes) * 100}%` }}
          />
        </div>
      </div>

      {/* My food | Backups (14 Nov, option 2 on backup-designs.html): the same cards
          either add food to the bag or choose backups for it. */}
      <div ref={switchRef} className="choose-switch" role="group" aria-label="What you're choosing">
        <button type="button" aria-pressed={mode === 'food'} onClick={() => switchTo('food')}>
          My food <span className="switch-count">{total}/{limits.item_limit}</span>
        </button>
        <button type="button" aria-pressed={mode === 'backups'} onClick={() => switchTo('backups')}>
          Backups <span className="switch-count">{substitutes.length}/{limits.substitute_limit}</span>
        </button>
      </div>

      {mode === 'food' ? (
        <p className="muted choose-rules">
          Up to {limits.item_limit} items, and {limits.max_per_item === 1 ? 'one' : `up to ${limits.max_per_item}`} of
          each kind of food, counting all its varieties together.
        </p>
      ) : (
        <BackupOrder
          ranked={rankedBackups}
          limit={limits.substitute_limit}
          replaces={replaces}
          onChange={setSubstitutes}
        />
      )}

      <DietFilters
        chosen={diets}
        onChange={setDiets}
        showing={countVarieties(shown)}
        of={countVarieties(food.bookable)}
      />
      {/* A row of the categories, to jump to one without scrolling past the rest (UX review, 15 Nov). */}
      {shown.length > 1 && (
        <CategoryLinks names={[...shown.map((category) => category.name), ...(mode === 'food' && shownExtras.length > 0 ? ['Extras'] : [])]} />
      )}
      {shown.length === 0 && (
        <Empty icon="search" title="No food matches these filters">
          Try removing a filter. Food you've already added stays on your list.
        </Empty>
      )}

      {shown.map((category) => (
        <section key={category.name} className="food-section" id={sectionId(category.name)}>
          <h2 className="food-section-title">{category.name}</h2>
          <div className="food-grid">
            {category.items.map((item) => {
              const itemKey = `${category.name}/${item.name}`
              const chosenOfItem = ofItem(itemKey)
              const backupNumbers = item.varieties.map((variety) => backupNumber(variety.id)).filter((n) => n > 0)
              const choosingBackups = mode === 'backups'
              return (
                <FoodCard
                  key={item.id}
                  name={item.name}
                  photoUrl={item.photo_url}
                  highlighted={choosingBackups ? backupNumbers.length > 0 : chosenOfItem > 0}
                  badge={
                    choosingBackups
                      ? backupNumbers.length > 0
                        ? `Backup ${backupNumbers.sort((a, b) => a - b).join(', ')}`
                        : chosenOfItem > 0
                          ? 'In your bag'
                          : undefined
                      : chosenOfItem > 0
                        ? `✓ ${chosenOfItem} chosen`
                        : undefined
                  }
                >
                  {item.varieties.map((variety) => {
                    const line = { variety, item: item.name, itemKey, photoUrl: item.photo_url }
                    const have = chosen[variety.id] ?? 0
                    const notMore = whyNotMore(line)
                    if (choosingBackups) {
                      const only = have === 0 ? replaces(line) : []
                      const action = backupAction(line)
                      return (
                        <FoodRow
                          key={variety.id}
                          name={variety.name}
                          tags={variety.tags}
                          dim={have > 0 || (backupNumber(variety.id) === 0 && (variety.stock === 0 || backupsFull))}
                          note={
                            <>
                              <StockNote stock={variety.stock} fewLeft={variety.few_left} />
                              {only.length > 0 && <span className="backup-only">Used {onlyIfSaying(only)}</span>}
                            </>
                          }
                        >
                          {action}
                        </FoodRow>
                      )
                    }
                    return (
                      <FoodRow
                        key={variety.id}
                        name={variety.name}
                        tags={variety.tags}
                        dim={have === 0 && notMore !== null}
                        note={<StockNote stock={variety.stock} fewLeft={variety.few_left} />}
                      >
                        {limits.max_per_item === 1 ? (
                          have > 0 ? (
                            <button type="button" className="chosen-button" onClick={() => change(line, -1)}>
                              ✓ Added<span className="visually-hidden">. Remove {variety.name}</span>
                            </button>
                          ) : variety.stock === 0 ? null : notMore !== null ? (
                            // A reason, not a button: it can't be pressed, so it shouldn't look like it can.
                            <span className="why-not">{notMore}</span>
                          ) : (
                            <button type="button" className="add-button" onClick={() => change(line, 1)}>
                              Add<span className="visually-hidden"> {variety.name}</span>
                            </button>
                          )
                        ) : (
                          <span className="choose-controls">
                            <button type="button" className="secondary" disabled={have === 0} onClick={() => change(line, -1)} aria-label={`One less ${variety.name}`}>
                              −
                            </button>
                            <span className="count">{have}</span>
                            <button type="button" className="secondary" disabled={notMore !== null} onClick={() => change(line, 1)} aria-label={`One more ${variety.name}`}>
                              +
                            </button>
                          </span>
                        )}
                      </FoodRow>
                    )
                  })}
                </FoodCard>
              )
            })}
          </div>
        </section>
      ))}

      {/* At the end of the food, so nobody scrolls past backups without knowing about them. */}
      {mode === 'food' && (
        <section className="card backup-invite">
          <div>
            <h2 className="in-card">Backups, in case something runs out</h2>
            <p className="muted">
              {substitutes.length === 0
                ? `Choose up to ${limits.substitute_limit}. If something you chose runs out before your bag is packed, a volunteer will use these instead.`
                : `You've chosen ${substitutes.length} of ${limits.substitute_limit}: ${rankedBackups.map((line) => line.variety.name).join(', ')}.`}
            </p>
          </div>
          <button type="button" className="secondary" onClick={() => switchTo('backups')}>
            {substitutes.length === 0 ? 'Choose backups' : 'Change backups'}
          </button>
        </section>
      )}

      {/* Extras with their photos (13 Nov night), and booked since 15 Nov: one of each,
          on top of the item limit. Not in Backups: an extra can't be a backup (U2). */}
      {mode === 'food' && shownExtras.length > 0 && (
        <section className="food-section" id={sectionId('Extras')}>
          <h2 className="food-section-title">Extras</h2>
          <p className="muted">
            On top of your {limits.item_limit} items. One of each, while supplies last.
          </p>
          <div className="food-grid">
            {shownExtras.flatMap((category) =>
              category.items.map((item) => {
                const itemKey = `${category.name}/${item.name}`
                const added = chosenExtras.some((line) => line.itemKey === itemKey)
                return (
                  <FoodCard
                    key={item.id}
                    name={item.name}
                    category={category.name}
                    photoUrl={item.photo_url}
                    highlighted={added}
                    badge={added ? '✓ Added' : undefined}
                  >
                    {item.varieties.map((variety) => {
                      const line = { variety, item: item.name, itemKey, photoUrl: item.photo_url }
                      const have = variety.id in chosen
                      const notThis = whyNotExtra(line)
                      return (
                        <FoodRow
                          key={variety.id}
                          name={variety.name}
                          tags={variety.tags}
                          dim={!have && notThis !== null}
                          note={<StockNote stock={variety.stock} fewLeft={variety.few_left} />}
                        >
                          {have ? (
                            <button type="button" className="chosen-button" onClick={() => change(line, -1)}>
                              ✓ Added<span className="visually-hidden">. Remove {variety.name}</span>
                            </button>
                          ) : variety.stock === 0 ? null : notThis !== null ? (
                            <span className="why-not">{notThis}</span>
                          ) : (
                            <button type="button" className="add-button" onClick={() => change(line, 1)}>
                              Add<span className="visually-hidden"> {variety.name}</span>
                            </button>
                          )}
                        </FoodRow>
                      )
                    })}
                  </FoodCard>
                )
              }),
            )}
          </div>
        </section>
      )}

      {/* Slim since 13 Nov night: a small hint until something is chosen, then the
          count and one button. The button opens "Ready to book?" first. */}
      <div className={nothingChosen ? 'book-bar book-bar-empty' : 'book-bar'}>
        <Problem message={problem} />
        {nothingChosen ? (
          <p className="book-hint">Add food to your list to book.</p>
        ) : (
          <div className="book-row">
            <span className="book-summary">
              {substitutes.length > 0
                ? `${substitutes.length} ${substitutes.length === 1 ? 'backup' : 'backups'}`
                : 'No backups'}
            </span>
            <button type="button" onClick={() => setConfirming(true)}>
              Book {listWords(total, chosenExtras.length)}
            </button>
          </div>
        )}
      </div>

      {confirming && (
        <ConfirmBooking
          when={showDayAndClock(hold.starts_at)}
          timeLeft={asMinutes(secondsLeft)}
          food={lines
            .filter((line) => line.variety.id in chosen)
            .map((line) => ({ ...line, quantity: chosen[line.variety.id] }))}
          extras={chosenExtras}
          substitutes={rankedBackups}
          replaces={replaces}
          sending={sending}
          onConfirm={book}
          onBack={() => setConfirming(false)}
          onChooseBackups={() => {
            switchTo('backups')
            // The dialog gave the focus back to Book; move it to the switch, where the student now is.
            switchRef.current?.querySelectorAll('button')[1]?.focus({ preventScroll: true })
          }}
        />
      )}
      {away.warning && (
        <StillHere when={showDayAndClock(hold.starts_at)} seconds={away.secondsToLetGo} onStillHere={away.stillHere} />
      )}
    </div>
  )
}

/** Every variety in these categories, with its item, in the order the server sent them. */
function asLines(categories: Food['bookable']): Line[] {
  return categories.flatMap((category) =>
    category.items.flatMap((item) =>
      item.varieties.map((variety) => ({
        variety,
        item: item.name,
        itemKey: `${category.name}/${item.name}`,
        photoUrl: item.photo_url,
      })),
    ),
  )
}

/** The id of a category's section, for its link: "Canned food" is "food-canned-food". */
function sectionId(name: string): string {
  return `food-${name.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`
}

/**
 * Buttons to jump to each category (UX review, 15 Nov: the page was 11,500 pixels long
 * on a phone). Buttons, not #links, so the page address stays as it is.
 */
function CategoryLinks({ names }: { names: string[] }) {
  return (
    <nav className="category-links" aria-label="Jump to a category">
      {names.map((name) => (
        <button
          key={name}
          type="button"
          className="category-link"
          onClick={() =>
            document.getElementById(sectionId(name))?.scrollIntoView({ behavior: prefersLessMotion() ? 'auto' : 'smooth' })
          }
        >
          {name}
        </button>
      ))}
    </nav>
  )
}
