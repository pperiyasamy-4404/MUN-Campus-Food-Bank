import type { Food, Limits } from '../api.ts'

// The student's food list while they book, kept in this browser tab (review S-1, 14 Nov).
//
// Before, it lived only in the food page. When the 10 minutes ran out, a student
// who had chosen 13 foods and 5 backups came back to an empty list. Now it's kept
// in sessionStorage: only this tab, gone when the tab closes or they log out. It
// comes back with the next time they hold, minus anything that's gone since.
// Only variety numbers are kept: nothing about who the student is.

/** How many of each variety (by id), and the backups (variety ids, best first). */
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
  const varieties = new Map<number, { name: string; stock: number | null; itemKey: string }>()
  for (const category of food.bookable) {
    for (const item of category.items) {
      for (const variety of item.varieties) {
        varieties.set(variety.id, { name: variety.name, stock: variety.stock, itemKey: `${category.name}/${item.name}` })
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
    if (variety === undefined || id in chosen || substitutes.includes(id)) continue
    if (variety.stock === 0 || substitutes.length >= limits.substitute_limit) {
      dropped.push(variety.name)
      continue
    }
    substitutes.push(id)
  }
  return { draft: { chosen, substitutes }, dropped }
}

/** "Oats is gone." / "Oats and Rice are gone." / "Oats, Rice and Tea are gone." */
export function goneSaying(names: string[]): string {
  if (names.length === 0) return ''
  if (names.length === 1) return `${names[0]} is gone.`
  return `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]} are gone.`
}
