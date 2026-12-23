import { expect, test } from '@playwright/test'

test.describe('VaultSense End-to-End Flow', () => {
  test('landing page renders hero and navigation links', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByText('Your Money.')).toBeVisible()
    await expect(page.getByRole('link', { name: 'Get Started' }).first()).toBeVisible()
    await expect(page.getByRole('link', { name: 'Login' })).toBeVisible()
  })

  test('user can register, upload CSV statement, confirm, and inspect overview', async ({ page }) => {
    const email = `e2e_${Date.now()}@vaultsense.in`
    await page.goto('/register')
    await page.getByPlaceholder('Aarav Mehta').fill('E2E Tester')
    await page.getByPlaceholder('aarav@example.com').fill(email)
    await page.getByPlaceholder('Min 8 chars with letters & numbers').fill('VaultE2E123')
    await page.getByRole('button', { name: 'Create VaultSense Account' }).click()

    await expect(page).toHaveURL(/\/app\/overview/)
    await expect(page.getByText('No Confirmed Transactions Yet')).toBeVisible()

    await page.getByRole('button', { name: 'Upload Bank Statement' }).click()
    await expect(page).toHaveURL(/\/app\/upload/)

    const csvContent = [
      'Date,Narration,Debit,Credit',
      '2026-11-01,NEFT/ACME TECH/MONTHLY SALARY,,75000.00',
      '2026-11-03,UPI/SWIGGY/Food Order,520.00,',
      '2026-11-05,NEFT/HOUSE RENT NOV,18000.00,',
    ].join('\n')

    const fileInput = page.locator('input[type="file"]')
    await fileInput.setInputFiles({
      name: 'e2e_statement.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from(csvContent),
    })

    await page.getByRole('button', { name: 'Extract & Preview' }).click()
    await expect(page.getByText(/Extraction Preview:/i)).toBeVisible()
    await page.getByRole('button', { name: /Confirm & Import/i }).click()

    await expect(page).toHaveURL(/\/app\/overview/)
    await expect(page.getByText('Total Income')).toBeVisible()
  })
})
