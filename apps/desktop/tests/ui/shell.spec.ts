import { test, expect } from './session'

test('opens the offline overview and all seven workspace destinations', async ({ page, session }) => {
  await expect(page.getByRole('heading', { name: 'Your device' })).toBeVisible()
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
