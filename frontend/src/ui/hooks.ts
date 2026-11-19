import { startTransition, useEffect, useLayoutEffect, useRef, useState } from 'react'

// Small hooks shared by the pages (13 Nov). Kept out of the component files, so
// the lint rule about fast refresh stays happy.

/** The time now, updated every `every` milliseconds, for live countdowns. */
export function useNow(every = 1000): number {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), every)
    return () => window.clearInterval(timer)
  }, [every])
  return now
}

/** False while the phone or laptop has no internet connection. */
export function useOnline(): boolean {
  const [online, setOnline] = useState(() => (typeof navigator === 'undefined' ? true : navigator.onLine))
  useEffect(() => {
    const on = () => setOnline(true)
    const off = () => setOnline(false)
    window.addEventListener('online', on)
    window.addEventListener('offline', off)
    return () => {
      window.removeEventListener('online', on)
      window.removeEventListener('offline', off)
    }
  }, [])
  return online
}

/** Straight to the top of the page, with no glide. */
export function goToTheTop(): void {
  window.scrollTo({ top: 0, left: 0, behavior: 'instant' })
}

/**
 * A new step on the same page starts at the top, the way a new page does (18 Nov,
 * Prakash: pages opened scrolled to the bottom). Example: Book is pressed at the
 * bottom of Choose your food, and "You're booked!" shows at the top, not the end.
 *
 * step: anything that names the step, like 'food' or 2. Only a change counts, so
 * the page's first showing is left to Layout, and a re-render on the same step
 * (new times every 20 seconds, say) never moves the page.
 * Before the browser paints, so the old place on the page never flashes.
 */
export function useTopOnNewStep(step: string | number): void {
  const shown = useRef(step)
  useLayoutEffect(() => {
    if (shown.current === step) return
    shown.current = step
    goToTheTop()
  }, [step])
}

/**
 * Show the next step the way a new page is shown (19 Nov, Prakash: "the transition
 * works for some buttons and not others"). The old step fades and lifts away and the
 * new one rises in, exactly like changing tab: React's <ViewTransition> in Layout.tsx
 * animates every update made inside a transition, and this makes the step change one.
 *
 * Only for a new step or screen (Check the card, Find the bag, a time kept, Book,
 * Next student), never for small changes on the same screen, like ticking Picked or
 * opening a box: the whole page sliding for those would be tiring at a busy desk.
 * Browsers without view transitions just show the new step. Less movement asked for:
 * no movement (polish.css).
 */
export function nextStep(change: () => void): void {
  startTransition(change)
}

/** True if the person's phone or computer asks for less movement on screen. */
export function prefersLessMotion(): boolean {
  return typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true
}
