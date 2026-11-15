import { useEffect, useId, useRef } from 'react'
import { Icon } from '../ui/Icon.tsx'
import { onlyIfSaying } from './backupTools.ts'
import type { Line } from './chooseFoodLine.ts'

// Split out of ChooseFood.tsx (review M3, 15 Nov). The extras list since 15 Nov.

/**
 * "Ready to book?" (13 Nov night): the time, the food and the substitutes, once
 * more, with Confirm booking and Go back. The browser's own <dialog>, so Escape
 * or a tap outside means Go back, and the keyboard stays inside it.
 */
export function ConfirmBooking({
  when,
  timeLeft,
  food,
  extras,
  substitutes,
  replaces,
  sending,
  onConfirm,
  onBack,
  onChooseBackups,
}: {
  when: string
  timeLeft: string
  food: (Line & { quantity: number })[]
  // Booked extras, one of each, on top of the food (15 Nov).
  extras: Line[]
  substitutes: Line[]
  replaces: (line: Line) => string[]
  sending: boolean
  onConfirm: () => void
  onBack: () => void
  onChooseBackups: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useId()

  useEffect(() => {
    const box = dialog.current
    if (box && !box.open) box.showModal()
  }, [])

  return (
    <dialog
      ref={dialog}
      className="confirm-dialog"
      aria-labelledby={title}
      // While it's booking, Escape and a tap outside wait for the answer.
      onCancel={(event) => {
        if (sending) event.preventDefault()
      }}
      onClose={onBack}
      onClick={(event) => {
        if (event.target === dialog.current && !sending) dialog.current?.close()
      }}
    >
      <div className="confirm-body">
        <h2 id={title}>Ready to book?</h2>
        <p className="confirm-when">
          <Icon name="calendar" className="hold-icon" />
          <span>
            <strong>{when}</strong>
            <span className="muted"> · still kept for {timeLeft}</span>
          </span>
        </p>

        {food.length > 0 && (
          <>
            <h3>Your food</h3>
            <ul className="confirm-list">
              {food.map((line) => (
                <li key={line.variety.id}>
                  <span>
                    {line.variety.name}
                    {line.quantity > 1 && ` × ${line.quantity}`}
                  </span>
                  <span className="muted">{line.item}</span>
                </li>
              ))}
            </ul>
          </>
        )}

        {substitutes.length > 0 ? (
          <>
            <h3>Your backups: if something runs out, use these, in order</h3>
            <ol className="confirm-list confirm-ranked">
              {substitutes.map((line) => {
                const only = replaces(line)
                return (
                  <li key={line.variety.id}>
                    <span>
                      {line.variety.name}
                      {only.length > 0 && <span className="backup-only"> {onlyIfSaying(only)}</span>}
                    </span>
                    <span className="muted">{line.item}</span>
                  </li>
                )
              })}
            </ol>
          </>
        ) : (
          // No backups (14 Nov, Prakash's idea): said here, in the check they already read,
          // not in a second "Are you sure?" pop-up, with a way straight back to choose some.
          <div className="notice confirm-no-backups">
            <p>
              <strong>No backups chosen.</strong> If something you chose runs out, your bag will be one short.
              Backups take a few seconds and keep your bag full.
            </p>
            {/* The filled button, so the easy tap is choosing backups (14 Nov, Prakash). */}
            <button
              type="button"
              disabled={sending}
              onClick={() => {
                dialog.current?.close()
                onChooseBackups()
              }}
            >
              Choose backups
            </button>
          </div>
        )}

        {/* Last, after the backups (15 Nov, Prakash). */}
        {extras.length > 0 && (
          <>
            <h3>Extras</h3>
            <ul className="confirm-list">
              {extras.map((line) => (
                <li key={line.variety.id}>
                  <span>{line.variety.name}</span>
                  <span className="muted">{line.item}</span>
                </li>
              ))}
            </ul>
          </>
        )}

        <p className="confirm-note">You can still cancel later on your booking page, until booking closes.</p>

        <div className="confirm-actions">
          <button type="button" className="secondary" disabled={sending} onClick={() => dialog.current?.close()}>
            Go back
          </button>
          <button
            type="button"
            className={substitutes.length === 0 ? 'secondary' : undefined}
            disabled={sending}
            aria-busy={sending}
            onClick={onConfirm}
          >
            {sending ? 'Booking...' : substitutes.length === 0 ? 'Book without backups' : 'Confirm booking'}
          </button>
        </div>
      </div>
    </dialog>
  )
}
