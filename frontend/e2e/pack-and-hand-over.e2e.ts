import { expect, test } from '@playwright/test'
import { demoMcp, expectAtTheTop, logInStaff, scrollToTheBottom } from './helpers.ts'

// A volunteer packs student 202300003's bag (the 4:20 one, still to pack), with one
// thing out of stock, then hands it over at the counter, checking the MUN card and the
// MCP card (Link2Feed, 19 Nov: the visit is saved there).
test('a volunteer packs a bag and hands it over at the counter', async ({ page }) => {
  await logInStaff(page, 'Staff')
  await page.goto('/packing')
  const row = page.locator('li.bag-row', { hasText: '4:20 p.m.' })
  const code = (await row.locator('.bag-code').innerText()).trim()
  await row.getByRole('link').click()
  await expect(page.getByRole('button', { name: 'Out of stock' }).first()).toBeVisible()
  await expectAtTheTop(page)

  await page.getByRole('button', { name: 'Out of stock' }).first().click()
  await expect(page.locator('.sticky-note')).toBeVisible()
  for (let tries = 0; tries < 30; tries++) {
    const left = page.locator('button[aria-pressed=false]', { hasText: 'Picked' })
    if ((await left.count()) === 0) break
    await left.first().click()
  }
  await page.getByRole('button', { name: 'Packed', exact: true }).click()
  await expect(page.getByRole('button', { name: /Undo/ }).first()).toBeVisible()
  await expectAtTheTop(page)

  await page.goto('/counter')
  await page.getByLabel('Booking code').fill(code)
  await page.getByRole('button', { name: 'Find the bag' }).click()
  await page.getByLabel('ID number on their MUN card').fill('202300003')
  await page.getByLabel('MCP number on their MCP card').fill(demoMcp('202300003'))
  // Handed over from the end of the bag: the "handed over" step opens at the top (18 Nov).
  await scrollToTheBottom(page)
  await page.getByRole('button', { name: new RegExp(`^Hand over bag ${code}`) }).click()

  await expect(page.getByRole('heading', { name: `Bag ${code} handed over` })).toBeVisible()
  await expect(page.getByText('The visit is saved in Link2Feed.')).toBeVisible()
  await expectAtTheTop(page)
})
