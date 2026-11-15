import { prefersLessMotion } from './hooks.ts'

// Smooth mouse-wheel scrolling on every page (15 Nov, Prakash: scrolling felt "hard and
// harsh"). On Windows, each notch of a mouse wheel jumps the page about 100 pixels at
// once. Here a notch moves a target instead, and the page glides to it over about a
// quarter of a second, so several notches in a row become one smooth movement.
//
// Left as the browser does it:
// - trackpads and phones (already smooth, and smoothing them again feels slow);
// - anyone whose device asks for less movement;
// - Ctrl + wheel (zoom), the keyboard, dragging the scroll bar;
// - anything that scrolls by itself, like a list in a window, and the page behind an open window.
// Written here, not taken from a library: it's small, and needs nothing new installed.

/** How much of the way to the target the page moves in one 60 Hz frame. */
const EASE = 0.12

/**
 * A mouse wheel, not a trackpad. A wheel sends whole steps of about 100 pixels
 * (or lines, in Firefox); a trackpad sends many small, uneven ones.
 */
export function isMouseWheel(deltaY: number, deltaMode: number): boolean {
  return deltaMode !== 0 || Math.abs(deltaY) >= 50
}

/** The wheel's step in pixels, whether the browser counted pixels, lines or pages. */
export function wheelPixels(deltaY: number, deltaMode: number, pageHeight: number): number {
  if (deltaMode === 1) return deltaY * 40 // lines
  if (deltaMode === 2) return deltaY * pageHeight // pages
  return deltaY
}

/**
 * Where the page is one frame later: a share of the way to the target, the same
 * share per second on a 60 Hz or a 144 Hz screen. Close enough counts as there.
 * Example: at 0 with the target at 100, one 60 Hz frame later it's at 12.
 */
export function nextPosition(current: number, target: number, frameMs: number): number {
  const share = 1 - Math.pow(1 - EASE, frameMs / (1000 / 60))
  const next = current + (target - current) * share
  return Math.abs(target - next) < 0.5 ? target : next
}

/** Can this element, or one around it, scroll by itself in this direction? Then it should. */
function scrollsByItself(start: EventTarget | null, deltaY: number): boolean {
  for (let node = start instanceof Element ? start : null; node && node !== document.body; node = node.parentElement) {
    if (node.matches('input, select, textarea')) return true
    const { overflowY } = getComputedStyle(node)
    if (overflowY !== 'auto' && overflowY !== 'scroll') continue
    const room = deltaY > 0 ? node.scrollHeight - node.clientHeight - node.scrollTop : node.scrollTop
    if (room > 0) return true
  }
  return false
}

/** Start it, once, for the whole site. */
export function startSmoothScrolling(): void {
  if (typeof window === 'undefined' || prefersLessMotion()) return

  let current = window.scrollY
  let target = current
  let frame = 0
  let lastFrameAt = 0
  // What this code last asked for, to notice when something else moved the page.
  let placed = Math.round(current)

  const lowest = () => document.documentElement.scrollHeight - window.innerHeight

  function stop() {
    cancelAnimationFrame(frame)
    frame = 0
  }

  function step(now: number) {
    // Something else scrolled the page meanwhile (a link, the keyboard, the app itself):
    // that wins, and the glide stops where the page is.
    if (Math.abs(window.scrollY - placed) > 2) {
      current = target = window.scrollY
      return stop()
    }
    current = nextPosition(current, target, lastFrameAt ? now - lastFrameAt : 1000 / 60)
    lastFrameAt = now
    window.scrollTo(0, current)
    placed = Math.round(window.scrollY)
    if (current === target) return stop()
    frame = requestAnimationFrame(step)
  }

  window.addEventListener(
    'wheel',
    (event) => {
      if (event.defaultPrevented || event.ctrlKey || event.shiftKey) return
      if (Math.abs(event.deltaX) > Math.abs(event.deltaY)) return // sideways
      if (!isMouseWheel(event.deltaY, event.deltaMode)) return
      if (document.querySelector('dialog[open]')) return // a window is open: the page behind stays put
      if (scrollsByItself(event.target, event.deltaY)) return
      event.preventDefault()
      if (frame === 0) {
        current = window.scrollY
        target = current
        placed = Math.round(current)
        lastFrameAt = 0
      }
      const distance = wheelPixels(event.deltaY, event.deltaMode, window.innerHeight)
      target = Math.min(Math.max(target + distance, 0), Math.max(lowest(), 0))
      if (frame === 0) frame = requestAnimationFrame(step)
    },
    { passive: false },
  )
}
