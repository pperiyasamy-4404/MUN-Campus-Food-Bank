import { NavLink } from 'react-router'

/** The coordinators' pages (R3). */
export function CoordinatorNav() {
  return (
    <nav className="sub-nav" aria-label="Coordinator">
      <NavLink to="/coordinator" end>
        Pickup days
      </NavLink>
      <NavLink to="/coordinator/totals">Weekly totals</NavLink>
      <NavLink to="/coordinator/settings">Settings</NavLink>
      {/* Staff moved to the Accounts tab on 15 Nov, next to students' setup codes. */}
    </nav>
  )
}
