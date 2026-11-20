import { describe, expect, it } from 'vitest'
import { awaySaying, nextMove, SAY_EVERY_MS, WARN_SECONDS, type Moment } from './idleRelease.ts'

// Idle release (18 Nov): what the page does each second while a time is held.
// Times in seconds from when the page showed, held 10 minutes, let go after 3 at first.

const S = 1000

function moment(changes: Partial<Moment>): Moment {
  return { now: 0, letGoAt: 180 * S, minutesEndAt: 600 * S, lastActive: 0, lastSaid: 0, warning: false, saying: false, ...changes }
}

describe('nextMove', () => {
  it('waits while nothing happens and there is time left', () => {
    expect(nextMove(moment({ now: 60 * S }))).toBe('wait')
  })

  it('tells the server at most once a minute while the student uses the page', () => {
    expect(nextMove(moment({ now: 30 * S, lastActive: 25 * S }))).toBe('wait')
    expect(nextMove(moment({ now: SAY_EVERY_MS, lastActive: 25 * S }))).toBe('say still here')
  })

  it('tells the server straight away when a tap comes just before the warning', () => {
    expect(nextMove(moment({ now: 156 * S, lastActive: 155 * S, lastSaid: 120 * S }))).toBe('say still here')
  })

  it(`warns ${WARN_SECONDS} seconds before, when nothing happened since it last told the server`, () => {
    expect(nextMove(moment({ now: (180 - WARN_SECONDS - 1) * S }))).toBe('wait')
    expect(nextMove(moment({ now: (180 - WARN_SECONDS) * S }))).toBe('warn')
  })

  it('lets go at the end, if nobody pressed "I\'m still here"', () => {
    expect(nextMove(moment({ now: 180 * S, warning: true }))).toBe('let go')
  })

  it('counts only the button once the warning shows, not a mouse moving by', () => {
    expect(nextMove(moment({ now: 170 * S, lastActive: 169 * S, warning: true }))).toBe('warn')
  })

  it('waits for the server while a "still here" is on its way', () => {
    expect(nextMove(moment({ now: 181 * S, saying: true }))).toBe('wait')
  })

  it('leaves the end of the 10 minutes to the countdown bar', () => {
    expect(nextMove(moment({ now: 590 * S, letGoAt: 600 * S }))).toBe('wait')
    expect(nextMove(moment({ now: 600 * S, letGoAt: 600 * S, lastActive: 599 * S }))).toBe('wait')
  })
})

describe('awaySaying', () => {
  it('says how long they were away', () => {
    expect(awaySaying(3)).toBe('You were inactive for 3 minutes, so your time was released.')
    expect(awaySaying(1)).toBe('You were inactive for 1 minute, so your time was released.')
  })
})
