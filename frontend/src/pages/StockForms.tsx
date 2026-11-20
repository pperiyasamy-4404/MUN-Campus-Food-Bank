import { useId, useState, type ChangeEvent, type FormEvent } from 'react'
import type { StockCategory, StockItem, StockVariety } from '../api.ts'
import { FoodPhoto } from '../FoodCards.tsx'
import { Field, Problem } from '../forms.tsx'
import { useValues } from '../useValues.ts'
import { Reveal } from '../ui/Reveal.tsx'
import { Icon } from '../ui/Icon.tsx'
import { change, shrinkPhoto, uploadPhoto, type StockTools } from './stockTools.ts'

// The longest name the server takes, for food, varieties and categories (routes/stock.py NAME_MAX).
const NAME_MAX = 60
import { useToast } from '../ui/toast.ts'

// The forms on the Stock page's Food list tab (rebuilt 15 Nov from Prakash's walk-through:
// one job per tab, nothing piled on every row). Each sends one change, then asks for
// the page again, so what's on screen is always what's in the database.

/** Dietary tags as tick boxes (I2), with "+ New tag" at the end so a missing one can be made here. */
function TagChecks({
  tools,
  chosen,
  onChange,
  disabled = false,
}: {
  tools: StockTools
  chosen: number[]
  onChange: (chosen: number[]) => void
  disabled?: boolean
}) {
  return (
    <fieldset className="tag-checks">
      <legend>Tags</legend>
      {tools.tags.map((tag) => (
        <label key={tag.id} className="check">
          <input
            type="checkbox"
            checked={chosen.includes(tag.id)}
            disabled={disabled}
            onChange={(event) =>
              onChange(event.target.checked ? [...chosen, tag.id] : chosen.filter((id) => id !== tag.id))
            }
          />
          {tag.name}
        </label>
      ))}
      <NewTag tools={tools} onAdded={(id) => onChange([...chosen, id])} />
    </fieldset>
  )
}

/** "+ New tag": a small box that opens in place. The new tag is ticked straight away. */
export function NewTag({ tools, onAdded }: { tools: StockTools; onAdded?: (id: number) => void }) {
  const [open, setOpen] = useState(false)
  const [name, setName] = useState('')
  const [problem, setProblem] = useState<string | null>(null)
  const box = useId()

  if (!open) {
    return (
      <button type="button" className="link-button small" onClick={() => setOpen(true)}>
        + New tag
      </button>
    )
  }

  async function add() {
    const answer = await change<{ id: number }>(tools, '/api/tags', { name })
    if (!answer.ok) return setProblem(answer.fields.name ?? answer.message)
    setName('')
    setProblem(null)
    setOpen(false)
    onAdded?.(answer.data.id)
    tools.reload()
  }

  // Not a <form>: it can sit inside the Add food form.
  return (
    <span className="new-tag">
      <label htmlFor={box} className="visually-hidden">
        New tag
      </label>
      <input
        id={box}
        value={name}
        placeholder="For example, Vegan"
        autoFocus
        onChange={(event) => setName(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter') {
            event.preventDefault()
            void add()
          }
          if (event.key === 'Escape') setOpen(false)
        }}
      />
      <button type="button" className="secondary" onClick={add}>
        Add tag
      </button>
      <button type="button" className="link-button small" onClick={() => setOpen(false)}>
        Cancel
      </button>
      {problem && <span className="field-error">{problem}</span>}
    </span>
  )
}

/**
 * How a new food's stock is kept. Most food is simply In stock; food shared out
 * exactly (like 6 jars from one donation) gets a number (decided 12 Nov).
 */
function StockChoice({
  counted,
  onCounted,
  onShelf,
  onOnShelf,
  error,
}: {
  counted: boolean
  onCounted: (counted: boolean) => void
  onShelf: string
  onOnShelf: (value: string) => void
  error?: string
}) {
  const name = useId()
  const box = useId()
  return (
    <fieldset className={error ? 'stock-choice field-wrong' : 'stock-choice'}>
      <legend>Stock</legend>
      <label className="check">
        <input type="radio" name={name} checked={!counted} onChange={() => onCounted(false)} />
        <span>
          <strong>In stock</strong>
          <span className="hint"> Students can book it until it's marked Few left or Out of stock.</span>
        </span>
      </label>
      <label className="check">
        <input type="radio" name={name} checked={counted} onChange={() => onCounted(true)} />
        <span>
          <strong>A set number</strong>
          <span className="hint"> For food shared out exactly. It shows Out of stock once that many are booked.</span>
        </span>
      </label>
      {counted && (
        <p className="stock-choice-number">
          <label htmlFor={box}>Number on the shelf</label>
          <input
            id={box}
            type="number"
            inputMode="numeric"
            min={0}
            max={999}
            value={onShelf}
            autoFocus
            aria-invalid={error ? true : undefined}
            onChange={(event) => onOnShelf(event.target.value)}
          />
        </p>
      )}
      {error && <p className="field-error">{error}</p>}
    </fieldset>
  )
}

/** The number to send: null for In stock, or what was typed (-1 if nothing, so the server says why). */
function stockToSend(counted: boolean, onShelf: string): number | null {
  if (!counted) return null
  return onShelf.trim() === '' ? -1 : Number(onShelf)
}

const NEW_CATEGORY = 'new'

/**
 * A new kind of food with its first variety. The category list ends with
 * "+ New category", so a category is made where it's needed (15 Nov, Prakash).
 */
export function AddFood({
  tools,
  categories,
  onClose,
}: {
  tools: StockTools
  categories: StockCategory[]
  onClose: () => void
}) {
  const [isExtra, setIsExtra] = useState(false)
  const { values, set, clear } = useValues({ category_id: '', new_category: '', name: '', variety: '', on_shelf: '' })
  const [counted, setCounted] = useState(false)
  const [tagIds, setTagIds] = useState<number[]>([])
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [sending, setSending] = useState(false)
  const categoryBox = useId()
  const toast = useToast()

  function fail(message: string, wrong: Record<string, string>) {
    setProblem(message)
    setFields(wrong)
  }

  async function add(event: FormEvent) {
    event.preventDefault()
    // Every empty box at once, before asking the server.
    const empty: Record<string, string> = {}
    if (values.category_id === '') empty.category_id = 'Choose a category.'
    if (values.category_id === NEW_CATEGORY && values.new_category.trim() === '') empty.new_category = 'Enter the new category.'
    if (values.name.trim() === '') empty.name = 'Enter the item.'
    if (values.variety.trim() === '') empty['first_variety.name'] = 'Enter the variety.'
    if (counted && values.on_shelf.trim() === '') empty['first_variety.on_shelf'] = 'Enter how many are on the shelf.'
    if (Object.keys(empty).length > 0) return fail('Please correct the highlighted fields.', empty)
    setSending(true)
    let categoryId = Number(values.category_id)
    if (values.category_id === NEW_CATEGORY) {
      const made = await change<{ id: number }>(tools, '/api/categories', { name: values.new_category })
      if (!made.ok) {
        setSending(false)
        return fail(made.message, { new_category: made.fields.name ?? made.message })
      }
      // Made: the list now has it, so trying again after a problem below doesn't make it twice.
      categoryId = made.data.id
      set('category_id')(String(categoryId))
      tools.reload()
    }
    const answer = await change(tools, '/api/items', {
      category_id: categoryId,
      name: values.name,
      is_extra: isExtra,
      first_variety: { name: values.variety, tag_ids: tagIds, on_shelf: stockToSend(counted, values.on_shelf) },
    })
    setSending(false)
    if (!answer.ok) return fail(answer.message, answer.fields)
    toast(`${values.name} added`)
    clear()
    setTagIds([])
    setCounted(false)
    setProblem(null)
    setFields({})
    onClose()
    tools.reload()
  }

  return (
    <Reveal>
      <form className="card add-form" onSubmit={add} noValidate autoComplete="off">
        <h2 className="in-card">Add food</h2>
        <Problem message={problem} />

        <div className="desk-switch add-kind" role="group" aria-label="What kind of food">
          <button type="button" aria-pressed={!isExtra} onClick={() => setIsExtra(false)}>
            Food to book
          </button>
          <button type="button" aria-pressed={isExtra} onClick={() => setIsExtra(true)}>
            Extra
          </button>
        </div>
        <p className="hint add-kind-hint">
          {isExtra
            ? 'Like bread or eggs. Students book one of each, on top of their 13 items.'
            : 'Students choose it when they book, as one of their 13 items.'}
        </p>

        <div className="add-grid">
          <div className={fields.category_id ? 'field field-wrong' : 'field'}>
            <label htmlFor={categoryBox}>Category</label>
            <select
              id={categoryBox}
              value={values.category_id}
              onChange={(event) => set('category_id')(event.target.value)}
            >
              <option value="">Choose a category</option>
              {categories.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
              <option value={NEW_CATEGORY}>+ New category</option>
            </select>
            {fields.category_id && <p className="field-error">{fields.category_id}</p>}
          </div>
          {values.category_id === NEW_CATEGORY ? (
            <Field
              label="New category name"
              hint="For example, Snacks."
              value={values.new_category}
              onChange={set('new_category')}
              error={fields.new_category}
              autoFocus
              required
            />
          ) : (
            <span aria-hidden="true" />
          )}
          <Field
            label="Item"
            hint="The kind of food, for example Oats."
            value={values.name}
            onChange={set('name')}
            error={fields.name}
            maxLength={NAME_MAX}
            required
          />
          <Field
            label="Variety"
            hint="The exact product, for example Quick oats. If there is only one, repeat the item."
            value={values.variety}
            onChange={set('variety')}
            error={fields['first_variety.name']}
            maxLength={NAME_MAX}
            required
          />
        </div>
        <p className="hint">Is the item already on the list? Click its card on the Food list and add a variety there instead.</p>

        <TagChecks tools={tools} chosen={tagIds} onChange={setTagIds} />
        <StockChoice
          counted={counted}
          onCounted={setCounted}
          onShelf={values.on_shelf}
          onOnShelf={set('on_shelf')}
          error={fields['first_variety.on_shelf']}
        />

        <p className="actions">
          <button type="submit" disabled={sending} aria-busy={sending}>
            {sending ? 'Adding...' : 'Add food'}
          </button>
          <button type="button" className="secondary" onClick={onClose}>
            Cancel
          </button>
        </p>
      </form>
    </Reveal>
  )
}

/** Another variety of an item already on the list, like Penne next to Spaghetti. */
export function AddVariety({ tools, item }: { tools: StockTools; item: StockItem }) {
  const [open, setOpen] = useState(false)
  const { values, set, clear } = useValues({ name: '', on_shelf: '' })
  const [counted, setCounted] = useState(false)
  const [tagIds, setTagIds] = useState<number[]>([])
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})

  if (!open) {
    return (
      <button type="button" className="secondary add-variety" onClick={() => setOpen(true)}>
        + Add a variety of {item.name}
      </button>
    )
  }

  async function add(event: FormEvent) {
    event.preventDefault()
    const answer = await change(tools, `/api/items/${item.id}/varieties`, {
      name: values.name,
      tag_ids: tagIds,
      on_shelf: stockToSend(counted, values.on_shelf),
    })
    if (!answer.ok) {
      setProblem(answer.message)
      return setFields(answer.fields)
    }
    clear()
    setTagIds([])
    setCounted(false)
    setProblem(null)
    setFields({})
    setOpen(false)
    tools.reload()
  }

  return (
    <form className="inline-form" onSubmit={add} noValidate autoComplete="off">
      <h4>New variety of {item.name}</h4>
      <Problem message={problem} />
      <Field
        label="Variety"
        hint="For example, Steel-cut oats."
        value={values.name}
        onChange={set('name')}
        error={fields.name}
        maxLength={NAME_MAX}
        autoFocus
        required
      />
      <TagChecks tools={tools} chosen={tagIds} onChange={setTagIds} />
      <StockChoice counted={counted} onCounted={setCounted} onShelf={values.on_shelf} onOnShelf={set('on_shelf')} error={fields.on_shelf} />
      <p className="actions">
        <button type="submit">Add variety</button>
        <button type="button" className="secondary" onClick={() => setOpen(false)}>
          Cancel
        </button>
      </p>
    </form>
  )
}

/**
 * A name that can be fixed in place: the box shows the name, and Save appears
 * only once it's changed. Bookings show the new name, because they point to the row.
 */
export function NameBox({ tools, path, current, label }: { tools: StockTools; path: string; current: string; label: string }) {
  const [name, setName] = useState(current)
  const [problem, setProblem] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const box = useId()
  const changed = name.trim() !== current

  async function save(event: FormEvent) {
    event.preventDefault()
    if (!changed) return
    setSaving(true)
    const answer = await change(tools, path, { name }, 'PATCH')
    setSaving(false)
    if (!answer.ok) return setProblem(answer.fields.name ?? answer.message)
    setProblem(null)
    tools.reload()
  }

  return (
    <form className={problem ? 'name-box field-wrong' : 'name-box'} onSubmit={save} noValidate autoComplete="off">
      <label htmlFor={box} className="visually-hidden">
        {label}
      </label>
      {/* 60 characters at most, as the server says, with a count as it gets near (UX review, 15 Nov:
          the limit only showed after pressing Save). */}
      <input
        id={box}
        value={name}
        maxLength={NAME_MAX}
        onChange={(event) => setName(event.target.value)}
        aria-invalid={problem ? true : undefined}
      />
      {name.length > NAME_MAX - 15 && (
        <span className="muted name-count">
          {name.length}/{NAME_MAX}
        </span>
      )}
      {changed && (
        <>
          <button type="submit" className="secondary" disabled={saving}>
            {saving ? 'Saving...' : 'Save name'}
          </button>
          <button type="button" className="link-button small" onClick={() => (setName(current), setProblem(null))}>
            Undo
          </button>
        </>
      )}
      {problem && <p className="field-error">{problem}</p>}
    </form>
  )
}

/**
 * One variety in an item's editor: its name, its tags (saved as soon as a box is
 * ticked), and whether students see it.
 */
export function VarietyEditor({
  tools,
  variety,
  canDelete,
}: {
  tools: StockTools
  variety: StockVariety
  // Not the last variety of a food: a food with none shows nothing. Delete the food instead.
  canDelete: boolean
}) {
  const [tagIds, setTagIds] = useState(variety.tag_ids)
  const [problem, setProblem] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const toast = useToast()

  async function remove() {
    setSaving(true)
    const answer = await change(tools, `/api/varieties/${variety.id}`, {}, 'DELETE')
    setSaving(false)
    if (!answer.ok) return setProblem(answer.message)
    toast(`${variety.name} deleted`, 'info')
    tools.reload()
  }

  async function run(path: string, body: object, method: 'POST' | 'PUT' = 'POST') {
    setSaving(true)
    const answer = await change(tools, path, body, method)
    setSaving(false)
    if (!answer.ok) return setProblem(answer.message)
    setProblem(null)
    tools.reload()
  }

  function retag(chosen: number[]) {
    setTagIds(chosen)
    void run(`/api/varieties/${variety.id}/tags`, { tag_ids: chosen }, 'PUT')
  }

  return (
    <li className={variety.shown ? 'variety-editor' : 'variety-editor variety-hidden'}>
      <div className="variety-editor-name">
        <NameBox tools={tools} path={`/api/varieties/${variety.id}`} current={variety.name} label={`Name of ${variety.name}`} />
        <p className="variety-editor-show">
          {variety.shown ? (
            <button type="button" className="link-button small" disabled={saving} onClick={() => run(`/api/varieties/${variety.id}/hide`, {})}>
              Hide from students
              <span className="visually-hidden"> {variety.name}</span>
            </button>
          ) : (
            <>
              <span className="tag">Hidden from students</span>
              <button type="button" className="link-button small" disabled={saving} onClick={() => run(`/api/varieties/${variety.id}/show`, {})}>
                Show again
                <span className="visually-hidden"> {variety.name}</span>
              </button>
            </>
          )}
          {canDelete && !deleting && (
            <button type="button" className="link-button small" disabled={saving} onClick={() => setDeleting(true)}>
              Delete
              <span className="visually-hidden"> {variety.name}</span>
            </button>
          )}
        </p>
        {deleting && (
          <p className="confirm-delete" role="group" aria-label={`Delete ${variety.name}?`}>
            <span>Delete {variety.name}?</span>
            <button type="button" disabled={saving} onClick={remove}>
              Yes, delete
            </button>
            <button type="button" className="link-button small" onClick={() => setDeleting(false)}>
              Cancel
            </button>
          </p>
        )}
      </div>
      <TagChecks tools={tools} chosen={tagIds} onChange={retag} disabled={saving} />
      {problem && <p className="field-error">{problem}</p>}
    </li>
  )
}

/** Which category a food is in. Choosing another moves it there at once (15 Nov, for Canned). */
export function CategoryChoice({
  tools,
  item,
  categories,
  current,
}: {
  tools: StockTools
  item: StockItem
  categories: StockCategory[]
  current: number | undefined
}) {
  const [problem, setProblem] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const box = useId()
  const toast = useToast()

  async function move(categoryId: number) {
    setSaving(true)
    const answer = await change(tools, `/api/items/${item.id}/category`, { category_id: categoryId }, 'PUT')
    setSaving(false)
    if (!answer.ok) return setProblem(answer.message)
    setProblem(null)
    toast(`${item.name} moved to ${categories.find((category) => category.id === categoryId)?.name}`)
    tools.reload()
  }

  return (
    <div className={problem ? 'field field-wrong category-choice' : 'field category-choice'}>
      <label htmlFor={box} className="item-editor-label">
        Category
      </label>
      <select id={box} value={current ?? ''} disabled={saving} onChange={(event) => void move(Number(event.target.value))}>
        {categories.map((category) => (
          <option key={category.id} value={category.id}>
            {category.name}
          </option>
        ))}
      </select>
      {problem && <p className="field-error">{problem}</p>}
    </div>
  )
}

/** Delete a category with no food in it. The server refuses one that still has food. */
export function DeleteCategory({ tools, category }: { tools: StockTools; category: StockCategory }) {
  const [problem, setProblem] = useState<string | null>(null)
  const toast = useToast()

  async function remove() {
    const answer = await change(tools, `/api/categories/${category.id}`, {}, 'DELETE')
    if (!answer.ok) return setProblem(answer.message)
    toast(`${category.name} deleted`, 'info')
    tools.reload()
  }

  return (
    <>
      <button type="button" className="link-button small" onClick={remove}>
        Delete<span className="visually-hidden"> {category.name}</span>
      </button>
      {problem && <span className="field-error">{problem}</span>}
    </>
  )
}

/**
 * Delete a whole food, like one added by mistake (15 Nov, Prakash). Asks first.
 * Food that was booked before is kept for the old records, but is gone from the app.
 */
export function DeleteFood({ tools, item, onDeleted }: { tools: StockTools; item: StockItem; onDeleted: () => void }) {
  const [asking, setAsking] = useState(false)
  const [sending, setSending] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const toast = useToast()

  async function remove() {
    setSending(true)
    const answer = await change(tools, `/api/items/${item.id}`, {}, 'DELETE')
    setSending(false)
    if (!answer.ok) return setProblem(answer.message)
    toast(`${item.name} deleted`, 'info')
    onDeleted()
    tools.reload()
  }

  if (!asking) {
    return (
      <button type="button" className="danger" onClick={() => setAsking(true)}>
        <Icon name="warning" className="button-icon" /> Delete {item.name}
      </button>
    )
  }
  return (
    <div className="confirm-delete confirm-delete-food" role="group" aria-label={`Delete ${item.name}?`}>
      <p>
        <strong>Delete {item.name}?</strong> Students won't see it, and it's gone from Stock. Old bookings and the
        weekly totals keep its name.
      </p>
      <button type="button" disabled={sending} aria-busy={sending} onClick={remove}>
        {sending ? 'Deleting...' : `Yes, delete ${item.name}`}
      </button>
      <button type="button" className="secondary" disabled={sending} onClick={() => setAsking(false)}>
        Cancel
      </button>
      {problem && <p className="field-error">{problem}</p>}
    </div>
  )
}

/** Fix the name of a category, from its heading. */
export function Rename({ tools, path, current }: { tools: StockTools; path: string; current: string }) {
  const [open, setOpen] = useState(false)
  const [name, setName] = useState(current)
  const [problem, setProblem] = useState<string | null>(null)

  if (!open) {
    return (
      <button type="button" className="link-button small" onClick={() => setOpen(true)}>
        Rename
      </button>
    )
  }

  async function save(event: FormEvent) {
    event.preventDefault()
    const answer = await change(tools, path, { name }, 'PATCH')
    if (!answer.ok) return setProblem(answer.fields.name ?? answer.message)
    setOpen(false)
    tools.reload()
  }

  return (
    <form className="rename" onSubmit={save}>
      <Field
        label={`New name for ${current}`}
        value={name}
        onChange={setName}
        error={problem ?? undefined}
        maxLength={NAME_MAX}
        autoFocus
      />
      <p className="actions">
        <button type="submit" className="secondary">
          Save name
        </button>
        <button type="button" className="link-button" onClick={() => setOpen(false)}>
          Cancel
        </button>
      </p>
    </form>
  )
}

/** The item's photo: add, change or remove it. Students see it on the food cards. */
export function PhotoEditor({ tools, item }: { tools: StockTools; item: StockItem }) {
  const [sending, setSending] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)
  const box = useId()
  const toast = useToast()

  async function choose(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setProblem(null)
    setSending(true)
    try {
      const why = await uploadPhoto(tools, item.id, await shrinkPhoto(file))
      if (why) setProblem(why)
      else {
        tools.reload()
        toast(`New photo for ${item.name}`)
      }
    } catch {
      setProblem("This file isn't a photo this browser can read. Please use a JPEG or PNG.")
    }
    setSending(false)
  }

  async function remove() {
    setProblem(null)
    const answer = await change(tools, `/api/items/${item.id}/photo`, {}, 'DELETE')
    if (!answer.ok) return setProblem(answer.message)
    tools.reload()
    toast(`Photo removed from ${item.name}`, 'info')
  }

  return (
    <div className="photo-editor">
      <FoodPhoto url={item.photo_url} name={item.name} />
      <span className="photo-links">
        <label htmlFor={box} className={sending ? 'photo-button busy' : 'photo-button'}>
          {sending ? 'Saving...' : item.photo_url ? 'Change photo' : 'Add photo'}
        </label>
        <input id={box} type="file" accept="image/*" className="visually-hidden" onChange={choose} disabled={sending} />
        {item.photo_url && (
          <button type="button" className="link-button small" onClick={remove}>
            Remove photo
          </button>
        )}
      </span>
      {problem && <p className="field-error">{problem}</p>}
    </div>
  )
}
