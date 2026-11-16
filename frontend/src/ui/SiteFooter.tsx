import { useServerData } from '../api.ts'
import { FOOD_BANK } from '../foodBankInfo.ts'

type WeeklyHours = { weekday: number; day: string; starts: string; ends: string }

/**
 * The footer on every page (15 Nov, Prakash): where the food bank is, its hours, and
 * how to reach it, from its own page on mun.ca. Before this, nothing on the site said
 * where to go or who to ask (UX review, 15 Nov).
 */
export function SiteFooter() {
  const hours = useServerData<WeeklyHours[]>('/api/pickup-hours')
  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <section>
          <h2>Where</h2>
          <p>
            {FOOD_BANK.where}
            <br />
            <strong>{FOOD_BANK.room}</strong>
            <br />
            <span className="site-footer-quiet">{FOOD_BANK.campusMap}</span>
          </p>
        </section>
        <section>
          <h2>Hours</h2>
          {hours.state === 'ready' && hours.data.length > 0 ? (
            <ul>
              {hours.data.map((day) => (
                <li key={day.weekday}>
                  {day.day}s, {day.starts} to {day.ends}
                </li>
              ))}
            </ul>
          ) : (
            <p className="site-footer-quiet">See the pickup days above.</p>
          )}
          <p className="site-footer-quiet">{FOOD_BANK.weather}</p>
        </section>
        <section>
          <h2>Contact</h2>
          <p>
            <a href={`mailto:${FOOD_BANK.email}`}>{FOOD_BANK.email}</a>
          </p>
          <p className="site-footer-quiet">{FOOD_BANK.donations}</p>
        </section>
      </div>
    </footer>
  )
}
