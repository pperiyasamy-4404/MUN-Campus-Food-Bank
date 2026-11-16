import type { Page } from '@playwright/test'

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

export async function logInStaff(page: Page, username: 'Admin' | 'Staff') {
  await page.goto('/staff/login')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(STAFF_PASSWORDS[username])
  await page.locator('button[type=submit]').click()
  await page.waitForURL((url) => !url.pathname.includes('/login'))
}
