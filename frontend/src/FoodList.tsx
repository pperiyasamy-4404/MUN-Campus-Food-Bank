import { useState } from 'react'
import { useServerData, type Category, type Food } from './api.ts'
import { FoodCard, FoodRow, StockNote } from './FoodCards.tsx'
import { countVarieties, filterFood, type Diet } from './foodFilter.ts'
import { DietFilters } from './ui/DietFilters.tsx'
import { Empty } from './ui/Empty.tsx'
import { Loading } from './ui/Loading.tsx'

/** What's on the shelf this week, as cards with a photo of each item. */
export function FoodList() {
  const food = useServerData<Food>('/api/food')
  const [diets, setDiets] = useState<Diet[]>([])
  // A few foods first, and the rest with a tap (UX review, 15 Nov: every food card made
  // the home page very long on a phone). A filter shows everything that fits.
  const [all, setAll] = useState(false)

  if (food.state === 'loading') {
    return (
      <section>
        <h2>Food you can book</h2>
        <Loading shape="cards" label="Loading food" />
      </section>
    )
  }
  if (food.state === 'failed') {
    return <p className="problem">We couldn't load the food list. Please try again in a moment.</p>
  }

  return (
    <>
      <section>
        <h2>Food you can book</h2>
        <p className="muted">When you book, you can choose up to 13 items, one of each kind. Tap a card for a closer look.</p>
        <DietFilters
          chosen={diets}
          onChange={setDiets}
          showing={countVarieties(filterFood(food.data.bookable, diets))}
          of={countVarieties(food.data.bookable)}
        />
        <FoodGrid
          categories={filterFood(food.data.bookable, diets)}
          empty={diets.length > 0 ? 'No food matches these filters. Try removing one.' : 'No food is listed yet.'}
          limit={all || diets.length > 0 ? undefined : FIRST_FOODS}
        />
        {!all && diets.length === 0 && countItems(food.data.bookable) > FIRST_FOODS && (
          <p className="see-all">
            <button type="button" className="secondary" onClick={() => setAll(true)}>
              See all {countItems(food.data.bookable)} foods
            </button>
          </p>
        )}
      </section>
      <section>
        <h2>Extras</h2>
        <p className="muted">Add these on top of your 13 items. One of each, while supplies last.</p>
        <FoodGrid categories={food.data.extras} empty="No extras right now." />
      </section>
    </>
  )
}

const FIRST_FOODS = 6

function countItems(categories: Category[]): number {
  return categories.reduce((sum, category) => sum + category.items.length, 0)
}

/** Food as cards with photos, for the food to book and the extras. limit: only the first few. */
export function FoodGrid({ categories, empty, limit }: { categories: Category[]; empty: string; limit?: number }) {
  if (categories.length === 0) return <Empty icon="search" title={empty} />
  const items = categories.flatMap((category) => category.items.map((item) => ({ category, item })))
  return (
    <div className="food-grid">
      {items.slice(0, limit).map(({ category, item }) => (
          <FoodCard key={item.id} name={item.name} category={category.name} photoUrl={item.photo_url}>
            {item.varieties.map((variety) => (
              <FoodRow
                key={variety.id}
                name={variety.name}
                tags={variety.tags}
                dim={variety.stock === 0}
                // Extras show their number too since they're booked (15 Nov).
                note={<StockNote stock={variety.stock} fewLeft={variety.few_left} />}
              />
            ))}
          </FoodCard>
      ))}
    </div>
  )
}
