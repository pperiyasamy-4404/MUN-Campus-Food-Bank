import { expect, test } from '@playwright/test'
import { logInStudent } from './helpers.ts'

// A student books next Monday on their phone: a time, two foods, a backup, Book.
test('a student books a time and food, and gets a code', async ({ page }) => {
  await logInStudent(page, '202300005')
  await page.goto('/book')

  await page.locator('button.slot-button:not([disabled])').first().click()
  await expect(page.getByRole('heading', { name: 'Choose your food' })).toBeVisible()
  await page.locator('button.add-button').nth(0).click()
  await page.locator('button.add-button').nth(1).click()
  await page.getByRole('button', { name: /^Backups/ }).click()
  await page.locator('button.backup-add').first().click()

  await page.locator('.book-bar button').click()
  const check = page.getByRole('dialog', { name: 'Ready to book?' })
  await expect(check).toBeVisible()
  await check.getByRole('button', { name: 'Confirm booking' }).click()

  await expect(page.getByRole('heading', { name: "You're booked!" })).toBeVisible()
  await expect(page.locator('.code-box .code')).toHaveText(/^[A-Z0-9]{3}$/)
  await expect(page.locator('.booked-list').first().locator('li')).toHaveCount(2)
})
