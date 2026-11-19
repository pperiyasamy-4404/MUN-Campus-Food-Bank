import { expect, test } from '@playwright/test'
import { clickWhereItIs, expectAtTheTop, scrollToTheBottom } from './helpers.ts'
import { logInStaff } from './helpers.ts'

// Every page opens at the top (17 Nov, Prakash: pages opened scrolled to the bottom).
// The page is scrolled to the bottom first, then a tab is clicked where it is, the way
// a person does it at the end of a long page. Before the fix, the next page opened at
// the same height, which on a shorter page is its bottom.

test('a new page opens at the top, on a phone', async ({ page }) => {
  await logInStaff(page, 'Admin')
  await page.goto('/stock')
  await expect(page.getByRole('heading', { name: 'Food and stock', level: 1 })).toBeVisible()
  await scrollToTheBottom(page)
  await clickWhereItIs(page.locator('header a[href="/coordinator"]'))
  await expect(page).toHaveURL(/\/coordinator$/)
  await expectAtTheTop(page)

  await scrollToTheBottom(page)
  await clickWhereItIs(page.locator('header a[href="/packing"]'))
  await expect(page).toHaveURL(/\/packing$/)
  await expectAtTheTop(page)
})

test('a new page opens at the top, on a laptop', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  await logInStaff(page, 'Admin')
  await page.goto('/packing')
  await expect(page.getByRole('heading', { name: 'Packing', level: 1 })).toBeVisible()
  await scrollToTheBottom(page)
  await clickWhereItIs(page.locator('header a[href="/stock"]'))
  await expect(page).toHaveURL(/\/stock$/)
  await expectAtTheTop(page)

  // The browser's Back button too.
  await scrollToTheBottom(page)
  await page.goBack()
  await expect(page).toHaveURL(/\/packing$/)
  await expectAtTheTop(page)
})
