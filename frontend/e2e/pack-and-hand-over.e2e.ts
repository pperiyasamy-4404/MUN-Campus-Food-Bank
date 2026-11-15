import { expect, test } from '@playwright/test'
import { logInStaff } from './helpers.ts'

// A volunteer packs the bag still to pack (student 202300003's), with one thing
// out of stock, then hands it over at the counter, checking the MUN card.
test('a volunteer packs a bag and hands it over at the counter', async ({ page }) => {
  await logInStaff(page, 'Sam')
  await page.goto('/packing')
  const row = page.locator('li.bag-row', { has: page.getByRole('link', { name: /Pack bag/ }) }).first()
  const code = (await row.locator('.bag-code').innerText()).trim()
  await row.getByRole('link').click()

  await page.getByRole('button', { name: 'Out of stock' }).first().click()
  await expect(page.locator('.sticky-note')).toBeVisible()
  for (let tries = 0; tries < 30; tries++) {
    const left = page.locator('button[aria-pressed=false]', { hasText: 'Picked' })
    if ((await left.count()) === 0) break
    await left.first().click()
  }
  await page.getByRole('button', { name: 'Packed', exact: true }).click()
  await expect(page.getByRole('button', { name: /Undo/ }).first()).toBeVisible()

  await page.goto('/counter')
  await page.getByLabel('Booking code').fill(code)
  await page.getByRole('button', { name: 'Find the bag' }).click()
  await page.getByLabel('ID number on their MUN card').fill('202300003')
  await page.getByRole('button', { name: new RegExp(`^Hand over bag ${code}`) }).click()

  await expect(page.getByRole('heading', { name: `Bag ${code} handed over` })).toBeVisible()
})
