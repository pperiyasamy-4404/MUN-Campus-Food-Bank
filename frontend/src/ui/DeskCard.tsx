import type { ReactNode } from 'react'
import { PageHeading } from '../PageHeading.tsx'
import { LineIcon, type LineShape } from './LineIcon.tsx'

/**
 * A staff task as one card in the middle (15 Nov, Prakash: "I liked the setup code
 * interface really well"): a round icon, the title, one line on what it's for, and
 * the steps, with the one you're on lit up. Hand over, Walk-in and Accounts use it.
 *
 * step: which step you're on, from 1. Steps before it show a tick.
 * wide: room for food cards or a list, while that part is on screen.
 */
export function DeskCard({
  icon,
  title,
  lead,
  steps,
  step,
  wide = false,
  children,
}: {
  icon: LineShape
  title: string
  lead: ReactNode
  steps?: string[]
  step?: number
  wide?: boolean
  children: ReactNode
}) {
  return (
    <div className="auth desk">
      <section className={wide ? 'auth-card desk-card desk-card-wide' : 'auth-card desk-card'}>
        <span className="auth-badge" aria-hidden="true">
          <LineIcon shape={icon} />
        </span>
        <PageHeading>{title}</PageHeading>
        <p className="auth-lead">{lead}</p>
        {steps && (
          <ol className="steps-strip desk-steps" aria-label="Steps">
            {steps.map((words, index) => {
              const number = index + 1
              const state = step === undefined ? undefined : number < step ? 'is-done' : number === step ? 'is-current' : 'is-later'
              return (
                <li key={words} className={state} aria-current={number === step ? 'step' : undefined}>
                  {words}
                </li>
              )
            })}
          </ol>
        )}
        {children}
      </section>
    </div>
  )
}

/** The end of a task: a tick that draws itself, what happened, and what's next. */
export function DeskDone({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="desk-done" role="status">
      <svg className="booked-tick" viewBox="0 0 56 56" aria-hidden="true">
        <circle cx="28" cy="28" r="25" />
        <path d="M17 29l7 7 15-16" />
      </svg>
      <h2>{title}</h2>
      {children}
    </div>
  )
}
