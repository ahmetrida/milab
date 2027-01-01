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

test('all offline notices return keyboard focus before consent at narrow width and high contrast', async ({
  page,
  session
}) => {
  await page.setViewportSize({ width: 340, height: 575 })
  await page.emulateMedia({ forcedColors: 'active', reducedMotion: 'reduce' })
  const trigger = page.locator('main').getByRole('button', { name: 'Connect Ollama' })
  await trigger.press('Enter')
  const dialog = page.getByRole('dialog')
  const links = dialog.locator('button[data-notice]')
  await expect(links).toHaveCount(8)
  const terms = dialog.getByRole('checkbox').first()
  await terms.press('Space')
  for (const link of await links.all()) {
    const title = (await link.innerText()).trim()
    await link.press('Enter')
    await expect(dialog).toHaveAccessibleName(title)
    await expect(dialog.getByRole('heading', { name: title, exact: true })).toBeFocused()
    await expect.poll(() => dialog.evaluate((d) => d.scrollWidth - d.clientWidth)).toBeLessThanOrEqual(2)
    if (title === 'Security Notice')
      await expect(dialog.getByRole('button', { name: 'Open GitHub Security' })).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(link).toBeFocused()
    await expect(link).toBeInViewport()
    expect(
      await link.evaluate(
        (el) =>
          el.getBoundingClientRect().top >=
          document.querySelector('.modal-title')!.getBoundingClientRect().bottom - 1
      )
    ).toBe(true)
    await expect(terms).toBeChecked()
    await expect(dialog.getByRole('checkbox').last()).not.toBeChecked()
  }
  await expect(dialog.getByRole('button', { name: 'Connect Ollama' })).toBeDisabled()
  await page.keyboard.press('Escape')
  await expect(trigger).toBeFocused()
  expect(session.network).toEqual([])
})

test('a failed local check names the affected list and announces a successful retry without losing focus', async ({
  page,
  session
}) => {
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await page.locator('#rail').getByRole('button', { name: 'Settings', exact: true }).click()
  await button('Recovery and updates').click()
  await page.evaluate(() => {
    const native = (
      window as unknown as {
        __TAURI_INTERNALS__: {
          invoke: (cmd: string, args: { message?: { op: string } }) => Promise<unknown>
        }
      }
    ).__TAURI_INTERNALS__
    const invoke = native.invoke
    let once = true
    native.invoke = async (cmd, args) => {
      if (once && args.message?.op === 'comparisons') {
        once = false
        throw Error('private-diagnostic-marker')
      }
      return invoke(cmd, args)
    }
  })
  const check = button('Check local profile')
  await check.press('Enter')
  const outcome = page.locator('main [role="status"][aria-atomic="true"]')
  await expect(outcome).toContainText('couldn’t read saved comparisons')
  await expect(outcome).toContainText('didn’t delete any records')
  await expect(outcome).toContainText('Keep the original files')
  await expect(page.locator('main')).not.toContainText('private-diagnostic-marker')
  await expect(check).toBeFocused()
  const shots = process.env.MERIDIAN_SCREENSHOTS
  if (shots) await page.screenshot({ path: path.join(shots, 'Recovery.png'), fullPage: true })
  await check.press('Space')
  await expect(outcome).toContainText('both saved lists opened')
  await expect(check).toBeFocused()
  for (const name of ['Recover interrupted work', 'Back up before switching builds']) {
    const link = button(name)
    const section = page.locator('#' + (await link.getAttribute('aria-controls')))
    await expect(section).toBeHidden()
    await link.press('Space')
    await expect(link).toHaveAttribute('aria-expanded', 'true')
    await expect(section).toBeVisible()
    await link.press('Enter')
    await expect(section).toBeHidden()
    await expect(link).toBeFocused()
  }
  await page.addScriptTag({ path: path.resolve('node_modules/axe-core/axe.min.js') })
  const problems = await page.evaluate(async () => {
    const { violations } = await (window as unknown as { axe: typeof import('axe-core') }).axe.run({
      runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'] }
    })
    return violations.map((v) => [v.id, v.nodes.map((n) => n.target)])
  })
  expect(problems).toEqual([])
  expect(session.errors).toEqual([])
})
