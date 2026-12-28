import { test, expect } from './session'

test('requires both agreements and preserves choices when reading offline documents', async ({
  page,
  session
}) => {
  await page.locator('main').getByRole('button', { name: 'Connect Ollama' }).click()
  const dialog = page.getByRole('dialog')
  const agree = dialog.getByRole('checkbox')
  const connect = dialog.getByRole('button', { name: 'Connect Ollama' })
  await expect(agree).toHaveCount(2)
  await expect(agree.first()).not.toBeChecked()
  await expect(agree.last()).not.toBeChecked()
  await expect(connect).toBeDisabled()
  await agree.first().check()
  await dialog.getByRole('button', { name: 'Usage Conditions', exact: true }).click()
  await expect(dialog.getByRole('heading', { name: 'Usage Conditions' })).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(agree.first()).toBeChecked()
  await expect(connect).toBeDisabled()
  await agree.last().check()
  await expect(connect).toBeEnabled()
  await dialog.getByRole('button', { name: 'Not now' }).click()
  await expect(dialog).not.toBeVisible()
  expect(session.network).toHaveLength(0)
})

test('task guidance, search, default values and custom drafts survive navigation', async ({
  page,
  session
}) => {
  const nav = (name: string) => page.locator('#rail').getByRole('button', { name, exact: true }).click()
  await page.getByRole('button', { name: 'Writing', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'For writing' })).toBeVisible()
  await page.getByRole('button', { name: 'More tasks' }).click()
  await expect(page.getByRole('button', { name: 'Mathematics' })).toBeVisible()
  await page.keyboard.press('Control+k')
  const search = page.getByRole('dialog').getByRole('combobox')
  await search.fill('qw')
  await expect(search).toHaveAttribute('aria-expanded', 'false')
  await search.fill('qwen')
  await expect(search).toHaveAttribute('aria-expanded', 'true')
  await search.press('ArrowDown')
  await search.press('Enter')
  await expect(page.locator('.model-panel')).toContainText('Qwen')
  await nav('Benchmark Lab')
  await page.getByText('Advanced settings', { exact: true }).click()
  const temp = page.getByRole('spinbutton', { name: /Temperature/ })
  await temp.fill('0.2')
  await page.getByRole('button', { name: 'Increase Temperature' }).click()
  await expect(temp).toHaveValue('0.3')
  await page.getByRole('button', { name: 'Decrease Temperature' }).click()
  await expect(temp).toHaveValue('0.2')
  await page.getByRole('button', { name: /Custom prompts/ }).click()
  const draft = page.getByPlaceholder('Write one prompt here…')
  await draft.fill('A private draft <b>kept as text</b>')
  await nav('Learning Hub')
  await nav('Benchmark Lab')
  await expect(draft).toHaveValue('A private draft <b>kept as text</b>')
  await page.getByRole('button', { name: 'Add prompt', exact: true }).click()
  await expect(page.getByRole('textbox', { name: 'Prompt 1' })).toHaveValue(/A private/)
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain('private draft')
  expect(session.errors).toEqual([])
})

test('mobile drawer, dark theme and reduced motion work without overflow', async ({ page, session }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(page.locator('html')).toHaveClass(/still/)
  await expect(page.getByRole('heading', { name: 'Your device' })).toBeAttached()
  const root = process.env.MERIDIAN_SCREENSHOTS
  if (root) await page.screenshot({ path: root + '/mobile.png' })
  await page.getByRole('button', { name: 'Use dark theme' }).click()
  await expect(page.locator('html')).toHaveClass(/dark/)
  if (root) await page.screenshot({ path: root + '/mobile-dark.png' })
  for (const name of [
    'Model Library',
    'Benchmark Lab',
    'Benchmark Results',
    'Comparison',
    'Learning Hub',
    'Settings',
    'Overview'
  ]) {
    await page.getByRole('button', { name: 'Open navigation' }).click()
    await page.locator('#rail').getByRole('button', { name, exact: true }).click()
    await expect(page.locator('#routeTitle')).toContainText(name)
    await page.waitForTimeout(120)
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)
    expect(overflow, name).toBeLessThanOrEqual(1)
    if (root) await page.screenshot({ path: root + '/mobile-' + name.replaceAll(' ', '-') + '.png' })
  }
  expect(session.errors).toEqual([])
})
