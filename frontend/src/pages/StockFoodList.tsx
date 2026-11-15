import { useEffect, useId, useRef, useState } from 'react'
import type { StockItem, StockPage } from '../api.ts'
import { FoodPhoto } from '../FoodCards.tsx'
import { AddFood, AddVariety, NameBox, NewTag, PhotoEditor, Rename, VarietyEditor } from './StockForms.tsx'
import { foodsAtoZ, pickFood, type StockTools } from './stockTools.ts'

// The Stock page's "Food list" tab (15 Nov, Prakash's choice): a grid of photo cards,
// one per food, A to Z, like the students' booking page. Click a card to edit that
// food in a window of its own: its photo, its name, and each variety's name, tags and Hide.

export function FoodListTab({ page, tools, search }: { page: StockPage; tools: StockTools; search: string }) {
  const [adding, setAdding] = useState(false)
  const [editing, setEditing] = useState<number | null>(null)
  const picking = { search, withHidden: true }
  const food = foodsAtoZ(pickFood(page.categories, { ...picking, isExtra: false }))
  const extras = foodsAtoZ(pickFood(page.categories, { ...picking, isExtra: true }))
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

      <CardGrid title="Food to book" foods={food} onEdit={setEditing} searching={search !== ''} />
      <CardGrid
        title="Extras"
        about="Booked on top of the 13 things, one of each. Students don't see an extra with none left."
        foods={extras}
        onEdit={setEditing}
        searching={search !== ''}
      />

      {empty.length > 0 && search === '' && (
        <section className="empty-categories">
          <h2>Categories with no food yet</h2>
          <ul>
            {empty.map((category) => (
              <li key={category.id}>
                <span>{category.name}</span>
                <Rename tools={tools} path={`/api/categories/${category.id}`} current={category.name} />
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
  foods,
  onEdit,
  searching,
}: {
  title: string
  about?: string
  foods: (StockItem & { category: string })[]
  onEdit: (itemId: number) => void
  searching: boolean
}) {
  if (foods.length === 0 && !searching) return null
  return (
    <section className="food-list-section">
      <h2>{title}</h2>
      {about && <p className="muted">{about}</p>}
      {foods.length === 0 && <p className="muted">Nothing here.</p>}
      <div className="stock-cards">
        {foods.map((item) => {
          const hidden = item.varieties.filter((variety) => !variety.shown).length
          return (
            <button key={item.id} type="button" className="stock-card" onClick={() => onEdit(item.id)}>
              <span className="stock-card-photo">
                <FoodPhoto url={item.photo_url} name="" />
              </span>
              <span className="stock-card-body">
                <span className="stock-card-category">{item.category}</span>
                <strong className="stock-card-name">{item.name}</strong>
                <span className="stock-card-kinds">
                  {item.varieties.length} {item.varieties.length === 1 ? 'variety' : 'varieties'}
                  {hidden > 0 && ` · ${hidden} hidden`}
                </span>
              </span>
              <span className="visually-hidden">: edit</span>
            </button>
          )
        })}
      </div>
    </section>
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
            <h3 className="item-editor-label">Varieties of {item.name}</h3>
            <p className="hint">Tags are saved as soon as you tick them.</p>
            <ul className="variety-editors">
              {item.varieties.map((variety) => (
                <VarietyEditor key={variety.id} tools={tools} variety={variety} />
              ))}
            </ul>
            <AddVariety tools={tools} item={item} />
          </div>
        </div>
      </div>
    </dialog>
  )
}
