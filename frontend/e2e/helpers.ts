import { expect, type Locator, type Page } from '@playwright/test'

// The demo's accounts (backend/app/demo.py, 16 Nov): Admin and Staff have their own
// passwords, and every student has the same one.
export const STAFF_PASSWORDS: Record<'Admin' | 'Staff', string> = { Admin: 'Admin123', Staff: 'Staff123' }
export const STUDENT_PASSWORD = 'Student123'

export async function logInStudent(page: Page, idNumber: string) {
  await page.goto('/login')
  await page.getByLabel('ID number').fill(idNumber)
  await page.getByLabel('Password', { exact: true }).fill(STUDENT_PASSWORD)
  await page.locator('button[type=submit]').click()
  await page.waitForURL((url) => !url.pathname.includes('/login'))
}

/** A demo student's made-up MCP in the pretend Link2Feed: the last 3 digits of their ID number, 4 times. */
export function demoMcp(idNumber: string): string {
  return idNumber.slice(-3).repeat(4)
}

/** The MCP check with the pretend Link2Feed, before the times (L10, 19 Nov). */
export async function checkMcp(page: Page, idNumber: string) {
  await page.getByLabel('MCP number').fill(demoMcp(idNumber))
  await page.getByRole('button', { name: 'Check and choose a time' }).click()
  await expect(page.locator('button.slot-button').first()).toBeVisible()
}

export async function logInStaff(page: Page, username: 'Admin' | 'Staff') {
  await page.goto('/staff/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(STAFF_PASSWORDS[username])
  await page.locator('button[type=submit]').click()
  await page.waitForURL((url) => !url.pathname.includes('/login'))
}

// Pages and steps open at the top (17 Nov). These scroll and click the way a person does.

/** Scroll to the end of the page, and make sure there was somewhere to scroll to. */
export async function scrollToTheBottom(page: Page) {
  await page.evaluate(() => window.scrollTo({ top: document.documentElement.scrollHeight, behavior: 'instant' }))
  await expect.poll(() => page.evaluate(() => window.scrollY), { message: 'the page is long enough to scroll' }).toBeGreaterThan(100)
}

/** Click it where it is: Playwright's own click would scroll it into view first. */
export async function clickWhereItIs(target: Locator) {
  await target.first().evaluate((element: HTMLElement) => element.click())
}

/** The page is at the very top, as a new page should be. */
export async function expectAtTheTop(page: Page) {
  await expect.poll(() => page.evaluate(() => window.scrollY), { message: 'the page opens at the top' }).toBe(0)
}
