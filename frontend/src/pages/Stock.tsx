import { useEffect, useId, useState } from 'react'
import { useSearchParams } from 'react-router'
import type { StockPage } from '../api.ts'
import { useMe } from '../me.ts'
import { PageHeading } from '../PageHeading.tsx'
import { Loading } from '../ui/Loading.tsx'
import { CheckShelf } from './StockCheck.tsx'
import { FoodListTab } from './StockFoodList.tsx'
import { needsCounting, withVariety, type StockTools } from './stockTools.ts'

// The staff Stock page (I8, R2). Rebuilt 15 Nov from a walk-through of the pages: every
// row had stock buttons, Count it, Edit, Rename, photo buttons and Add a variety at
// once, and adding a category was at the very bottom. Now two tabs, one job each:
// - Check the shelf: the check before booking opens. One line per food, its stock now, its buttons.
// - Food list: adding food, names, photos, tags, hiding, categories.
// Every staff member can do everything here (decided 7 Nov).

type Load = { state: 'loading' } | { state: 'failed' } | { state: 'ready'; page: StockPage }
type Tab = 'check' | 'food'

export function Stock() {
  const { forget } = useMe()
  const [load, setLoad] = useState<Load>({ state: 'loading' })
  const [version, setVersion] = useState(0)
  const [params, setParams] = useSearchParams()
  const tab: Tab = params.get('tab') === 'food' ? 'food' : 'check'
  const [search, setSearch] = useState('')
  const searchBox = useId()

  useEffect(() => {
    let stillWanted = true
    fetch('/api/stock')
      .then(async (response) => {
        if (response.status === 401) return stillWanted && forget()
        if (!response.ok) throw new Error(`The server answered ${response.status}`)
        const page = (await response.json()) as StockPage
        if (stillWanted) setLoad({ state: 'ready', page })
      })
      .catch(() => {
        if (stillWanted) setLoad({ state: 'failed' })
      })
    return () => {
      stillWanted = false
    }
  }, [version, forget])

  if (load.state === 'loading') return <Loading shape="rows" />
  if (load.state === 'failed') return <p className="problem">We couldn't load the stock. Please try again in a moment.</p>

  const { page } = load
  const tools: StockTools = {
    tags: page.tags,
    reload: () => setVersion((old) => old + 1),
    counted: (variety) =>
      setLoad((old) => (old.state === 'ready' ? { state: 'ready', page: withVariety(old.page, variety) } : old)),
    loggedOut: forget,
  }
  const toCheck = page.categories
    .flatMap((category) => category.items.flatMap((item) => item.varieties))
    .filter((variety) => needsCounting(variety, page.last_pickup_ended_at)).length

  function show(next: Tab) {
    setParams(next === 'food' ? { tab: 'food' } : {}, { replace: true })
  }

  return (
    <div className="stock-page">
      <PageHeading>Food and stock</PageHeading>

      <div className="stock-bar">
        <div className="desk-switch stock-tabs" role="group" aria-label="What you're doing">
          {/* The name says the count with a pause, not "Check the shelf9 to check" (UX review, 15 Nov). */}
          <button
            type="button"
            aria-pressed={tab === 'check'}
            aria-label={toCheck > 0 ? `Check the shelf, ${toCheck} to check` : undefined}
            onClick={() => show('check')}
          >
            Check the shelf
            {toCheck > 0 && (
              <span className="due-count" aria-hidden="true">
                {toCheck}
              </span>
            )}
          </button>
          <button type="button" aria-pressed={tab === 'food'} onClick={() => show('food')}>
            Food list
          </button>
        </div>
        <div className="stock-search">
          <label htmlFor={searchBox} className="visually-hidden">
            Search food
          </label>
          <input
            id={searchBox}
            type="search"
            placeholder="Search food, for example oats"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>
      </div>

      {tab === 'check' ? (
        <CheckShelf page={page} tools={tools} search={search} onClearSearch={() => setSearch('')} />
      ) : (
        <FoodListTab page={page} tools={tools} search={search} onClearSearch={() => setSearch('')} />
      )}
    </div>
  )
}
