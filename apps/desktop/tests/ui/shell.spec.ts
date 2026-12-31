import { test, expect, launch } from './session'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'

test('opens the offline overview and all seven workspace destinations', async ({ page, session }) => {
  await expect(page.getByRole('heading', { name: 'Your device' })).toBeVisible()
  await expect(page.getByText('Windows test build')).toHaveCount(0)
  const root = process.env.MERIDIAN_SCREENSHOTS
  await page.evaluate(() => document.fonts.ready)
  if (root) await page.screenshot({ path: root + '/overview.png' })
  const pages = [
    'Model Library',
    'Benchmark Lab',
    'Benchmark Results',
    'Comparison',
    'Learning Hub',
    'Settings',
    'Overview'
  ]
  for (const name of pages) {
    await page.locator('#rail').getByRole('button', { name, exact: true }).click()
    await expect(page.locator('#routeTitle')).toHaveText(new RegExp(name))
    await page.waitForTimeout(160)
    if (root) await page.screenshot({ path: root + '/' + name.replaceAll(' ', '-') + '.png' })
    expect(session.errors).toEqual([])
  }
})

test('keeps device labels readable and refreshes offline at narrow widths', async ({ page, session }) => {
  const details = page.getByRole('button', { name: 'View device details' })
  await expect(details).toBeVisible()
  await page.evaluate(() => document.fonts.ready)
  const processor = page.getByText('Processor', { exact: true })
  for (const width of [390, 320]) {
    await page.setViewportSize({ width, height: 640 })
    await expect
      .poll(() =>
        processor.evaluate((label) => {
          const range = document.createRange()
          range.selectNodeContents(label)
          return range.getClientRects().length
        })
      )
      .toBe(1)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  }
  await details.click()
  const dialog = page.getByRole('dialog')
  const refresh = dialog.getByRole('button', { name: 'Refresh readings' })
  await expect(dialog).toContainText('Available memory')
  await refresh.click()
  await expect(refresh).toBeEnabled()
  await expect(dialog).not.toContainText('readings are out of date')
  await expect(dialog).toContainText('Checked')
  expect(await dialog.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1)
  expect(session.network).toEqual([])
  expect(session.errors).toEqual([])
})

test('labels the isolated Windows test build throughout setup and navigation', async ({ page }) => {
  const profile = await mkdtemp(path.join(tmpdir(), 'meridian-ui-'))
  let session: Awaited<ReturnType<typeof launch>> | undefined
  try {
    session = await launch(page, profile, true)
    const label = page.getByText('Windows test build', { exact: true })
    await expect(label).toBeVisible()
    await expect(page).toHaveTitle(/Windows test build/)
    await expect(page.getByText(/Your test history is separate/)).toBeVisible()
    const root = process.env.MERIDIAN_SCREENSHOTS
    if (root) await page.screenshot({ path: path.join(root, 'windows-profile.png') })
    await page.locator('#rail').getByRole('button', { name: 'Benchmark Results' }).click()
    await expect(page.getByText('No benchmarks yet', { exact: true })).toBeVisible()
    await expect(label).toBeVisible()
    await page.setViewportSize({ width: 390, height: 844 })
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(390)
    expect(session.errors).toEqual([])
    expect(session.network).toEqual([])
  } finally {
    await session?.close()
    await rm(profile, { recursive: true, force: true })
  }
})
