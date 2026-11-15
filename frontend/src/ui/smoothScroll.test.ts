// Smooth mouse-wheel scrolling (15 Nov): the small sums behind it.
import { describe, expect, it } from 'vitest'
import { isMouseWheel, nextPosition, wheelPixels } from './smoothScroll.ts'

describe('smooth scrolling', () => {
  it('smooths a mouse wheel, and leaves a trackpad alone', () => {
    expect(isMouseWheel(100, 0)).toBe(true) // a notch in Chrome or Edge on Windows
    expect(isMouseWheel(-120, 0)).toBe(true)
    expect(isMouseWheel(3, 1)).toBe(true) // Firefox counts lines
    expect(isMouseWheel(4.5, 0)).toBe(false) // a trackpad: small, uneven steps
  })

  it('turns lines and pages into pixels', () => {
    expect(wheelPixels(100, 0, 800)).toBe(100)
    expect(wheelPixels(3, 1, 800)).toBe(120)
    expect(wheelPixels(1, 2, 800)).toBe(800)
  })

  it('glides a share of the way each frame, and stops when it is close', () => {
    expect(nextPosition(0, 100, 1000 / 60)).toBeCloseTo(12)
    // A 144 Hz screen moves less per frame, so the glide takes the same time.
    expect(nextPosition(0, 100, 1000 / 144)).toBeLessThan(12)
    expect(nextPosition(99.7, 100, 1000 / 60)).toBe(100)
    expect(nextPosition(500, 300, 1000 / 60)).toBeCloseTo(476)
  })

  it('arrives in about a third of a second', () => {
    let at = 0
    let frames = 0
    while (at !== 100 && frames < 120) {
      at = nextPosition(at, 100, 1000 / 60)
      frames += 1
    }
    expect(frames).toBeGreaterThan(10)
    expect(frames).toBeLessThan(45)
  })
})
