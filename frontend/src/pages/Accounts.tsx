import { DeskCard } from '../ui/DeskCard.tsx'
import { StaffAccounts } from './Volunteers.tsx'

// Accounts (15 Nov, Prakash's choice): staff accounts, for coordinators. Add a volunteer,
// new setup codes, coordinator or volunteer, switch off (R3). The server checks the
// coordinator too; the route only hides it.
// Students' setup codes were here until 19 Nov: their password comes by email now,
// after Link2Feed matches them (L7), so a volunteer has nothing to give them.
// The old addresses (/setup-code, /coordinator/volunteers) bring you here.

export function Accounts() {
  return (
    <DeskCard
      icon="key"
      title="Accounts"
      lead="Volunteers and coordinators. Each has their own login, so the log says who did what."
      wide
    >
      <StaffAccounts />
    </DeskCard>
  )
}
