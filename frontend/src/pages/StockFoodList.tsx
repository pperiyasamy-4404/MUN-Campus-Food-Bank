import { useState } from 'react'
import type { StockCategory, StockItem, StockPage } from '../api.ts'
import { FoodPhoto } from '../FoodCards.tsx'
import { AddFood, AddVariety, NameBox, NewTag, PhotoEditor, Rename, VarietyEditor } from './StockForms.tsx'
import { pickFood, tagNames, type StockTools } from './stockTools.ts'

// The Stock page's "Food list" tab (15 Nov): what's on the list, and changing it.
// Each food is one quiet line (photo, name, its varieties) with one Edit button.
// Edit opens everything about that food in one place: photo, names, tags, hide.

export function FoodListTab({ page, tools, search }: { page: StockPage; tools: StockTools; search: string }) {
  const [adding, setAdding] = useState(false)
  const [open, setOpen] = useState<number | null>(null)
  const picking = { search, withHidden: true }
  const food = pickFood(page.categories, { ...picking, isExtra: false })
  const extras = pickFood(page.categories, { ...picking, isExtra: true })
  // Categories with nothing in them yet, so they can still be renamed (and food added to them).
  const empty = page.categories.filter((category) => category.items.length === 0)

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

      <FoodSection title="Food to book" categories={food} tools={tools} open={open} onOpen={setOpen} searching={search !== ''} />
      <FoodSection
        title="Extras"
        about="Booked on top of the 13 things, one of each. Students don't see an extra with none left."
        categories={extras}
        tools={tools}
        open={open}
        onOpen={setOpen}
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
    </>
  )
}

function FoodSection({
  title,
  about,
  categories,
  tools,
  open,
  onOpen,
  searching,
}: {
  title: string
  about?: string
  categories: StockCategory[]
  tools: StockTools
  open: number | null
  onOpen: (itemId: number | null) => void
  searching: boolean
}) {
  if (categories.length === 0 && !searching) return null
  return (
    <section className="food-list-section">
      <h2>{title}</h2>
      {about && <p className="muted">{about}</p>}
      {categories.length === 0 && <p className="muted">Nothing here.</p>}
      {categories.map((category) => (
        <article className="card food-list-card" key={category.id}>
          <header className="card-header">
            <h3>{category.name}</h3>
            <Rename tools={tools} path={`/api/categories/${category.id}`} current={category.name} />
          </header>
          <ul className="food-list">
            {category.items.map((item) => (
              <FoodLine
                key={item.id}
                item={item}
                tools={tools}
                open={open === item.id}
                onOpen={(on) => onOpen(on ? item.id : null)}
              />
            ))}
          </ul>
        </article>
      ))}
    </section>
  )
}

function FoodLine({
  item,
  tools,
  open,
  onOpen,
}: {
  item: StockItem
  tools: StockTools
  open: boolean
  onOpen: (on: boolean) => void
}) {
  return (
    <li className={open ? 'food-line food-line-open' : 'food-line'}>
      <div className="food-line-row">
        <FoodPhoto url={item.photo_url} name={item.name} />
        <div className="food-line-about">
          <strong>{item.name}</strong>
          <p className="food-line-varieties">
            {item.varieties.map((variety, index) => (
              <span key={variety.id} className={variety.shown ? undefined : 'muted'}>
                {index > 0 && ' · '}
                {variety.name}
                {tagNames(tools.tags, variety.tag_ids).length > 0 && (
                  <span className="muted"> ({tagNames(tools.tags, variety.tag_ids).join(', ')})</span>
                )}
                {!variety.shown && ' (hidden)'}
              </span>
            ))}
          </p>
        </div>
        <button type="button" className="secondary" aria-expanded={open} onClick={() => onOpen(!open)}>
          {open ? 'Done' : 'Edit'}
          <span className="visually-hidden"> {item.name}</span>
        </button>
      </div>

      {open && (
        <div className="item-editor">
          <div className="item-editor-photo">
            <PhotoEditor tools={tools} item={item} />
          </div>
          <div className="item-editor-main">
            <div className="item-editor-field">
              <span className="item-editor-label">Item name</span>
              <NameBox tools={tools} path={`/api/items/${item.id}`} current={item.name} label="Item name" />
            </div>
            <h4 className="item-editor-label">Varieties</h4>
            <p className="hint">Names are saved with Save name. Tags are saved as soon as you tick them.</p>
            <ul className="variety-editors">
              {item.varieties.map((variety) => (
                <VarietyEditor key={variety.id} tools={tools} variety={variety} />
              ))}
            </ul>
            <AddVariety tools={tools} item={item} />
          </div>
        </div>
      )}
    </li>
  )
}
