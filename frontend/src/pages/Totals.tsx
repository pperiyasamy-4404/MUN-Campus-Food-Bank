import type { Shown, TotalsPage } from '../api.ts'
import { useMe } from '../me.ts'
import { showDate } from '../time.ts'
import { CoordinatorNav } from './CoordinatorParts.tsx'
import { useStaffData } from './coordinatorTools.ts'
import { PageHeading } from '../PageHeading.tsx'
import { Loading } from '../ui/Loading.tsx'
import { Empty } from '../ui/Empty.tsx'

// Weekly totals for the coordinator (P12): only numbers, by week. Any number
// from 1 to 4 arrives from the server as "fewer than 5", so the page never has
// the real small number to show.

export function Totals() {
  const { forget } = useMe()
  const load = useStaffData<TotalsPage>('/api/totals', 0, forget)

  if (load.state === 'loading') return <Loading shape="rows" />
  if (load.state === 'failed') return <p className="problem">We couldn't load the totals. Please try again in a moment.</p>
  const { weeks } = load.data

  return (
    <div>
      <CoordinatorNav />
      <PageHeading>Weekly totals</PageHeading>
      <p className="lead">
        What each week added up to, Monday to Sunday. A pickup day counts once it's over, at its no-show time. Any number
        from 1 to 4 shows as “fewer than 5”, so nobody can be picked out. Weeks with no bookings and no walk-ins aren't
        listed.
      </p>
      {weeks.length === 0 ? (
        <Empty icon="chart" title="No totals yet">
          They start once the first pickup day is over.
        </Empty>
      ) : (
        <div className="table-scroll">
          <table className="people totals">
            <thead>
              <tr>
                <th scope="col">Week of</th>
                <th scope="col">Bags picked up</th>
                <th scope="col">Walk-ins</th>
                <th scope="col">No-shows</th>
                <th scope="col">Cancelled</th>
                <th scope="col">Food given out</th>
              </tr>
            </thead>
            <tbody>
              {weeks.map((week) => (
                <tr key={week.week_starts_on}>
                  <th scope="row">{showDate(week.week_starts_on)}</th>
                  {/* data-label: on a phone each week is a card, and each number says what it is (UX review, 15 Nov). */}
                  <td data-label="Bags picked up">
                    <Count value={week.picked_up} />
                  </td>
                  <td data-label="Walk-ins">
                    <Count value={week.walk_ins} />
                  </td>
                  <td data-label="No-shows">
                    <Count value={week.no_shows} />
                  </td>
                  <td data-label="Cancelled">
                    <Count value={week.cancelled} />
                  </td>
                  <td data-label="Food given out">
                    {week.items.length === 0 ? (
                      <span className="muted">Nothing</span>
                    ) : (
                      <details>
                        <summary>{week.items.length === 1 ? '1 item' : `${week.items.length} items`}</summary>
                        <ul className="item-totals">
                          {week.items.map((line) => (
                            <li key={line.item}>
                              <span>{line.item}</span>
                              <Count value={line.given_out} />
                            </li>
                          ))}
                        </ul>
                      </details>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function Count({ value }: { value: Shown }) {
  return typeof value === 'number' ? <span className="total">{value}</span> : <span className="muted">{value}</span>
}
