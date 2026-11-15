import { useState } from 'react'
import { useSearchParams } from 'react-router'
import type { IssuedCode } from '../api.ts'
import { useAccount } from '../me.ts'
import { DeskCard } from '../ui/DeskCard.tsx'
import { StudentCodes } from './SetupCode.tsx'
import { StaffAccounts } from './Volunteers.tsx'

// Accounts (15 Nov, Prakash's choice): students' setup codes and staff accounts in one
// place, so nobody has to remember that volunteers are on the coordinator's last tab.
// Students: the setup code card as before (R1), for any staff member.
// Staff: add a volunteer, new setup codes, coordinator or volunteer, switch off (R3),
// for coordinators only. The server checks that too; the switch only hides it.
// The old addresses (/setup-code, /coordinator/volunteers) bring you here.

const STUDENT_STEPS = ['Check their MUN card', 'Type the number twice', 'Read them the code']

export function Accounts() {
  const account = useAccount()
  const coordinator = account?.kind === 'staff' && account.role === 'coordinator'
  const [params, setParams] = useSearchParams()
  const who = coordinator && params.get('who') === 'staff' ? 'staff' : 'students'
  // The student's code just given: the last step lights up while it's on screen.
  const [issued, setIssued] = useState<IssuedCode | null>(null)

  function show(next: 'students' | 'staff') {
    setIssued(null)
    setParams(next === 'staff' ? { who: 'staff' } : {}, { replace: true })
  }

  return (
    <DeskCard
      icon="key"
      title="Accounts"
      lead={
        who === 'students'
          ? "A setup code for a student's first login, or when they forget their password."
          : 'Volunteers and coordinators. Each has their own login, so the log says who did what.'
      }
      steps={who === 'students' ? STUDENT_STEPS : undefined}
      step={who === 'students' && issued ? 3 : undefined}
      wide={who === 'staff'}
    >
      {coordinator && (
        <div className="desk-switch" role="group" aria-label="Whose accounts">
          <button type="button" aria-pressed={who === 'students'} onClick={() => show('students')}>
            Students
          </button>
          <button type="button" aria-pressed={who === 'staff'} onClick={() => show('staff')}>
            Staff
          </button>
        </div>
      )}
      {who === 'students' ? <StudentCodes issued={issued} onIssued={setIssued} /> : <StaffAccounts />}
    </DeskCard>
  )
}
