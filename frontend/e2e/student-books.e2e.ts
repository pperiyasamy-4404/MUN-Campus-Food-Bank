import { expect, test, type Page } from '@playwright/test'
import { checkMcp, clickWhereItIs, demoMcp, expectAtTheTop, logInStudent, scrollToTheBottom } from './helpers.ts'

// Idle release (18 Nov): a student holds a time, then does nothing. A warning comes,
// "I'm still here" keeps the time, and doing nothing again lets it go. The browser's
// clock is moved on, so the test takes seconds, not minutes. The server's clock runs
// as usual, so it never lets go first: the page lets go and tells it.
// First in this file: it uses the same student, and leaves nothing held.
test('a student who walks away loses the held time, after a warning', async ({ page }) => {
  await page.clock.install()
  await logInStudent(page, '202300005')
  await page.goto('/book')
  await checkMcp(page, '202300005')
  await expect(page.getByText('but let go if you do nothing for 3 minutes')).toBeVisible()
  await page.locator('button.slot-button:not([disabled])').first().click()
  await expect(page.getByRole('heading', { name: 'Choose your food' })).toBeVisible()

  const warning = page.getByRole('alertdialog', { name: 'Are you still there?' })
  await waitWithoutDoingAnything(page, () => warning.isVisible())
  await expect(warning).toContainText("You'll lose your time")
  await warning.getByRole('button', { name: "I'm still here" }).click()
  await expect(warning).toBeHidden()
  await expect(page.getByRole('heading', { name: 'Choose your food' })).toBeVisible()

  const away = page.getByText('You were away for 3 minutes, so your time was let go.')
  await waitWithoutDoingAnything(page, () => away.isVisible())
  await expect(page.getByRole('heading', { name: 'Book a pickup' })).toBeVisible()
  await expect(page.getByRole('button', { name: /^Keep / })).toBeVisible()
})

/**
 * Moves the browser's clock on, 10 seconds at a time (less than the 20-second warning,
 * so it's never skipped), until `until` is true. At most 8 minutes.
 */
async function waitWithoutDoingAnything(page: Page, until: () => Promise<boolean>) {
  for (let step = 0; step < 48 && !(await until()); step++) await page.clock.fastForward(10_000)
  expect(await until()).toBe(true)
}

// The MCP check with the pretend Link2Feed (L10, L11, 19 Nov). Someone else's MCP gets the
// same words as one nobody has. Then their own: a visit at another food bank 10 days ago
// counts, so the times are too soon.
test('Link2Feed checks the MCP, and a visit at another food bank counts', async ({ page }) => {
  await logInStudent(page, '202300021')
  await page.goto('/book')
  await page.getByLabel('MCP number').fill(demoMcp('202300005'))
  await page.getByRole('button', { name: 'Check and choose a time' }).click()
  await expect(page.getByRole('alert')).toContainText("That MCP number doesn't match the food bank's records")

  await page.getByLabel('MCP number').fill(demoMcp('202300021'))
  await page.getByRole('button', { name: 'Check and choose a time' }).click()
  await expect(page.getByText(/^You can book again from/)).toBeVisible()
  await expect(page.locator('button.slot-button')).toHaveCount(0)
})

// A student books next Monday on their phone: a time, two foods, an extra, a backup, Book.
test('a student books a time and food, and gets a code', async ({ page }) => {
  await logInStudent(page, '202300005')
  await page.goto('/book')
  await checkMcp(page, '202300005')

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
