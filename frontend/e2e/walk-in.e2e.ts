import { expect, test } from '@playwright/test'
import { demoMcp, expectAtTheTop, logInStaff, scrollToTheBottom } from './helpers.ts'

// Walk-ins with Link2Feed (L15, 19 Nov): the MUN card and the MCP card. Link2Feed's
// record for the MCP must have the same MUN number, its visits at every food bank
// count toward the gap, and the visit is saved there by itself. No old-system question
// and no setup code: Link2Feed is the old system, and passwords come by email.

// 202300022 signed up in Link2Feed at the counter and has never been here before.
test('a first walk-in, signed up in Link2Feed, is served and the visit saved', async ({ page }) => {
  await logInStaff(page, 'Staff')
  await page.goto('/walk-in')
  await page.getByLabel('ID number on their MUN card').fill('202300022')
  await page.getByLabel('MCP number on their MCP card').fill(demoMcp('202300022'))
  await expect(page.getByLabel('No pickup in the old system')).toHaveCount(0)
  await page.getByRole('button', { name: 'Check the cards' }).click()
  await expect(page.getByText('They can be served.')).toBeVisible()
  // No food list, just the limits as a reminder.
  await expect(page.getByText('They choose from the shelf themselves: up to 13 items')).toBeVisible()
  await expect(page.getByPlaceholder('Find food, like beans')).toHaveCount(0)

  // Recorded from lower down: "Walk-in recorded" opens at the top (18 Nov).
  await scrollToTheBottom(page)
  await page.getByRole('button', { name: 'Record the walk-in' }).click()
  // Asked first, since it can't be undone (19 Nov). "Not yet" goes back with nothing saved.
  const confirm = page.getByRole('dialog', { name: 'Record this walk-in?' })
  await expect(confirm).toContainText('Please confirm that the student has collected their food.')
  await expect(confirm).toContainText('their next pickup will be on')
  await confirm.getByRole('button', { name: 'Not yet' }).click()
  await expect(confirm).toHaveCount(0)
  await expect(page.getByText('They can be served.')).toBeVisible()
  await page.getByRole('button', { name: 'Record the walk-in' }).click()
  await page.getByRole('dialog', { name: 'Record this walk-in?' }).getByRole('button', { name: 'Yes, record it' }).click()
  await expect(page.getByRole('heading', { name: 'Walk-in recorded' })).toBeVisible()
  await expect(page.getByText('Walk-in recorded.')).toBeVisible()
  await expect(page.getByText('Link2Feed')).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Give them a setup code now' })).toHaveCount(0)
  await expectAtTheTop(page)
})

// 202300004 picked up here last Monday: 30 days from then.
test('a walk-in who picked up last week is told when they can come', async ({ page }) => {
  await logInStaff(page, 'Staff')
  await page.goto('/walk-in')
  await page.getByLabel('ID number on their MUN card').fill('202300004')
  await page.getByLabel('MCP number on their MCP card').fill(demoMcp('202300004'))
  await page.getByRole('button', { name: 'Check the cards' }).click()

  await expect(page.getByRole('heading', { name: "Can't be served today" })).toBeVisible()
  await expect(page.getByText('Not eligible yet. Their next pickup can be on')).toBeVisible()
})

// 202300021 had food at another food bank 10 days ago: Link2Feed's visit counts (L11).
test('a visit at another food bank counts at the walk-in desk too', async ({ page }) => {
  await logInStaff(page, 'Staff')
  await page.goto('/walk-in')
  await page.getByLabel('ID number on their MUN card').fill('202300021')
  await page.getByLabel('MCP number on their MCP card').fill(demoMcp('202300021'))
  await page.getByRole('button', { name: 'Check the cards' }).click()

  await expect(page.getByRole('heading', { name: "Can't be served today" })).toBeVisible()
  await expect(page.getByText('Not eligible yet. Their next pickup can be on')).toBeVisible()
})

// Someone else's MCP, or a typo in either card: Link2Feed's record doesn't match.
test("an MCP that isn't on their record stops the walk-in", async ({ page }) => {
  await logInStaff(page, 'Staff')
  await page.goto('/walk-in')
  await page.getByLabel('ID number on their MUN card').fill('202300004')
  await page.getByLabel('MCP number on their MCP card').fill(demoMcp('202300005'))
  await page.getByRole('button', { name: 'Check the cards' }).click()

  await expect(page.getByRole('alert')).toContainText("The MCP number doesn't match this student's record.")
  await expect(page.getByText('They can be served.')).toHaveCount(0)
})
