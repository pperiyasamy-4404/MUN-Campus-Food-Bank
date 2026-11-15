import type { Page } from '@playwright/test'

// The demo's accounts (backend/app/demo.py): one password for everyone.
export const PASSWORD = 'blue kettle on the stove'

export async function logInStudent(page: Page, idNumber: string) {
  await page.goto('/login')
  await page.getByLabel('ID number').fill(idNumber)
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD)
  await page.locator('button[type=submit]').click()
  await page.waitForURL((url) => !url.pathname.includes('/login'))
}

export async function logInStaff(page: Page, username: string) {
  await page.goto('/staff/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD)
  await page.locator('button[type=submit]').click()
  await page.waitForURL((url) => !url.pathname.includes('/login'))
}
