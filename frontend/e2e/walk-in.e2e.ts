import { expect, test } from '@playwright/test'
import { logInStaff } from './helpers.ts'

// A first-time walk-in: the card is checked, they take something from the shelf,
// and they get a setup code straight away to book online next time (review S-3).
test('a first walk-in is served and gets a setup code', async ({ page }) => {
  await logInStaff(page, 'Sam')
  await page.goto('/walk-in')
  await page.getByLabel('ID number on their MUN card').fill('202399801')
  await page.getByLabel('Re-enter ID number').fill('202399801')
  await page.getByLabel('No pickup in the old system').check()
  await page.getByRole('button', { name: 'Check the card' }).click()
  await expect(page.getByText('They can be served.')).toBeVisible()

  await page.locator('section.card').first().locator('button.add-button:not([disabled])').first().click()
  await page.getByRole('button', { name: 'Record the walk-in' }).click()
  await expect(page.getByRole('heading', { name: 'Walk-in recorded' })).toBeVisible()

  await page.getByRole('button', { name: 'Give them a setup code now' }).click()
  // The account was made by the walk-in a moment ago and has no password: it's new (UX review B3, 15 Nov).
  await expect(page.getByText('New account made')).toBeVisible()
  await expect(page.getByText('Their old password keeps working')).toHaveCount(0)
  await expect(page.locator('.code-box .code')).toHaveText(/^[A-Z0-9]{4}-[A-Z0-9]{4}$/)
})
