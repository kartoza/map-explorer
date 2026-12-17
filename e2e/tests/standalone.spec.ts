import { expect, test, type Page } from '@playwright/test'

const adminUser = process.env.E2E_ADMIN_USER ?? 'admin'
const adminPassword = process.env.E2E_ADMIN_PASSWORD ?? 'local-only-admin-password'
const connectionName = `e2e-sample-${Date.now()}`

// The endpoint is the address inside the compose network, where the app reaches MinIO.
const connection = {
  endpoint: process.env.E2E_S3_ENDPOINT ?? 'http://minio:9000',
  bucket: process.env.E2E_S3_BUCKET ?? 'sample-bucket',
  accessKey: process.env.E2E_S3_ACCESS_KEY ?? 'local-minio-user',
  secretKey: process.env.E2E_S3_SECRET_KEY ?? 'local-minio-password',
}

async function loginToAdmin(page: Page) {
  await page.goto('/admin/')
  await page.getByLabel('Username').fill(adminUser)
  await page.getByLabel('Password').fill(adminPassword)
  await page.getByRole('button', { name: 'Log in' }).click()
  await expect(page.locator('#user-tools')).toContainText(adminUser)
}

test.describe.serial('standalone app', () => {
  test('a visitor sees the empty state when no connection is public', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByText('No data connections are available yet.')).toBeVisible()

    await page.goto('/?tab=catalogue')
    await expect(page.getByText('No datasets published yet.')).toBeVisible()
  })

  test('an admin adds a public connection and it passes the connection test', async ({ page }) => {
    await loginToAdmin(page)
    await page.goto('/admin/connections/s3connection/add/')

    await page.locator('#id_name').fill(connectionName)
    await page.locator('#id_endpoint').fill(connection.endpoint)
    await page.locator('#id_bucket').fill(connection.bucket)
    await page.locator('#id_access_key').fill(connection.accessKey)
    await page.locator('#id_secret_key').fill(connection.secretKey)
    await page.locator('#id_use_ssl').uncheck()
    await page.locator('#id_is_public').check()
    await page.getByRole('button', { name: 'Save', exact: true }).click()
    await expect(page.locator('.messagelist .success')).toContainText(connectionName)

    const row = page.locator('#result_list tbody tr', { hasText: connectionName })
    await row.getByRole('checkbox').check()
    await page.locator('select[name="action"]').selectOption({ label: 'Test connection' })
    await page.getByRole('button', { name: 'Run', exact: true }).click()
    await expect(page.locator('.messagelist')).toContainText(`${connectionName}: connection works.`, { ignoreCase: true })
  })

  // Each test gets a fresh browser context, so the visitor below is anonymous.
  test('a visitor browses the catalogue and draws a PMTiles layer', async ({ page }) => {
    const pageErrors: Error[] = []
    page.on('pageerror', (error) => pageErrors.push(error))

    await page.goto('/?tab=catalogue')
    await expect(page.getByText('No datasets published yet.')).toHaveCount(0)
    await expect(page.getByText(connectionName)).toBeVisible()
    await expect(page.getByText('parcels', { exact: true }).first()).toBeVisible()

    // Add the layer from the map's layer search, as a visitor would.
    await page.getByRole('button', { name: 'Map', exact: true }).click()
    const tileRequest = page.waitForResponse(
      (response) => /\/api\/proxy\/[^/]+\/.*parcels\.pmtiles$/.test(response.url()) && response.status() === 206,
    )
    await page.getByRole('combobox').or(page.getByPlaceholder(/search/i)).first().click()
    await page.keyboard.type('parcels')
    await page.getByText('parcels', { exact: true }).first().click()

    expect((await tileRequest).status()).toBe(206)
    await expect(page.getByRole('button', { name: 'Remove parcels' })).toBeVisible()
    // Once the source has loaded, the row knows the layer's bounds and has found its saved style.
    const zoom = page.getByRole('button', { name: 'Zoom to extent of parcels' })
    await expect(zoom).toBeEnabled()
    await expect(page.locator('select').filter({ hasText: 'Default style' })).toBeVisible()
    await zoom.click()
    await expect(page.getByText('This source could not be read')).toHaveCount(0)
    expect(pageErrors.map((error) => error.message)).toEqual([])
  })

  test('a visitor cannot open the admin without logging in', async ({ page }) => {
    await page.goto('/admin/connections/s3connection/')
    await expect(page).toHaveURL(/\/admin\/login\//)
    await expect(page.getByLabel('Username')).toBeVisible()
    await expect(page.getByText(connectionName)).toHaveCount(0)
  })
})
