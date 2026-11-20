import type { ReactNode } from 'react'
import { Icon, type IconName } from './Icon.tsx'

/**
 * A card that says where the student stands, when there's nothing to choose (19 Nov):
 * online booking paused, or no booking in progress. An icon in a circle, a title,
 * then what it means and what they can do. Before, the paused message was one line
 * at the top of an empty page (Prakash: "this does not look good").
 */
export function StatusCard({
  icon,
  title,
  tone = 'plain',
  children,
}: {
  icon: IconName
  title: string
  tone?: 'plain' | 'warning'
  children: ReactNode
}) {
  return (
    <section className={`status-card status-card-${tone}`} role="status">
      <span className="status-card-icon" aria-hidden="true">
        <Icon name={icon} />
      </span>
      <div className="status-card-body">
        <h2 className="status-card-title">{title}</h2>
        {children}
      </div>
    </section>
  )
}
