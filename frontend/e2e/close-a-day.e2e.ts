import { expect, test } from '@playwright/test'
import { logInStaff } from './helpers.ts'

// The coordinator closes the last pickup day on the list (snow), and anyone
// looking at the pickup days sees it closed, with the reason.
test('the coordinator closes a day and everyone sees why', async ({ page, browser }) => {
  await logInStaff(page, 'Admin')
  await page.goto('/coordinator')
  const last = page.locator('article.card', { has: page.getByRole('button', { name: 'Close this day' }) }).last()
  const date = (await last.getByRole('heading').innerText()).trim()
  // Found by its date from now on: the Close button goes once the form opens.
  const day = page.locator('article.card', { has: page.getByRole('heading', { name: date }) })
  await day.getByRole('button', { name: 'Close this day' }).click()
  await day.getByLabel('Why is it closed?').fill('Snow storm')
  await day.getByRole('button', { name: `Close ${date}` }).click()
  await expect(day.getByText('Closed:')).toBeVisible()

  // Someone not logged in, on the home page.
  const visitor = await browser.newPage()
  await visitor.goto('/')
  // A closed day is listed last, folded to its date: a tap opens it (UX review, 15 Nov).
  const closed = visitor.locator('details.day-fold', { hasText: date })
  await expect(closed.getByText('Day closed')).toBeVisible()
  await closed.locator('summary').click()
  await expect(closed.getByText('This day is closed: Snow storm')).toBeVisible()
  await visitor.close()
})
