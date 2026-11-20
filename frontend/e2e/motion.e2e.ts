import { expect, test, type Page } from '@playwright/test'
import { checkMcp, demoMcp, logInStaff, logInStudent } from './helpers.ts'

// The same movement everywhere (19 Nov, Prakash: "the transition works for some buttons
// and not others"). A new page or a new step slides in the same way: one view transition,
// started by React's <ViewTransition> in Layout.tsx. Small changes on the same screen,
// like adding food, don't move the page.
// The browser's startViewTransition is counted, so the test sees each slide even with
// less movement asked for (playwright.config.ts), where it ends at once.

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    const counted = window as unknown as { slides: number }
    counted.slides = 0
    const start = document.startViewTransition?.bind(document)
    if (start) {
      document.startViewTransition = ((...args: Parameters<typeof start>) => {
        counted.slides += 1
        return start(...args)
      }) as typeof document.startViewTransition
    }
  })
})

/** How many slides so far. */
async function slides(page: Page): Promise<number> {
  return page.evaluate(() => (window as unknown as { slides: number }).slides)
}

/** Do something, and check it slid exactly once (or not at all). */
async function expectSlides(page: Page, how: number, act: () => Promise<void>, then: () => Promise<void>) {
  const before = await slides(page)
  await act()
  await then()
  await expect.poll(() => slides(page)).toBe(before + how)
}

test('every step on the desk pages slides in like a new page', async ({ page }) => {
  await logInStaff(page, 'Staff')
  await page.goto('/counter')
  await expect(page.getByRole('heading', { name: 'Hand over a bag' })).toBeVisible()

  // A tab: the slide the user liked.
  await expectSlides(page, 1, () => page.getByRole('link', { name: 'Walk-in' }).click(), () =>
    expect(page.getByRole('heading', { name: 'Walk-in' })).toBeVisible(),
  )

  // Walk-in: each step slides (both cards since 19 Nov, no old-system question).
  await page.getByLabel('ID number on their MUN card').fill('202300023')
  await page.getByLabel('MCP number on their MCP card').fill(demoMcp('202300023'))
  await expectSlides(page, 1, () => page.getByRole('button', { name: 'Check the cards' }).click(), () =>
    expect(page.getByText('They can be served.')).toBeVisible(),
  )
  await page.getByRole('button', { name: 'Record the walk-in' }).click()
  await expectSlides(
    page,
    1,
    () => page.getByRole('dialog', { name: 'Record this walk-in?' }).getByRole('button', { name: 'Yes, record it' }).click(),
    () => expect(page.getByRole('heading', { name: 'Walk-in recorded' })).toBeVisible(),
  )

  // Hand over, by card: find the bag, hand it over, next student.
  await page.getByRole('link', { name: 'Counter' }).click()
  await page.getByRole('button', { name: 'No code? Use their MUN card' }).click()
  await page.getByLabel('MUN card number').fill('202300001')
  await expectSlides(page, 1, () => page.getByRole('button', { name: 'Find the bag' }).click(), () =>
    expect(page.getByRole('heading', { name: /^Bag / })).toBeVisible(),
  )
  await page.getByLabel('MCP number on their MCP card').fill(demoMcp('202300001'))
  await expectSlides(page, 1, () => page.getByRole('button', { name: /^Hand over bag/ }).click(), () =>
    expect(page.getByRole('heading', { name: /handed over$/ })).toBeVisible(),
  )
  await expectSlides(page, 1, () => page.getByRole('button', { name: 'Next student' }).click(), () =>
    expect(page.getByLabel('Booking code')).toBeVisible(),
  )
})

test('cancelling a booking slides back to the times', async ({ page }) => {
  // 202300015 booked next Monday and cancels: back to Pickup days, which starts with the MCP (19 Nov).
  await logInStudent(page, '202300015')
  await page.goto('/book')
  await page.getByRole('button', { name: 'Cancel this booking' }).click()
  await expectSlides(
    page,
    1,
    () => page.getByRole('dialog', { name: 'Cancel your booking?' }).getByRole('button', { name: 'Cancel booking' }).click(),
    () => expect(page.getByText('Your booking has been cancelled.')).toBeVisible(),
  )
})

test('keeping a time and changing it slide like new pages', async ({ page }) => {
  // 202300005 can book: keep a time, then change it. Let go at the end, so the booking
  // test after this one finds them as the demo made them.
  await logInStudent(page, '202300005')
  await page.goto('/')
  await checkMcp(page, '202300005')
  await expectSlides(page, 1, () => page.locator('button.slot-button:not([disabled])').first().click(), () =>
    expect(page.getByRole('heading', { name: 'Choose your food' })).toBeVisible(),
  )
  // Adding food is a small change on the same screen: no slide.
  await expectSlides(page, 0, () => page.locator('button.add-button').first().click(), () =>
    expect(page.locator('.book-bar button')).toHaveText(/^Book 1 thing/),
  )
  // Change time goes back to Pickup days with the time still held (19 Nov).
  await expectSlides(page, 1, () => page.getByRole('button', { name: 'Change time' }).click(), () =>
    expect(page.locator('button.slot-yours')).toHaveText(/Your time/),
  )
  // Let go of it, so the next test finds them as the demo made them.
  await page.evaluate(() => fetch('/api/holds', { method: 'DELETE', headers: { 'Content-Type': 'application/json' }, body: '{}' }))
})
