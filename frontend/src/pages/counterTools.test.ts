import { describe, expect, it } from 'vitest'
import type { ShelfFood } from '../api.ts'
import { shelfMatching } from './counterTools.ts'

const line = (variety_id: number, item: string, variety: string): ShelfFood => ({
  variety_id,
  variety,
  item_id: variety_id * 10,
  item,
  photo_url: null,
  stock: null,
  few_left: false,
})

const shelf = [line(1, 'Canned tomatoes', 'Diced tomatoes'), line(2, 'Beans', 'Black beans'), line(3, 'Oats', 'Quick oats')]

describe('shelfMatching (UX review, 15 Nov)', () => {
  it('keeps everything when nothing is typed', () => {
    expect(shelfMatching(shelf, '  ')).toEqual(shelf)
  })

  it('finds food by any part of its food or variety name, ignoring capitals', () => {
    expect(shelfMatching(shelf, 'BEAN').map((one) => one.variety)).toEqual(['Black beans'])
    expect(shelfMatching(shelf, 'quick').map((one) => one.variety)).toEqual(['Quick oats'])
  })

  it('needs every word', () => {
    expect(shelfMatching(shelf, 'can tom').map((one) => one.variety)).toEqual(['Diced tomatoes'])
    expect(shelfMatching(shelf, 'can oats')).toEqual([])
  })

  it('always keeps food already chosen, so it can be taken off', () => {
    expect(shelfMatching(shelf, 'bean', { 3: 1 }).map((one) => one.variety)).toEqual(['Black beans', 'Quick oats'])
  })
})
