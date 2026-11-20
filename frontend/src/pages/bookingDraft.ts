import type { Food, Limits } from '../api.ts'

// The student's food list while they book, kept in this browser tab (review S-1, 14 Nov).
//
// Before, it lived only in the food page. When the 10 minutes ran out, a student
// who had chosen 13 foods and 5 backups came back to an empty list. Now it's kept
// in sessionStorage: only this tab, gone when the tab closes or they log out. It
// comes back with the next time they hold, minus anything that's gone since.
// Only variety numbers are kept: nothing about who the student is.

/** How many of each variety (by id), extras too, and the backups (variety ids, best first). */
export type Draft = { chosen: Record<number, number>; substitutes: number[] }

export const EMPTY_DRAFT: Draft = { chosen: {}, substitutes: [] }

const KEY = 'booking-draft'

export function loadDraft(): Draft {
  try {
    const text = sessionStorage.getItem(KEY)
    if (text === null) return EMPTY_DRAFT
    const kept = JSON.parse(text) as Draft
    const looksRight =
      typeof kept === 'object' &&
      kept !== null &&
      typeof kept.chosen === 'object' &&
      kept.chosen !== null &&
      Array.isArray(kept.substitutes)
    return looksRight ? kept : EMPTY_DRAFT
  } catch {
    return EMPTY_DRAFT
  }
}

export function saveDraft(draft: Draft) {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(draft))
  } catch {
    // A private window, or storage turned off: booking still works, the list just isn't kept.
  }
}

/** Booked, or logged out: the list isn't needed any more. */
export function forgetDraft() {
  try {
    sessionStorage.removeItem(KEY)
  } catch {
    // Nothing was kept.
  }
}

/**
 * The kept list, made to fit the food as it is now, and the names of what had to go.
 *
 * Example: rice and oats were on the list, and oats ran out while the student was away.
 * The list comes back with rice only, and the page says "Oats is gone".
 * The limits are checked again too, lowest variety number first.
 */
export function fitDraft(draft: Draft, food: Food, limits: Limits): { draft: Draft; dropped: string[] } {
  type Kept = { name: string; stock: number | null; itemKey: string; isExtra: boolean }
  const varieties = new Map<number, Kept>()
  for (const [categories, isExtra] of [
    [food.bookable, false],
    [food.extras, true],
  ] as const) {
    for (const category of categories) {
      for (const item of category.items) {
        for (const variety of item.varieties) {
          const itemKey = `${category.name}/${item.name}`
          varieties.set(variety.id, { name: variety.name, stock: variety.stock, itemKey, isExtra })
        }
      }
    }
  }

  const dropped: string[] = []
  const chosen: Record<number, number> = {}
  const ofItem: Record<string, number> = {}
  let total = 0
  for (const [key, wanted] of Object.entries(draft.chosen)) {
    const id = Number(key)
    const variety = varieties.get(id)
    if (variety === undefined || !Number.isInteger(wanted) || wanted < 1) continue // not on the list any more
    // Extras (booked since 15 Nov): one of each extra item, on top of the item limit (E1, E3).
    if (variety.isExtra) {
      if (variety.stock === 0 || ofItem[variety.itemKey]) {
        dropped.push(variety.name)
        continue
      }
      chosen[id] = 1
      ofItem[variety.itemKey] = 1
      continue
    }
    // null: nobody counts it, so it's in stock (decided 12 Nov).
    let quantity = variety.stock === null ? wanted : Math.min(wanted, variety.stock)
    quantity = Math.min(quantity, limits.max_per_item - (ofItem[variety.itemKey] ?? 0), limits.item_limit - total)
    if (quantity < wanted) dropped.push(variety.name)
    if (quantity <= 0) continue
    chosen[id] = quantity
    ofItem[variety.itemKey] = (ofItem[variety.itemKey] ?? 0) + quantity
    total += quantity
  }

  const substitutes: number[] = []
  for (const id of draft.substitutes) {
    const variety = varieties.get(id)
    // An extra can't be a backup (U2).
    if (variety === undefined || variety.isExtra || id in chosen || substitutes.includes(id)) continue
    if (variety.stock === 0 || substitutes.length >= limits.substitute_limit) {
      dropped.push(variety.name)
      continue
    }
    substitutes.push(id)
  }
  return { draft: { chosen, substitutes }, dropped }
}

/** "Oats is no longer available." / "Oats and Rice are no longer available." */
export function goneSaying(names: string[]): string {
  if (names.length === 0) return ''
  if (names.length === 1) return `${names[0]} is no longer available.`
  return `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]} are no longer available.`
}

/** "5 items", "1 extra", "5 items + 2 extras": what's on the list, for the Book bar. */
export function listWords(things: number, extras: number): string {
  const parts = []
  if (things > 0 || extras === 0) parts.push(`${things} ${things === 1 ? 'item' : 'items'}`)
  if (extras > 0) parts.push(`${extras} ${extras === 1 ? 'extra' : 'extras'}`)
  return parts.join(' + ')
}
