import { useEffect, useId, useRef } from 'react'

/**
 * "Are you still there?" (idle release, 18 Nov): shown when the student has done
 * nothing for a while, before their held time is let go. The browser's own <dialog>,
 * like "Ready to book?". Escape or a tap outside count as "I'm still here" too:
 * either way, someone is there.
 *
 * An alert dialog, so a screen reader reads it out as soon as it opens. The seconds
 * aren't a live region: they'd be read every second.
 */
export function StillHere({ when, seconds, onStillHere }: { when: string; seconds: number; onStillHere: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useId()
  const words = useId()

  useEffect(() => {
    const box = dialog.current
    if (box && !box.open) box.showModal()
  }, [])

  return (
    <dialog
      ref={dialog}
      className="confirm-dialog still-here"
      role="alertdialog"
      aria-labelledby={title}
      aria-describedby={words}
      onCancel={(event) => {
        event.preventDefault()
        onStillHere()
      }}
      onClick={(event) => {
        if (event.target === dialog.current) onStillHere()
      }}
    >
      <div className="confirm-body">
        <h2 id={title}>Are you still there?</h2>
        <p id={words}>
          Your time, <strong>{when}</strong>, will be released in{' '}
          <strong className="time-short">{seconds} s</strong> so another student can book it.
        </p>
        <div className="confirm-actions">
          {/* oxlint-disable-next-line jsx-a11y/no-autofocus -- the one thing to do here */}
          <button type="button" autoFocus onClick={onStillHere}>
            I'm still here
          </button>
        </div>
      </div>
    </dialog>
  )
}
