import { expect, test } from '@playwright/test'
import { logInStaff } from './helpers.ts'

// Fixing a pickup after the day, with Link2Feed (L14, 19 Nov). In the demo, 202300006
// didn't come last Monday. Fixed to picked up, its tag says "Fixed pickup" (19 Nov, Prakash),
// the visit waits for Link2Feed until they next type their MCP (not said on the website),
// and until then it can be fixed back.
test('a no-show fixed to picked up says Fixed pickup, and can be fixed back', async ({ page }) => {
  await logInStaff(page, 'Staff')
  await page.goto('/counter/fix')
  await expect(page.getByRole('heading', { name: 'Fix a pickup' })).toBeVisible()
  const missed = page.locator('li', { has: page.locator('.pack-state', { hasText: 'No-show' }) }).first()
  const code = (await missed.locator('.bag-code').innerText()).trim()
  const bag = page.locator('li', { has: page.locator('.bag-code', { hasText: code }) })

  await bag.getByRole('button', { name: 'They did take it' }).click()
  await bag.getByRole('button', { name: 'Yes, they took it' }).click()
  await expect(bag.locator('.pack-state')).toHaveText('Fixed pickup')
  await expect(bag.locator('.fix-marked')).toHaveText(/^Marked as picked up on .* by Staff$/)
  await expect(page.getByText('Link2Feed')).toHaveCount(0)

  await bag.getByRole('button', { name: "They didn't take it" }).click()
  await bag.getByRole('button', { name: "Yes, they didn't take it" }).click()
  await expect(bag.locator('.pack-state')).toHaveText('No-show')
  await expect(bag.locator('.fix-marked')).toHaveCount(0)
})
