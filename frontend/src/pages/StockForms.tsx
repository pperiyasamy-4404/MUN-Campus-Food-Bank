import { useId, useState, type ChangeEvent, type FormEvent, type ReactNode } from 'react'
import type { StockCategory, StockItem, StockVariety, TagChoice } from '../api.ts'
import { FoodPhoto } from '../FoodCards.tsx'
import { Field, Problem } from '../forms.tsx'
import { useValues } from '../useValues.ts'
import { Reveal } from '../ui/Reveal.tsx'
import { change, shrinkPhoto, uploadPhoto, type StockTools } from './stockTools.ts'
import { useToast } from '../ui/toast.ts'

// The forms on the stock page. Each one sends one change, then asks for the
// page again, so what's on screen is always what's in the database.

/** Dietary tags, as tick boxes (I2). */
function TagChecks({
  tags,
  chosen,
  onChange,
}: {
  tags: TagChoice[]
  chosen: number[]
  onChange: (chosen: number[]) => void
}) {
  if (tags.length === 0) return null
  return (
    <fieldset className="tag-checks">
      <legend>Tags</legend>
      {tags.map((tag) => (
        <label key={tag.id} className="check">
          <input
            type="checkbox"
            checked={chosen.includes(tag.id)}
            onChange={(event) =>
              onChange(event.target.checked ? [...chosen, tag.id] : chosen.filter((id) => id !== tag.id))
            }
          />
          {tag.name}
        </label>
      ))}
    </fieldset>
  )
}

/**
 * A new kind of food, with its first variety. One "+ Add food" at the top of Stock since
 * 15 Nov (Prakash): choose food to book or an extra, and its category, in the form.
 */
export function AddFood({ tools, categories }: { tools: StockTools; categories: StockCategory[] }) {
  const [open, setOpen] = useState(false)
  const [isExtra, setIsExtra] = useState(false)
  const { values, set, clear } = useValues({ category_id: '', name: '', variety: '', on_shelf: '' })
  const [tagIds, setTagIds] = useState<number[]>([])
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})
  const categoryBox = useId()

  if (!open) {
    return (
      <p className="add-food-top">
        <button type="button" className="secondary add-button" onClick={() => setOpen(true)}>
          + Add food
        </button>
      </p>
    )
  }

  async function add(event: FormEvent) {
    event.preventDefault()
    if (values.category_id === '') {
      setProblem('Please fix the boxes marked in red.')
      return setFields({ category_id: 'Choose a category.' })
    }
    const answer = await change(tools, '/api/items', {
      category_id: Number(values.category_id),
      name: values.name,
      is_extra: isExtra,
      // An empty box is sent as -1, so the server's answer is "Type a number from 0 to 999."
      first_variety: { name: values.variety, tag_ids: tagIds, on_shelf: optionalCount(values.on_shelf) },
    })
    if (!answer.ok) {
      setProblem(answer.message)
      return setFields(answer.fields)
    }
    clear()
    setTagIds([])
    setProblem(null)
    setFields({})
    setOpen(false)
    tools.reload()
  }

  return (
    <Reveal>
    <form className="card add-form" onSubmit={add} noValidate autoComplete="off">
      <h3>Add food</h3>
      <Problem message={problem} />
      <div className="desk-switch" role="group" aria-label="What kind of food">
        <button type="button" aria-pressed={!isExtra} onClick={() => setIsExtra(false)}>
          Food to book
        </button>
        <button type="button" aria-pressed={isExtra} onClick={() => setIsExtra(true)}>
          Extra
        </button>
      </div>
      <p className="muted small-print">
        {isExtra
          ? 'Not booked online: students ask for it at the counter, one of each, like bread or eggs.'
          : 'Students choose it when they book.'}
      </p>
      <div className={fields.category_id ? 'field field-wrong' : 'field'}>
        <label htmlFor={categoryBox}>Category</label>
        <select
          id={categoryBox}
          value={values.category_id}
          onChange={(event) => set('category_id')(event.target.value)}
        >
          <option value="">Choose one</option>
          {categories.map((category) => (
            <option key={category.id} value={category.id}>
              {category.name}
            </option>
          ))}
        </select>
        {fields.category_id && <p className="field-error">{fields.category_id}</p>}
      </div>
      <Field
        label="Item"
        hint="The kind of food, like Oats or Canned chicken. Already on the list? Use “Add a variety” under it."
        value={values.name}
        onChange={set('name')}
        error={fields.name}
        required
      />
      <Field
        label="Variety"
        hint="The exact kind, like Quick oats. If there's only one kind, type the item's name again."
        value={values.variety}
        onChange={set('variety')}
        error={fields['first_variety.name']}
        required
      />
      <TagChecks tags={tools.tags} chosen={tagIds} onChange={setTagIds} />
      <Field
        label="How many on the shelf (optional)"
        hint="Leave it empty if nobody will count it: students see In stock."
        type="number"
        inputMode="numeric"
        min={0}
        max={999}
        value={values.on_shelf}
        onChange={set('on_shelf')}
        error={fields['first_variety.on_shelf']}
      />
      <p className="actions">
        <button type="submit">Add</button>
        <button type="button" className="secondary" onClick={() => setOpen(false)}>
          Cancel
        </button>
      </p>
    </form>
    </Reveal>
  )
}

/** Another variety of an item already on the list, like Penne next to Spaghetti. */
export function AddVariety({ tools, itemId, itemName }: { tools: StockTools; itemId: number; itemName: string }) {
  const [open, setOpen] = useState(false)
  const { values, set, clear } = useValues({ name: '', on_shelf: '' })
  const [tagIds, setTagIds] = useState<number[]>([])
  const [problem, setProblem] = useState<string | null>(null)
  const [fields, setFields] = useState<Record<string, string>>({})

  if (!open) {
    return (
      <button type="button" className="link-button" onClick={() => setOpen(true)}>
        + Add a variety of {itemName}
      </button>
    )
  }

  async function add(event: FormEvent) {
    event.preventDefault()
    const answer = await change(tools, `/api/items/${itemId}/varieties`, {
      name: values.name,
      tag_ids: tagIds,
      on_shelf: optionalCount(values.on_shelf),
    })
    if (!answer.ok) {
      setProblem(answer.message)
      return setFields(answer.fields)
    }
    clear()
    setTagIds([])
    setOpen(false)
    tools.reload()
  }

  return (
    <form className="inline-form" onSubmit={add} noValidate autoComplete="off">
      <Problem message={problem} />
      <Field label={`New variety of ${itemName}`} value={values.name} onChange={set('name')} error={fields.name} required />
      <TagChecks tags={tools.tags} chosen={tagIds} onChange={setTagIds} />
      <Field
        label="How many on the shelf (optional)"
        hint="Leave it empty if nobody will count it: students see In stock."
        type="number"
        inputMode="numeric"
        min={0}
        max={999}
        value={values.on_shelf}
        onChange={set('on_shelf')}
        error={fields.on_shelf}
      />
      <p className="actions">
        <button type="submit">Add</button>
        <button type="button" className="secondary" onClick={() => setOpen(false)}>
          Cancel
        </button>
      </p>
    </form>
  )
}

/** Tags, hide or show, and the name, of one variety. */
export function VarietyEditor({ tools, variety }: { tools: StockTools; variety: StockVariety }) {
  const [tagIds, setTagIds] = useState(variety.tag_ids)
  const [name, setName] = useState(variety.name)
  const [problem, setProblem] = useState<string | null>(null)

  async function run(path: string, body: object = {}, method: 'POST' | 'PUT' | 'PATCH' = 'POST') {
    const answer = await change(tools, path, body, method)
    if (!answer.ok) {
      return setProblem(answer.fields.name ?? answer.message)
    }
    setProblem(null)
    tools.reload()
  }

  return (
    <div className="editor">
      <Problem message={problem} />
      <TagChecks tags={tools.tags} chosen={tagIds} onChange={setTagIds} />
      <p className="actions">
        <button type="button" className="secondary" onClick={() => run(`/api/varieties/${variety.id}/tags`, { tag_ids: tagIds }, 'PUT')}>
          Save tags
        </button>
        {variety.shown ? (
          <button type="button" className="secondary" onClick={() => run(`/api/varieties/${variety.id}/hide`)}>
            Hide: we don't get this any more
          </button>
        ) : (
          <button type="button" className="secondary" onClick={() => run(`/api/varieties/${variety.id}/show`)}>
            Show again
          </button>
        )}
      </p>
      <form
        className="rename"
        onSubmit={(event) => {
          event.preventDefault()
          void run(`/api/varieties/${variety.id}`, { name }, 'PATCH')
        }}
      >
        <Field label="Fix the name" value={name} onChange={setName} />
        <button type="submit" className="secondary">
          Save name
        </button>
      </form>
    </div>
  )
}

/** Fix the name of an item or a category. Bookings show the new name, because they point to the row. */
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
      <Problem message={problem} />
      <Field label={`New name for ${current}`} value={name} onChange={setName} />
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

/** New categories and tags. Any staff member can add them (decided 7 Nov). */
export function CategoriesAndTags({ tools }: { tools: StockTools }) {
  return (
    <section className="card">
      <h2 className="in-card">Categories and tags</h2>
      <p className="muted">Check the list first, so there's only one of each.</p>
      <div className="two-forms">
        <AddName tools={tools} path="/api/categories" label="New category" example="like Snacks" />
        <AddName tools={tools} path="/api/tags" label="New tag" example="like Vegan" />
      </div>
      {tools.tags.length > 0 && (
        <p className="muted">Tags now: {tools.tags.map((tag) => tag.name).join(', ')}</p>
      )}
    </section>
  )
}

function AddName({ tools, path, label, example }: { tools: StockTools; path: string; label: string; example: string }) {
  const [name, setName] = useState('')
  const [problem, setProblem] = useState<string | null>(null)

  async function add(event: FormEvent) {
    event.preventDefault()
    const answer = await change(tools, path, { name })
    if (!answer.ok) return setProblem(answer.fields.name ?? answer.message)
    setName('')
    setProblem(null)
    tools.reload()
  }

  return (
    <form onSubmit={add} noValidate autoComplete="off">
      <Field label={label} hint={example} value={name} onChange={setName} error={problem ?? undefined} />
      <button type="submit" className="secondary">
        Add
      </button>
    </form>
  )
}

/** The item's photo on the Stock page: add, change or remove it. Students see it on the food cards. */
export function ItemPhotoEditor({ tools, item, children }: { tools: StockTools; item: StockItem; children: ReactNode }) {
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
      setProblem('That file is not a photo this browser can read. Try a JPEG or PNG.')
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
      <div className="photo-editor-actions">
        {children}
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
      </div>
      {problem && <p className="field-error">{problem}</p>}
    </div>
  )
}

/** An empty box means no number: in stock, and nobody counts it (decided 12 Nov). */
function optionalCount(typed: string): number | null {
  return typed.trim() === '' ? null : Number(typed)
}
