import { expect, test } from '@playwright/test'
import { checkMcp, demoMcp, logInStaff, logInStudent } from './helpers.ts'

// Missed pickups pause online booking (the president's ask, 18 Nov). In the demo,
// 202300020 missed 3 pickups this year, and 202300006 missed 2.
// In this order: the last test turns 202300020's online booking back on.

test('a student with 3 missed pickups sees online booking paused, and no times', async ({ page }) => {
  await logInStudent(page, '202300020')
  await page.goto('/')

  const paused = page.locator('.status-card')
  await expect(paused.getByRole('heading', { name: 'Online booking is paused' })).toBeVisible()
  await expect(paused).toContainText("You've missed 3 pickups in the last 12 months.")
  await expect(paused).toContainText('You can still come as a walk-in during pickup hours.')
  await expect(paused).toContainText('Please visit the counter and speak with a volunteer.')
  // The days are there to look at (walk-in hours), with no times to tap.
  await expect(page.locator('button.slot-button')).toHaveCount(0)

  // Book says the same.
  await page.goto('/book')
  await expect(page.getByRole('heading', { name: 'Online booking is paused' })).toBeVisible()
})

test('a student with 2 missed pickups is warned before they book', async ({ page }) => {
  await logInStudent(page, '202300006')
  await page.goto('/')
  await checkMcp(page, '202300006')

  await expect(page.getByText("You've missed 2 pickups in the last 12 months. One more will pause online booking")).toBeVisible()
  await expect(page.locator('button.slot-button:not([disabled])').first()).toBeVisible()
})

test('a volunteer turns online booking back on at the walk-in desk', async ({ page }) => {
  await logInStaff(page, 'Staff')
  await page.goto('/walk-in')
  await page.getByLabel('ID number on their MUN card').fill('202300020')
  await page.getByLabel('MCP number on their MCP card').fill(demoMcp('202300020'))
  await page.getByRole('button', { name: 'Check the cards' }).click()

  // Walk-ins still work: they can be served today.
  await expect(page.getByText('They can be served.')).toBeVisible()
  await expect(page.getByText('Their online booking is paused.')).toBeVisible()
  // Asked first (19 Nov, Prakash): "Not yet" leaves it paused.
  await page.getByRole('button', { name: 'Turn online booking back on' }).click()
  const confirm = page.getByRole('dialog', { name: 'Turn online booking back on?' })
  await expect(confirm).toContainText('They can book online again straight away')
  await confirm.getByRole('button', { name: 'Not yet' }).click()
  await expect(confirm).toHaveCount(0)
  await expect(page.getByText('Online booking is back on.')).toHaveCount(0)

  await page.getByRole('button', { name: 'Turn online booking back on' }).click()
  await page.getByRole('dialog', { name: 'Turn online booking back on?' }).getByRole('button', { name: 'Yes, turn it on' }).click()
  await expect(page.getByText('Online booking is back on.')).toBeVisible()
})
