import { useEffect, useId, useRef, type ReactNode } from 'react'

/**
 * "Are you sure?", in the app's own box (UX review, 15 Nov). The browser's confirm()
 * looks like a warning from the browser, and on some phones shows the site's address
 * as its title. Escape, a tap outside, or the first button means No.
 *
 * Like "Cancel your booking?" on the Book page, which came first (review S-5a).
 */
export function ConfirmDialog({
  title,
  children,
  yes,
  no = 'Go back',
  danger = false,
  busy = false,
  onYes,
  onNo,
}: {
  title: string
  children: ReactNode
  yes: string
  no?: string
  // The Yes button looks like a delete: for things that can't easily be undone.
  danger?: boolean
  busy?: boolean
  onYes: () => void
  onNo: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const titleId = useId()

  useEffect(() => {
    const box = dialog.current
    if (box && !box.open) box.showModal()
  }, [])

  return (
    <dialog
      ref={dialog}
      className="confirm-dialog"
      aria-labelledby={titleId}
      onCancel={(event) => {
        if (busy) event.preventDefault()
      }}
      onClose={onNo}
      onClick={(event) => {
        if (event.target === dialog.current && !busy) dialog.current?.close()
      }}
    >
      <div className="confirm-body">
        <h2 id={titleId}>{title}</h2>
        {children}
        <div className="confirm-actions">
          <button type="button" className="secondary" disabled={busy} onClick={() => dialog.current?.close()}>
            {no}
          </button>
          <button type="button" className={danger ? 'danger' : undefined} disabled={busy} aria-busy={busy} onClick={onYes}>
            {yes}
          </button>
        </div>
      </div>
    </dialog>
  )
}
