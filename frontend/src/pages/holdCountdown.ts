import { useEffect, useState } from 'react'

// The 10-minute countdown on the food page, split out of ChooseFood.tsx (review M3, 15 Nov). Unchanged.

/** Seconds left, counted down once a second from what the server said. Calls timeUp at 0. */
export function useCountdown(fromServer: number, timeUp: () => void): number {
  const [left, setLeft] = useState(fromServer)
  useEffect(() => {
    const started = Date.now()
    const timer = setInterval(() => {
      const now = Math.max(0, fromServer - Math.floor((Date.now() - started) / 1000))
      setLeft(now)
      if (now === 0) {
        clearInterval(timer)
        timeUp()
      }
    }, 1000)
    return () => clearInterval(timer)
  }, [fromServer, timeUp])
  return left
}

/**
 * What a screen reader says about the time left. It changes only a few times
 * (at the start, then at 5, 2 and 1 minutes left), so it's read only then.
 */
export function timeLeftToSay(seconds: number, holdMinutes: number): string {
  if (seconds <= 60) return 'Less than 1 minute left to book.'
  if (seconds <= 120) return 'Less than 2 minutes left to book.'
  if (seconds <= 300) return 'Less than 5 minutes left to book.'
  return `We'll hold your time for ${holdMinutes} minutes while you choose.`
}

/** 125 seconds as "2:05". */
export function asMinutes(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
}
