import { expect, test } from '@playwright/test'
import { expectAtTheTop, logInStaff, scrollToTheBottom } from './helpers.ts'

// A first-time walk-in: the card is checked, one button records it (they choose
// from the shelf in person since 19 Nov, nothing to tick), and they get a setup
// code straight away to book online next time (review S-3).
test('a first walk-in is served and gets a setup code', async ({ page }) => {
  await logInStaff(page, 'Staff')
  await page.goto('/walk-in')
  await page.getByLabel('ID number on their MUN card').fill('202399801')
  await page.getByLabel('Re-enter ID number').fill('202399801')
  // The old-system question isn't there until the card turns out to be new here (15 Nov).
  await expect(page.getByLabel('No pickup in the old system')).toHaveCount(0)
  await page.getByRole('button', { name: 'Check the card' }).click()
  await expect(page.getByText('This card is new here: one more question.')).toBeVisible()
  await page.getByLabel('No pickup in the old system').check()
  await page.getByRole('button', { name: 'Check the card' }).click()
  await expect(page.getByText('They can be served.')).toBeVisible()
  // No food list, just the limits as a reminder.
  await expect(page.getByText('They choose from the shelf themselves: up to 13 things')).toBeVisible()
  await expect(page.getByPlaceholder('Find food, like beans')).toHaveCount(0)

  // Recorded from lower down: "Walk-in recorded" opens at the top (18 Nov).
  await scrollToTheBottom(page)
  await page.getByRole('button', { name: 'Record the walk-in' }).click()
  // Asked first, since it can't be undone (19 Nov). "Not yet" goes back with nothing saved.
  const confirm = page.getByRole('dialog', { name: 'Record this walk-in?' })
  await expect(confirm).toContainText('Please confirm that the student has collected their food.')
  await expect(confirm).toContainText('their next pickup will be on')
  await confirm.getByRole('button', { name: 'Not yet' }).click()
  await expect(confirm).toHaveCount(0)
  await expect(page.getByText('They can be served.')).toBeVisible()
  await page.getByRole('button', { name: 'Record the walk-in' }).click()
  await page.getByRole('dialog', { name: 'Record this walk-in?' }).getByRole('button', { name: 'Yes, record it' }).click()
  await expect(page.getByRole('heading', { name: 'Walk-in recorded' })).toBeVisible()
  await expectAtTheTop(page)

  await page.getByRole('button', { name: 'Give them a setup code now' }).click()
  // The account was made by the walk-in a moment ago and has no password: it's new (UX review B3, 15 Nov).
  await expect(page.getByText('New account made')).toBeVisible()
  await expect(page.getByText('Their old password keeps working')).toHaveCount(0)
  await expect(page.locator('.code-box .code')).toHaveText(/^[A-Z0-9]{4}-[A-Z0-9]{4}$/)
})


// A student with an account here (they picked up last Monday): no old-system question,
// since their pickups here count, and the 30 days are worked out at once (15 Nov).
test('a walk-in with an account here is not asked about the old system', async ({ page }) => {
  await logInStaff(page, 'Staff')
  await page.goto('/walk-in')
  await page.getByLabel('ID number on their MUN card').fill('202300004')
  await page.getByLabel('Re-enter ID number').fill('202300004')
  await page.getByRole('button', { name: 'Check the card' }).click()

  await expect(page.getByRole('heading', { name: "Can't be served today" })).toBeVisible()
  await expect(page.getByText('Not yet. Their next pickup can be on')).toBeVisible()
  await expect(page.getByText('This card is new here')).toHaveCount(0)
})
