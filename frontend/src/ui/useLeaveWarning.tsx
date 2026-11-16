import { useEffect, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router'
import { ConfirmDialog } from './ConfirmDialog.tsx'

/**
 * "Leave without saving?" while a form has changes nobody saved (UX review, 15 Nov:
 * two settings changed, a click on Weekly totals, and they were gone).
 *
 * Two ways out of a page are caught: closing or reloading the tab (the browser asks,
 * in its own words), and a click on a link in the app (our own box asks). The app
 * uses <BrowserRouter>, which has no useBlocker, so the link clicks are caught here.
 * Returns the box to put on the page; it's null until someone tries to leave.
 */
export function useLeaveWarning(unsaved: boolean): ReactNode {
  const navigate = useNavigate()
  const [leavingTo, setLeavingTo] = useState<string | null>(null)

  useEffect(() => {
    if (!unsaved) return
    function beforeUnload(event: BeforeUnloadEvent) {
      event.preventDefault()
    }
    function click(event: MouseEvent) {
      // A new tab, or a click that isn't a plain left click, leaves this page alone.
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) {
        return
      }
      const link = (event.target as Element | null)?.closest?.('a[href]')
      if (!(link instanceof HTMLAnchorElement) || link.target === '_blank' || link.origin !== window.location.origin) return
      const to = link.pathname + link.search + link.hash
      if (to === window.location.pathname + window.location.search + window.location.hash) return
      event.preventDefault()
      // Before React Router's own click handler on the link, which would navigate.
      event.stopPropagation()
      setLeavingTo(to)
    }
    window.addEventListener('beforeunload', beforeUnload)
    document.addEventListener('click', click, true)
    return () => {
      window.removeEventListener('beforeunload', beforeUnload)
      document.removeEventListener('click', click, true)
    }
  }, [unsaved])

  if (leavingTo === null) return null
  return (
    <ConfirmDialog
      title="Leave without saving?"
      yes="Leave without saving"
      no="Stay and save"
      danger
      onYes={() => {
        const to = leavingTo
        setLeavingTo(null)
        navigate(to)
      }}
      onNo={() => setLeavingTo(null)}
    >
      <p>Your changes on this page haven't been saved, so they'll be lost.</p>
    </ConfirmDialog>
  )
}
