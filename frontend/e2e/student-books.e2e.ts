import { expect, test } from '@playwright/test'
import { clickWhereItIs, expectAtTheTop, logInStudent, scrollToTheBottom } from './helpers.ts'

// A student books next Monday on their phone: a time, two foods, an extra, a backup, Book.
test('a student books a time and food, and gets a code', async ({ page }) => {
  await logInStudent(page, '202300005')
  await page.goto('/book')

  // Tapped with the page scrolled down: the food opens at its top all the same (18 Nov).
  await scrollToTheBottom(page)
  await clickWhereItIs(page.locator('button.slot-button:not([disabled])'))
  await expect(page.getByRole('heading', { name: 'Choose your food' })).toBeVisible()
  await expectAtTheTop(page)
  await page.locator('button.add-button').nth(0).click()
  await page.locator('button.add-button').nth(1).click()
  // An extra, on top of the food (booked since 15 Nov).
  const extras = page.locator('section.food-section', { has: page.getByRole('heading', { name: 'Extras', exact: true }) })
  await extras.locator('button.add-button').first().click()
  await expect(page.locator('.book-bar button')).toHaveText('Book 2 things + 1 extra')
  await page.getByRole('button', { name: /^Backups/ }).click()
  await page.locator('button.backup-add').first().click()

  await scrollToTheBottom(page)
  await page.locator('.book-bar button').click()
  const check = page.getByRole('dialog', { name: 'Ready to book?' })
  await expect(check).toBeVisible()
  await check.getByRole('button', { name: 'Confirm booking' }).click()

  await expect(page.getByRole('heading', { name: "You're booked!" })).toBeVisible()
  await expectAtTheTop(page)
  await expect(page.locator('.code-box .code')).toHaveText(/^[A-Z0-9]{3}$/)
  await expect(page.locator('.booked-list').first().locator('li')).toHaveCount(2)
  await expect(page.locator('h3:has-text("Extras") + ul.booked-list li')).toHaveCount(1)
})
