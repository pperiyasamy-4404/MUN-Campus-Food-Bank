import { expect, test } from '@playwright/test'
import { logInStaff } from './helpers.ts'

// Accounts (15 Nov): students' setup codes and staff accounts on one card. A
// coordinator adds a volunteer under Staff; a volunteer only sees Students.
test('a coordinator adds a volunteer on Accounts, and a volunteer sees only Students', async ({ page, browser }) => {
  await logInStaff(page, 'Alex')
  await page.goto('/accounts')
  await page.getByRole('button', { name: 'Staff', exact: true }).click()
  await page.getByLabel('Username').fill('Jordan')
  await page.getByRole('button', { name: 'Add and give a setup code' }).click()
  await expect(page.getByText('Setup code for Jordan')).toBeVisible()
  await expect(page.locator('table.people')).toContainText('Jordan')

  const volunteer = await browser.newPage()
  await logInStaff(volunteer, 'Sam')
  await volunteer.goto('/accounts')
  await expect(volunteer.getByRole('heading', { name: 'Accounts' })).toBeVisible()
  await expect(volunteer.getByRole('button', { name: 'Staff', exact: true })).toHaveCount(0)
  await expect(volunteer.getByLabel('ID number on the MUN card')).toBeVisible()
  await volunteer.close()
})
