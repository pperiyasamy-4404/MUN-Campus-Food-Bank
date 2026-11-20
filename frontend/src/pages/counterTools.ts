import { useEffect, useState } from 'react'
import type { CounterPage, FixPage, ShelfFood } from '../api.ts'

// What the counter pages share: the shelf from the server, and the picking rules.

export type CounterLoad = { state: 'loading' } | { state: 'failed' } | { state: 'ready'; page: CounterPage }

/** Today's shelf and whether the counter is open. A new version asks the server again. */
export function useCounterPage(version: number, onLoggedOut: () => void): CounterLoad {
  const [load, setLoad] = useState<CounterLoad>({ state: 'loading' })
  useEffect(() => {
    let stillWanted = true
    fetch('/api/counter')
      .then(async (response) => {
        if (response.status === 401) {
          if (stillWanted) onLoggedOut()
          return
        }
        if (!response.ok) throw new Error(`The server answered ${response.status}`)
        const page = (await response.json()) as CounterPage
        if (stillWanted) setLoad({ state: 'ready', page })
      })
      .catch(() => {
        if (stillWanted) setLoad({ state: 'failed' })
      })
    return () => {
      stillWanted = false
    }
  }, [version, onLoggedOut])
  return load
}

/** How many of each variety was chosen, by variety id. */
export type Chosen = Record<number, number>

/** The shelf, one group per item, in the server's order. */
export function byItem(lines: ShelfFood[]): { itemId: number; item: string; lines: ShelfFood[] }[] {
  const groups: { itemId: number; item: string; lines: ShelfFood[] }[] = []
  for (const line of lines) {
    const group = groups.find((existing) => existing.itemId === line.item_id)
    if (group) group.lines.push(line)
    else groups.push({ itemId: line.item_id, item: line.item, lines: [line] })
  }
  return groups
}

/**
 * The shelf lines whose food or variety has every typed word in its name, like
 * "bean" or "can tom" (UX review, 15 Nov: 31 food cards to scroll through at the
 * counter). Food already chosen always stays, so it can still be taken off.
 */
export function shelfMatching(lines: ShelfFood[], search: string, chosen: Record<number, number> = {}): ShelfFood[] {
  const words = search.toLowerCase().split(/\s+/).filter(Boolean)
  if (words.length === 0) return lines
  const chosenItems = new Set(lines.filter((line) => (chosen[line.variety_id] ?? 0) > 0).map((line) => line.item_id))
  return lines.filter((line) => {
    if (chosenItems.has(line.item_id)) return true
    const name = `${line.item} ${line.variety}`.toLowerCase()
    return words.every((word) => name.includes(word))
  })
}

export function total(chosen: Chosen): number {
  return Object.values(chosen).reduce((sum, count) => sum + count, 0)
}

/**
 * Why one more of this can't be taken, or null if it can. The same limits as
 * booking (I3): the room left, and the per-item limit counting what they have.
 * The server checks it all again.
 */
export function whyNotMore(
  line: ShelfFood,
  chosen: Chosen,
  lines: ShelfFood[],
  room: number,
  maxPerItem: number,
  alreadyOfItem: number,
): string | null {
  const have = chosen[line.variety_id] ?? 0
  // No number (null): in stock, nobody counts it (decided 12 Nov).
  if (line.stock !== null && have >= line.stock) return 'None left'
  const ofItem =
    alreadyOfItem +
    lines.filter((other) => other.item_id === line.item_id).reduce((sum, other) => sum + (chosen[other.variety_id] ?? 0), 0)
  if (ofItem >= maxPerItem) return maxPerItem === 1 ? `Only 1 ${line.item} allowed` : `Only ${maxPerItem} ${line.item} allowed`
  if (total(chosen) >= room) return "That's all they can take"
  return null
}

/** The chosen food, as the server wants it. */
export function asChoices(chosen: Chosen): { variety_id: number; quantity: number }[] {
  return Object.entries(chosen)
    .filter(([, quantity]) => quantity > 0)
    .map(([id, quantity]) => ({ variety_id: Number(id), quantity }))
}

export type FixLoad = { state: 'loading' } | { state: 'failed' } | { state: 'ready'; page: FixPage }

/** The fix page for one pickup day, or the newest one. A new version asks the server again. */
export function useFixPage(day: string | null, version: number, onLoggedOut: () => void): FixLoad {
  const [load, setLoad] = useState<FixLoad>({ state: 'loading' })
  useEffect(() => {
    let stillWanted = true
    fetch(day ? `/api/fixes?day=${day}` : '/api/fixes')
      .then(async (response) => {
        if (response.status === 401) {
          if (stillWanted) onLoggedOut()
          return
        }
        if (!response.ok) throw new Error(`The server answered ${response.status}`)
        const page = (await response.json()) as FixPage
        if (stillWanted) setLoad({ state: 'ready', page })
      })
      .catch(() => {
        if (stillWanted) setLoad({ state: 'failed' })
      })
    return () => {
      stillWanted = false
    }
  }, [day, version, onLoggedOut])
  return load
}
