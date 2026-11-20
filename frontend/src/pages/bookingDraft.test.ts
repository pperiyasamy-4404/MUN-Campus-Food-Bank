// The food list kept when the 10 minutes run out (review S-1, 14 Nov).
import { describe, expect, it } from 'vitest'
import type { Food, Limits, Variety } from '../api.ts'
import { fitDraft, goneSaying, listWords } from './bookingDraft.ts'

const variety = (id: number, name: string, stock: number | null = 5): Variety => ({
  id,
  name,
  stock,
  few_left: false,
  tags: [],
})

function food(rice: Variety[], cereal: Variety[]): Food {
  return {
    bookable: [
      {
        name: 'Grains',
        items: [
          { id: 1, name: 'Rice', photo_url: null, varieties: rice },
          { id: 2, name: 'Cereal', photo_url: null, varieties: cereal },
        ],
      },
    ],
    extras: [],
  }
}

const LIMITS: Limits = { item_limit: 13, max_per_item: 1, substitute_limit: 5, hold_minutes: 10, idle_minutes: 3 }

describe('fitDraft', () => {
  it('brings the whole list back when nothing changed', () => {
    const now = food([variety(1, 'White rice')], [variety(2, 'Oats'), variety(3, 'Corn flakes')])
    const kept = { chosen: { 1: 1, 2: 1 }, substitutes: [3] }

    expect(fitDraft(kept, now, LIMITS)).toEqual({ draft: kept, dropped: [] })
  })

  it('drops food that ran out, and says so', () => {
    const now = food([variety(1, 'White rice')], [variety(2, 'Oats', 0), variety(3, 'Corn flakes', 0)])

    expect(fitDraft({ chosen: { 1: 1, 2: 1 }, substitutes: [3] }, now, LIMITS)).toEqual({
      draft: { chosen: { 1: 1 }, substitutes: [] },
      dropped: ['Oats', 'Corn flakes'],
    })
  })

  it('quietly drops food that is not on the list any more', () => {
    const now = food([variety(1, 'White rice')], [])

    expect(fitDraft({ chosen: { 1: 1, 9: 1 }, substitutes: [8] }, now, LIMITS)).toEqual({
      draft: { chosen: { 1: 1 }, substitutes: [] },
      dropped: [],
    })
  })

  it('keeps food nobody counts (no number)', () => {
    const now = food([variety(1, 'White rice', null)], [])

    expect(fitDraft({ chosen: { 1: 2 }, substitutes: [] }, now, { ...LIMITS, max_per_item: 2 }).draft.chosen).toEqual({ 1: 2 })
  })

  it('lowers a number to what is left', () => {
    const now = food([variety(1, 'White rice', 1)], [])

    expect(fitDraft({ chosen: { 1: 2 }, substitutes: [] }, now, { ...LIMITS, max_per_item: 2 })).toEqual({
      draft: { chosen: { 1: 1 }, substitutes: [] },
      dropped: ['White rice'],
    })
  })

  it('checks the limits again, lowest variety number first', () => {
    const now = food([variety(1, 'White rice'), variety(4, 'Brown rice')], [variety(2, 'Oats')])

    // The coordinator lowered the list to 1 thing while the student was away.
    expect(fitDraft({ chosen: { 1: 1, 2: 1 }, substitutes: [] }, now, { ...LIMITS, item_limit: 1 })).toEqual({
      draft: { chosen: { 1: 1 }, substitutes: [] },
      dropped: ['Oats'],
    })
    // One of each item: a second rice can't stay.
    expect(fitDraft({ chosen: { 1: 1, 4: 1 }, substitutes: [] }, now, LIMITS).draft.chosen).toEqual({ 1: 1 })
  })

  it('never keeps a backup that is also on the list, or the same backup twice', () => {
    const now = food([variety(1, 'White rice')], [variety(2, 'Oats')])

    expect(fitDraft({ chosen: { 1: 1 }, substitutes: [1, 2, 2] }, now, LIMITS).draft.substitutes).toEqual([2])
  })

  // Extras are booked since 15 Nov: one of each extra item, on top of the item limit.
  it('keeps extras on top of a full list, one of each, and never as a backup', () => {
    const now: Food = {
      ...food([variety(1, 'White rice')], []),
      extras: [
        {
          name: 'Bakery',
          items: [{ id: 3, name: 'Bread', photo_url: null, varieties: [variety(5, 'White bread'), variety(6, 'Brown bread')] }],
        },
      ],
    }
    const full = { ...LIMITS, item_limit: 1 }

    // Rice fills the list, and the bread still stays: extras don't count.
    expect(fitDraft({ chosen: { 1: 1, 5: 1 }, substitutes: [6] }, now, full)).toEqual({
      draft: { chosen: { 1: 1, 5: 1 }, substitutes: [] },
      dropped: [],
    })
    // Two breads: the second one goes.
    expect(fitDraft({ chosen: { 5: 1, 6: 1 }, substitutes: [] }, now, full)).toEqual({
      draft: { chosen: { 5: 1 }, substitutes: [] },
      dropped: ['Brown bread'],
    })
  })

  it('drops an extra that ran out, and says so', () => {
    const now: Food = {
      ...food([], []),
      extras: [{ name: 'Dairy', items: [{ id: 3, name: 'Eggs', photo_url: null, varieties: [variety(5, 'Dozen eggs', 0)] }] }],
    }

    expect(fitDraft({ chosen: { 5: 1 }, substitutes: [] }, now, LIMITS)).toEqual({
      draft: { chosen: {}, substitutes: [] },
      dropped: ['Dozen eggs'],
    })
  })
})

describe('goneSaying', () => {
  it('reads as plain words', () => {
    expect(goneSaying([])).toBe('')
    expect(goneSaying(['Oats'])).toBe('Oats is no longer available.')
    expect(goneSaying(['Oats', 'Rice'])).toBe('Oats and Rice are no longer available.')
    expect(goneSaying(['Oats', 'Rice', 'Tea'])).toBe('Oats, Rice and Tea are no longer available.')
  })
})

describe('listWords', () => {
  it('counts the food and the extras apart', () => {
    expect(listWords(0, 0)).toBe('0 items')
    expect(listWords(1, 0)).toBe('1 item')
    expect(listWords(0, 1)).toBe('1 extra')
    expect(listWords(5, 2)).toBe('5 items + 2 extras')
  })
})
