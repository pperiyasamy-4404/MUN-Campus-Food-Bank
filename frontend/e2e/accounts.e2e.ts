import { expect, test } from '@playwright/test'
import { logInStaff } from './helpers.ts'

// Accounts (15 Nov): staff accounts, for coordinators. A coordinator adds a volunteer.
// Since 19 Nov there are no students' setup codes (their password comes by email, L7),
// so a volunteer has no Accounts tab.
test('a coordinator adds a volunteer on Accounts, and a volunteer has no Accounts tab', async ({ page, browser }) => {
  await logInStaff(page, 'Admin')
  await page.goto('/accounts')
  await page.getByLabel('Username').fill('Casey')
  await page.getByRole('button', { name: 'Add and give a setup code' }).click()
  await expect(page.getByText('Setup code for Casey')).toBeVisible()
  await expect(page.locator('table.people')).toContainText('Casey')

  const volunteer = await browser.newPage()
  await logInStaff(volunteer, 'Staff')
  await expect(volunteer.getByRole('link', { name: 'Walk-in' })).toBeVisible()
  await expect(volunteer.getByRole('link', { name: 'Accounts' })).toHaveCount(0)
  await volunteer.goto('/accounts')
  await expect(volunteer.getByRole('heading', { name: 'For coordinators only' })).toBeVisible()
  await volunteer.close()
})
