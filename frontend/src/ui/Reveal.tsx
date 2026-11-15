import { useEffect, useRef, type ReactNode } from 'react'

/**
 * Something new in a form that opens smoothly, instead of jumping in (15 Nov, Prakash:
 * the old-system question "showed up out of nowhere"). It grows to its height and fades
 * in, then scrolls into view if it's below the screen. With less motion asked for, it
 * just appears. Used for the new-card question on Accounts and the add-food form on Stock.
 */
export function Reveal({ children }: { children: ReactNode }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const timer = setTimeout(() => box.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' }), 320)
    return () => clearTimeout(timer)
  }, [])
  return (
    <div className="reveal" ref={box}>
      <div className="reveal-inner">{children}</div>
    </div>
  )
}
