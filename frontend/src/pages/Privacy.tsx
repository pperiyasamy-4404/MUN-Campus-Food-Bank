import { useServerData } from '../api.ts'
import { PageHeading } from '../PageHeading.tsx'

// What we keep about students, and for how long (review A2, 15 Nov). The same words
// can go to MUN's privacy office. Every line here is a rule in CONSTRAINTS.md (P2 to
// P13) or the code: change the page when a rule changes. The two numbers come from
// the server, so they stay right if the coordinator changes the setting.

type Numbers = { booking_details_kept_days: number; quiet_account_deleted_after_days: number }

export function Privacy() {
  const numbers = useServerData<Numbers>('/api/privacy')
  const kept = numbers.state === 'ready' ? `${numbers.data.booking_details_kept_days} days` : 'a few months'
  const quiet = numbers.state === 'ready' ? `${numbers.data.quiet_account_deleted_after_days} days` : 'a year'

  return (
    <article className="privacy narrow-wide">
      <PageHeading>What we keep about you</PageHeading>
      <p className="lead">
        As little as we can. We never keep your name, email, phone number or MCP number, and nobody here can see your
        MUN ID number.
      </p>

      <h2>Your MUN ID number</h2>
      <p>
        We don't keep the number itself. We keep a scrambled version of it (a "keyed hash"), made with a secret key
        that only our server has. Without that key, the scrambled version can't be turned back into your number or
        matched to your card.
      </p>

      <h2>Your password</h2>
      <p>
        Also only scrambled, in a way that can't be undone. Nobody can read it, not even the food bank. Please don't use
        your MUN password here.
      </p>

      <h2>Your bookings</h2>
      <p>
        The day and time, the food and backups you chose, and whether you picked up your bag. These details are deleted{' '}
        <strong>{kept}</strong> after the pickup day. After that, only totals are kept, like "62 pickups that week",
        with nothing that leads back to you. A record of what volunteers did with your booking, like handing over your
        bag, is deleted at the same time.
      </p>

      <h2>Your last pickup</h2>
      <p>
        The date of your last pickup, booked or walk-in, stays with your account, because the food bank's 30-day rule
        needs it. While the food bank is moving to this website, a volunteer may also type the date of your last pickup
        from the old paper records.
      </p>

      <h2>Your account</h2>
      <p>
        If you don't pick up for <strong>{quiet}</strong>, your account is deleted, with everything above. You can
        always get a new one at the counter.
      </p>

      <h2>Who sees what</h2>
      <ul>
        <li>
          <strong>Volunteers</strong> see your booking code and your food, never your ID number. At the counter they
          type the number from your MUN card to check it matches your booking, and the screen never shows it back.
        </li>
        <li>
          <strong>The coordinator</strong> sees weekly totals. Any number from 1 to 4 shows as "fewer than 5", so a
          small total can't point to one person.
        </li>
      </ul>

      <h2>On your phone</h2>
      <ul>
        <li>A login cookie, so you stay logged in for 30 days. Log out to remove it.</li>
        <li>
          A cookie that remembers this phone has logged in before, so someone else typing wrong passwords for your
          number can't slow your own phone down. It lasts a year.
        </li>
        <li>
          While you choose food, your list is kept in this browser tab, until you book, log out or close the tab.
        </li>
        <li>"Add to calendar" makes a file on your phone. We don't send reminders and don't see your calendar.</li>
      </ul>

      <h2>Keeping it safe</h2>
      <p>
        Wrong passwords are slowed down, never locked, so nobody can lock you out on purpose. To slow down guessing, a
        scrambled version of the computer's internet address is kept for 15 minutes after a wrong password. Error
        records never include ID numbers or passwords. Backup copies of the database are kept for up to 30 days,
        then deleted.
      </p>
      {/* A "Questions" part with the food bank's contact goes here once we have it
          (taken out on 15 Nov: without an email or office, it pointed nowhere). */}
    </article>
  )
}
