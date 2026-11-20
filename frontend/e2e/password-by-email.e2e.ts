import { expect, test } from '@playwright/test'
import { demoMcp } from './helpers.ts'

// A first password by email (L7, 19 Nov). 202300024 signed up in Link2Feed at the
// counter and has no password here. They type their MUN number and MCP, the link lands in
// the demo's pretend inbox, and the link lets them choose a password and book.
test('a student gets their first password by email, then books', async ({ page }) => {
  await page.goto('/login')
  await page.getByRole('link', { name: 'Set up your password' }).click()
  // The Log in page has an ID number box too: wait until the new page has slid in.
  await expect(page.getByRole('heading', { name: 'Set up your password' })).toBeVisible()
  await page.getByLabel('ID number').fill('202300024')
  await page.getByLabel('MCP number').fill(demoMcp('202300024'))
  await page.getByRole('button', { name: 'Send link' }).click()
  await expect(page.getByText('Check your email')).toBeVisible()
  await expect(page.getByText("We've sent a link to the email address on your food bank record.")).toBeVisible()

  await page.getByRole('link', { name: 'pretend inbox' }).click()
  const email = page.locator('article.pretend-email').first()
  await expect(email).toContainText('Set your Campus Food Bank password')
  await expect(email).toContainText('To student024@example.com')
  await email.getByRole('link', { name: 'Choose your password' }).click()

  await expect(page.getByRole('heading', { name: 'Choose your password' })).toBeVisible()
  // The secret is taken out of the address bar at once.
  await expect.poll(() => new URL(page.url()).hash).toBe('')
  await page.getByLabel('Choose a password').fill('a long demo password')
  await page.getByLabel('Re-enter password').fill('a long demo password')
  await page.getByRole('button', { name: 'Save password and log in' }).click()
  // Pickup days, where a time is chosen, starting with the MCP (19 Nov).
  await expect(page.getByLabel('MCP number')).toBeVisible()
  await expect(page).toHaveURL(/\/$/)
})

// 19 Nov (Prakash, changing L8): numbers that don't match say so, and nothing is sent.
// "Forgot password?" on Log in opens the same page as a reset.
test("numbers that don't match say so", async ({ page }) => {
  await page.goto('/login')
  await page.getByRole('link', { name: 'Forgot password?' }).click()
  await expect(page.getByRole('heading', { name: 'Reset your password' })).toBeVisible()
  await page.getByLabel('ID number').fill('202300025')
  await page.getByLabel('MCP number').fill(demoMcp('202300005'))
  await page.getByRole('button', { name: 'Send link' }).click()
  await expect(page.getByRole('alert')).toContainText("These numbers don't match our records.")

  await page.goto('/pretend-inbox')
  await expect(page.getByText('To student025@example.com')).toHaveCount(0)
})

// A link that's been used, or a made-up one, says so and offers a new one.
test('a used or made-up link offers a new one', async ({ page }) => {
  await page.goto('/set-password#not-a-real-link')
  await page.getByLabel('Choose a password').fill('a long demo password')
  await page.getByLabel('Re-enter password').fill('a long demo password')
  await page.getByRole('button', { name: 'Save password and log in' }).click()
  await expect(page.getByText('This link has expired or has already been used.')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Request a new link' })).toBeVisible()
})
