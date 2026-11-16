import { useServerData } from '../api.ts'
import { FOOD_BANK } from '../foodBankInfo.ts'

type WeeklyHours = { weekday: number; day: string; starts: string; ends: string }

/**
 * The footer on every page (15 Nov, Prakash): where the food bank is, its hours, and
 * its email, from its own page on mun.ca. Short on purpose, in MUN's dark footer colours.
 */
export function SiteFooter() {
  const hours = useServerData<WeeklyHours[]>('/api/pickup-hours')
  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <section>
          <h2>Location</h2>
          <p>
            {FOOD_BANK.room}
            <br />
            {FOOD_BANK.detail}
          </p>
        </section>
        <section>
          <h2>Hours</h2>
          {hours.state === 'ready' && hours.data.length > 0 && (
            <ul>
              {hours.data.map((day) => (
                <li key={day.weekday}>
                  {day.day}s, {day.starts} to {day.ends}
                </li>
              ))}
            </ul>
          )}
        </section>
        <section>
          <h2>Contact</h2>
          <p>
            <a href={`mailto:${FOOD_BANK.email}`}>{FOOD_BANK.email}</a>
          </p>
        </section>
      </div>
    </footer>
  )
}
