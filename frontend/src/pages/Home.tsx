import { Link } from 'react-router'
import { FoodList } from '../FoodList.tsx'
import { PickupDayList } from '../PickupDayList.tsx'
import { useAccount } from '../me.ts'
import { showDay } from '../time.ts'
import { PageHeading } from '../PageHeading.tsx'
import logoFull from '../assets/logo-full.png'
import { StudentPickupDays } from './Book.tsx'

export function Home() {
  const account = useAccount()

  // A logged-in student's Pickup days is where they choose a time (19 Nov): the
  // introduction and the food list are for visitors, and Book shows the food.
  if (account?.kind === 'student') {
    return (
      <>
        {account.password_reset_at !== null && (
          // R4: so a student notices if someone else reset their password.
          <p className="notice">
            Your password was reset on {showDay(account.password_reset_at)}. If this wasn't you, please let a volunteer
            at the counter know.
          </p>
        )}
        <StudentPickupDays />
      </>
    )
  }

  return (
    <>
      <section className="hero">
        {/* The logo is the heading (13 Nov): no "Campus Food Bank" in letters next to it.
            The hidden words give the heading its name for screen readers and the tab title. */}
        <PageHeading>
          <img className="logo-full hero-logo" src={logoFull} alt="" width="640" height="409" />
          <span className="visually-hidden">Campus Food Bank</span>
        </PageHeading>
        <div className="hero-text">
        <p>
          Free food for MUN students. Book a pickup time, choose your food, and collect your bag at the counter. All
          times are Newfoundland time.
        </p>
        <p className="actions">
          {account === null && (
            <>
              <Link className="button" to="/login">
                Log in to book
              </Link>
              <Link className="button ghost" to="/password-link">
                First time? Get your password
              </Link>
            </>
          )}
          {account?.kind === 'staff' && (
            <Link className="button" to="/counter">
              Go to the counter
            </Link>
          )}
        </p>
        </div>
      </section>
      <PickupDayList />
      <FoodList />
    </>
  )
}
