import { expect, test } from '@playwright/test'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { logInStaff } from './helpers.ts'

const PHOTO = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'backend', 'app', 'sample_photos', 'chips.jpg')

// The Stock page (rebuilt 15 Nov, two tabs): a volunteer checks the shelf, then adds
// food in a category that doesn't exist yet, with a new tag and a set number, edits it
// from its photo card, moves it to Canned, and removes the empty category.
test('a volunteer checks the shelf, and adds and edits food on the Food list', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 }) // a laptop, where Stock is mostly used
  await logInStaff(page, 'Sam')
  await page.goto('/stock')

  // Check the shelf: count one food, mark another In stock.
  const chicken = page.locator('li.check-row', { hasText: 'Chunk chicken' })
  await chicken.getByRole('button', { name: 'Count' }).click()
  await chicken.getByLabel('How many Chunk chicken are on the shelf now?').fill('7')
  await chicken.getByRole('button', { name: 'Save count' }).click()
  await expect(chicken.getByRole('status')).toContainText('Counted:')
  await expect(chicken.locator('.due-badge')).toHaveCount(0) // counted now, so nothing to check

  const crisps = page.locator('li.check-row', { hasText: 'Rice crisps' })
  await crisps.getByRole('button', { name: 'In stock' }).click()
  await expect(crisps.getByRole('status')).toHaveText('Saved: in stock.')
  await expect(crisps.getByRole('button', { name: 'In stock' })).toHaveAttribute('aria-pressed', 'true')

  // Search keeps only what fits.
  await page.getByPlaceholder('Search food, for example oats').fill('oat')
  await expect(page.locator('li.check-row')).toHaveText([/Toasted oat rings/, /Quick oats/, /Steel-cut oats/])
  await page.getByPlaceholder('Search food, for example oats').fill('')

  // Food list: add food in a new category, with a new tag and a set number.
  await page.getByRole('button', { name: 'Food list' }).click()
  await page.getByRole('button', { name: '+ Add food' }).click()
  const form = page.locator('form.add-form')
  await form.getByLabel('Category').selectOption({ label: '+ New category' })
  await form.getByLabel('New category name').fill('Baby food')
  await form.getByLabel('Item').fill('Formula')
  await form.getByLabel('Variety').fill('Infant formula')
  await form.getByRole('button', { name: '+ New tag' }).click()
  await form.getByLabel('New tag').fill('Dairy-free')
  await form.getByRole('button', { name: 'Add tag' }).click()
  await expect(form.getByLabel('Dairy-free')).toBeChecked() // ticked straight away
  await form.getByLabel('A set number').check()
  await form.getByLabel('Number on the shelf').fill('4')
  await form.getByRole('button', { name: 'Add food' }).click()

  // A card for it, under its new category; the card opens a window to edit it.
  const babyFood = page.locator('.card-category', { has: page.getByRole('heading', { name: 'Baby food' }) })
  const card = babyFood.getByRole('button', { name: /Formula/ })
  await expect(card).toContainText('1 variety')
  await card.click()
  const edit = page.getByRole('dialog', { name: 'Formula' })
  await expect(edit.getByLabel('Dairy-free')).toBeChecked()

  // A photo, a new name, a tag ticked (saved at once), hidden, then shown again.
  await edit.getByLabel('Add photo').setInputFiles(PHOTO)
  await expect(edit.locator('.photo-editor img')).toBeVisible()
  await edit.getByLabel('Name of Infant formula').fill('Infant formula powder')
  await edit.getByRole('button', { name: 'Save name' }).click()
  await expect(edit.getByLabel('Name of Infant formula powder')).toBeVisible()
  await edit.getByLabel('Halal').check()
  await edit.getByRole('button', { name: 'Hide from students Infant formula powder' }).click()
  await expect(edit.getByText('Hidden from students')).toBeVisible()
  await edit.getByRole('button', { name: 'Show again Infant formula powder' }).click()
  await expect(edit.getByText('Hidden from students')).toHaveCount(0)

  // Move it to Canned: Baby food is left empty, and can be removed.
  await edit.getByLabel('Category').selectOption({ label: 'Canned' })
  await expect(page.locator('.card-category', { has: page.getByRole('heading', { name: 'Canned' }) })).toContainText('Formula')
  await edit.getByRole('button', { name: 'Done' }).click()
  await expect(edit).toHaveCount(0)
  const empty = page.locator('.empty-categories li', { hasText: 'Baby food' })
  await empty.getByRole('button', { name: 'Remove Baby food' }).click()
  await expect(empty).toHaveCount(0)

  // It's on the shelf check too, with its number.
  await page.getByRole('button', { name: /^Check the shelf/ }).click()
  await page.getByPlaceholder('Search food, for example oats').fill('formula')
  await expect(page.locator('li.check-row', { hasText: 'Infant formula powder' })).toContainText('4 can be booked')
})
