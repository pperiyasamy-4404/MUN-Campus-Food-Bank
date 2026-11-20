import { useEffect, useId, useRef, useState } from 'react'
import type { StockCategory, StockItem, StockPage } from '../api.ts'
import { FoodPhoto } from '../FoodCards.tsx'
import {
  AddFood,
  AddVariety,
  CategoryChoice,
  NameBox,
  DeleteCategory,
  DeleteFood,
  NewTag,
  PhotoEditor,
  Rename,
  VarietyEditor,
} from './StockForms.tsx'
import { pickFood, type StockTools } from './stockTools.ts'
import { NoFoodMatches } from './StockCheck.tsx'

// The Stock page's "Food list" tab (15 Nov, Prakash's choice): photo cards, one per
// food, under their category (Breakfast, Canned...), like the students' booking page.
// Click a card to edit that food in a window of its own: its photo, name, category,
// and each variety's name, tags and Hide.

export function FoodListTab({
  page,
  tools,
  search,
  onClearSearch,
}: {
  page: StockPage
  tools: StockTools
  search: string
  onClearSearch: () => void
}) {
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<number | null>(null)
  // In use | Hidden (15 Nov, Prakash): hidden food on its own, so the cards show only food in use.
  const [showing, setShowing] = useState<Showing>('in use')
  const picking = { search, withHidden: true }
  const food = only(showing, pickFood(page.categories, { ...picking, isExtra: false }))
  const extras = only(showing, pickFood(page.categories, { ...picking, isExtra: true }))
  const all = page.categories.flatMap((category) => category.items)
  const inUse = all.filter((item) => item.varieties.some((variety) => variety.shown)).length
  const hidden = all.filter((item) => item.varieties.some((variety) => !variety.shown)).length
  // Categories with nothing in them yet, so they can still be renamed.
  const empty = page.categories.filter((category) => category.items.length === 0)
  // Read from the page each time, so the window shows what the server just saved.
  const open = page.categories.flatMap((category) => category.items).find((item) => item.id === editing)

  return (
    <>
      <div className="food-list-top">
        {!adding && (
          <button type="button" onClick={() => setAdding(true)}>
            + Add food
          </button>
        )}
        <p className="food-list-tags">
          <span className="muted">Tags:</span> {page.tags.map((tag) => tag.name).join(', ') || 'none yet'}{' '}
          <NewTag tools={tools} />
        </p>
      </div>
      {adding && <AddFood tools={tools} categories={page.categories} onClose={() => setAdding(false)} />}

      <div className="desk-switch showing-switch" role="group" aria-label="Which food to show">
        <button type="button" aria-pressed={showing === 'in use'} onClick={() => setShowing('in use')}>
          In use <span className="switch-count">{inUse}</span>
        </button>
        <button type="button" aria-pressed={showing === 'hidden'} onClick={() => setShowing('hidden')}>
          Hidden <span className="switch-count">{hidden}</span>
        </button>
      </div>
      {showing === 'hidden' && (
        <p className="muted">
          Food hidden from students. Open one to show it again, or delete it.
          {hidden === 0 && ' Nothing is hidden right now.'}
        </p>
      )}

      {food.length + extras.length === 0 && search.trim() !== '' ? (
        <NoFoodMatches search={search} onClear={onClearSearch} />
      ) : (
        <>
          <CardGrid title="Food to book" categories={food} onEdit={setEditing} />
          <CardGrid
            title="Extras"
            about="Booked on top of the 13 items, one of each. Extras with none left are hidden from students."
            categories={extras}
            onEdit={setEditing}
          />
        </>
      )}

      {empty.length > 0 && search === '' && showing === 'in use' && (
        <section className="empty-categories">
          <h2>Categories with no food yet</h2>
          <p className="muted">Add food to one with + Add food, or delete it if it isn't needed.</p>
          <ul>
            {empty.map((category) => (
              <li key={category.id}>
                <strong>{category.name}</strong>
                <Rename tools={tools} path={`/api/categories/${category.id}`} current={category.name} />
                <DeleteCategory tools={tools} category={category} />
              </li>
            ))}
          </ul>
        </section>
      )}

      {open && <EditFood key={open.id} item={open} page={page} tools={tools} onClose={() => setEditing(null)} />}
    </>
  )
}

function CardGrid({
  title,
  about,
  categories,
  onEdit,
}: {
  title: string
  about?: string
  categories: StockCategory[]
  onEdit: (itemId: number) => void
}) {
  if (categories.length === 0) return null
  return (
    <section className="food-list-section">
      <h2>{title}</h2>
      {about && <p className="muted">{about}</p>}
      {categories.map((category) => (
        <div className="card-category" key={category.id}>
          <h3 className="check-category-title">{category.name}</h3>
          <div className="stock-cards">
            {category.items.map((item) => (
              <FoodCardButton key={item.id} item={item} onEdit={onEdit} />
            ))}
          </div>
        </div>
      ))}
    </section>
  )
}

/** One food as a photo card. The whole card is a button that opens it for editing. */
function FoodCardButton({ item, onEdit }: { item: StockItem; onEdit: (itemId: number) => void }) {
  const hidden = item.varieties.filter((variety) => !variety.shown).length
  return (
    <button type="button" className="stock-card" onClick={() => onEdit(item.id)}>
      <span className="stock-card-photo">
        <FoodPhoto url={item.photo_url} name="" />
      </span>
      <span className="stock-card-body">
        <strong className="stock-card-name">{item.name}</strong>
        <span className="stock-card-kinds">
          {item.varieties.length} {item.varieties.length === 1 ? 'variety' : 'varieties'}
          {hidden > 0 && ` · ${hidden} hidden`}
        </span>
      </span>
      <span className="visually-hidden">: edit</span>
    </button>
  )
}

/**
 * One food, in a window: the browser's own <dialog>, so Escape or a click outside
 * closes it and the keyboard stays inside. Every change is saved as it's made.
 */
function EditFood({
  item,
  page,
  tools,
  onClose,
}: {
  item: StockItem
  page: StockPage
  tools: StockTools
  onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const title = useId()
  const category = page.categories.find((c) => c.items.some((i) => i.id === item.id))

  useEffect(() => {
    const box = dialog.current
    if (box && !box.open) box.showModal()
  }, [])

  return (
    <dialog
      ref={dialog}
      className="edit-food-dialog"
      aria-labelledby={title}
      onClose={onClose}
      onClick={(event) => {
        if (event.target === dialog.current) dialog.current?.close()
      }}
    >
      <div className="edit-food">
        <header className="edit-food-head">
          <div>
            <p className="stock-card-category">
              {category?.name}
              {item.is_extra && ' · Extra'}
            </p>
            <h2 id={title}>{item.name}</h2>
          </div>
          <button type="button" className="secondary" onClick={() => dialog.current?.close()}>
            Done
          </button>
        </header>

        <div className="edit-food-body">
          <div className="edit-food-photo">
            <PhotoEditor tools={tools} item={item} />
          </div>
          <div className="edit-food-main">
            <div className="item-editor-field">
              <span className="item-editor-label">Name</span>
              <NameBox tools={tools} path={`/api/items/${item.id}`} current={item.name} label="Name" />
            </div>
            <CategoryChoice tools={tools} item={item} categories={page.categories} current={category?.id} />
            <h3 className="item-editor-label">Varieties of {item.name}</h3>
            <p className="hint">Tags are saved as soon as you tick them.</p>
            <ul className="variety-editors">
              {item.varieties.map((variety) => (
                <VarietyEditor key={variety.id} tools={tools} variety={variety} canDelete={item.varieties.length > 1} />
              ))}
            </ul>
            <AddVariety tools={tools} item={item} />
            <div className="delete-food">
              <DeleteFood tools={tools} item={item} onDeleted={() => dialog.current?.close()} />
            </div>
          </div>
        </div>
      </div>
    </dialog>
  )
}

type Showing = 'in use' | 'hidden'

/** In use: food with a variety students can see. Hidden: food with a hidden variety. Empty categories go. */
function only(showing: Showing, categories: StockCategory[]): StockCategory[] {
  const wanted = showing === 'hidden'
  return categories
    .map((category) => ({
      ...category,
      items: category.items.filter((item) => item.varieties.some((variety) => variety.shown !== wanted)),
    }))
    .filter((category) => category.items.length > 0)
}
