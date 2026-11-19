import { useServerData } from '../api.ts'
import logoMark from '../assets/logo-mark-white.png'
import { FOOD_BANK } from '../foodBankInfo.ts'
import { isoWeekday, todayInNewfoundland } from '../time.ts'
import { Icon } from './Icon.tsx'

// weekday: 1 is Monday, 7 is Sunday, like the server's settings.
type WeeklyHours = { weekday: number; day: string; starts: string; ends: string }

/**
 * The footer on every page (15 Nov, Prakash): where the food bank is, its hours, and
 * its email, from its own page on mun.ca. In MUN's dark footer colours.
 *
 * Rebuilt 19 Nov (Prakash: "looks very simple, like a skeleton"): the logo and a line
 * on what the app is for, an icon by each heading, the hours as a list with today
 * marked, and a last line on how the student number is kept. Only facts the app
 * already has: nothing made up about the food bank.
 */
export function SiteFooter() {
  const hours = useServerData<WeeklyHours[]>('/api/pickup-hours')
  const today = isoWeekday(todayInNewfoundland())
  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <section className="footer-brand" aria-label="Campus Food Bank">
          <p className="footer-name">
            <img src={logoMark} alt="" width="64" height="36" />
            Campus Food Bank
          </p>
          <p className="footer-about">Food for MUN students. Book a time online, or walk in during pickup hours.</p>
        </section>

        <section>
          <h2>
            <span className="footer-icon">
              <Icon name="pin" />
            </span>
            Find us
          </h2>
          <p>{FOOD_BANK.room}</p>
          <p className="footer-quiet">{FOOD_BANK.detail}</p>
        </section>

        <section>
          <h2>
            <span className="footer-icon">
              <Icon name="clock" />
            </span>
            Pickup hours
          </h2>
          {hours.state === 'ready' && hours.data.length > 0 && (
            <ul className="footer-hours">
              {hours.data.map((day) => (
                <li key={day.weekday} className={day.weekday === today ? 'is-today' : undefined}>
                  <span className="footer-day">
                    {day.day}
                    {day.weekday === today && <span className="footer-today">Today</span>}
                  </span>
                  <span>
                    {day.starts} to {day.ends}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <h2>
            <span className="footer-icon">
              <Icon name="mail" />
            </span>
            Get in touch
          </h2>
          <p>
            <a href={`mailto:${FOOD_BANK.email}`}>{FOOD_BANK.email}</a>
          </p>
          <p className="footer-quiet">Questions about a booking? Ask at the counter or email us.</p>
        </section>
      </div>

      <div className="site-footer-base">
        <div className="site-footer-base-inner">
          <p>Campus Food Bank · Memorial University of Newfoundland</p>
          <p>Your student number is only kept in a coded form.</p>
        </div>
      </div>
    </footer>
  )
}
