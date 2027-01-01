import { test, expect } from './session'
import path from 'node:path'

test('checks the main screens, setup, and dark theme against automated WCAG rules', async ({
  page,
  session
}) => {
  test.setTimeout(150000)
  await expect(page.getByRole('heading', { name: 'Your device' })).toBeVisible()
  await page.addScriptTag({ path: path.resolve('node_modules/axe-core/axe.min.js') })
  const failures: string[] = []
  async function audit(name: string) {
    await page.evaluate(() => document.fonts.ready)
    const findings = await page.evaluate(async () => {
      const engine = (window as unknown as { axe: typeof import('axe-core') }).axe
      const report = await engine.run({
        runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] }
      })
      return report.violations.map(
        (item) =>
          item.id +
          ' ' +
          item.nodes
            .slice(0, 3)
            .map((n) => n.target.join(' ') + ' ' + (n.failureSummary || '').slice(0, 120))
            .join(', ')
      )
    })
    failures.push(...findings.map((item) => name + ' ' + item))
  }
  await audit('Overview')
  await page.locator('main').getByRole('button', { name: 'Connect Ollama' }).click()
  await audit('Setup')
  await page.keyboard.press('Escape')
  for (const name of [
    'Model Library',
    'Benchmark Lab',
    'Benchmark Results',
    'Comparison',
    'Learning Hub',
    'Settings',
    'Overview'
  ]) {
    await page.locator('#rail').getByRole('button', { name, exact: true }).click()
    if (name === 'Overview') await page.getByRole('button', { name: 'Use dark theme' }).click()
    await page.waitForTimeout(250)
    await audit(name)
  }
  expect(session.errors).toEqual([])
  expect(failures).toEqual([])
})
