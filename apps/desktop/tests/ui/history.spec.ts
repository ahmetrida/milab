import { test, expect, launch } from './session'
import { execFileSync } from 'node:child_process'
import { mkdtemp, rm } from 'node:fs/promises'
import path from 'node:path'
import { tmpdir } from 'node:os'

test('distinguishes unnamed retries, unavailable grades and reversed output limits offline', async ({
  page
}) => {
  const profile = await mkdtemp(path.join(tmpdir(), 'meridian-history-'))
  let session: Awaited<ReturnType<typeof launch>> | undefined
  try {
    execFileSync('python', [path.resolve('tests/history_profile.py'), '--limits'], { cwd: profile })
    session = await launch(page, profile)
    const nav = (name: string) => page.locator('#rail').getByRole('button', { name, exact: true }).click()
    const records = page.locator('.main-record')
    const short = records.filter({ hasText: 'Output limit 1 token' })
    const normal = records.filter({ hasText: 'Output limit 128 tokens' })
    const evidence = page.getByRole('region', { name: 'Prompt evidence' })
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    await nav('Benchmark Results')
    await expect(records).toHaveCount(2)
    await short.click()
    await expect(page.getByText(/Generation speed needs at least two/)).toBeVisible()
    const trials = page.getByRole('region', { name: 'Trial evidence' })
    await expect(trials.locator('tbody td:last-child')).toHaveText(Array(12).fill('—'))
    await expect(evidence.getByText('No eligible answers', { exact: true })).toHaveCount(3)
    await expect(evidence).not.toContainText('0 / 0')
    await page.getByText('How the score was counted').click()
    await expect(page.getByText('Inconclusive', { exact: true })).toHaveCount(2)
    const memory = page.getByText('Memory readings for this run', { exact: true })
    await memory.click()
    await expect(page.getByText(/source or model identity could not be verified/)).toBeVisible()
    await expect(page.getByText('0 bytes', { exact: true })).toHaveCount(0)
    await nav('Benchmark Results')
    await normal.click()
    await expect(page.getByText(/Generation speed needs at least two/)).toHaveCount(0)
    await expect(evidence.getByText('0 / 3', { exact: true })).toHaveCount(3)
    await memory.click()
    await page.getByText('Where the time went').click()
    await expect(page.getByText('Warm-up · elapsed')).toBeVisible()
    await expect(page.getByText('Measured · first visible answer')).toBeVisible()
    const shotsForTimings = process.env.MERIDIAN_SCREENSHOTS
    if (shotsForTimings) {
      await page.getByText('Measured · loading').evaluate((e) => e.scrollIntoView({ block: 'center' }))
      await page.screenshot({ path: path.join(shotsForTimings, 'time-breakdown.png') })
    }
    await expect(page.getByText('422 MB', { exact: true })).toBeVisible()
    await expect(page.getByText('0 bytes', { exact: true })).toBeVisible()
    await expect(page.getByText(/no reliable reading of available system memory/)).toBeVisible()
    await page.setViewportSize({ width: 320, height: 640 })
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(320)
    await page.setViewportSize({ width: 1440, height: 900 })
    await memory.click()
    await button('Compare').click()
    await expect(page.locator('.slots')).toContainText('Output limit 128 tokens')
    // At the minimum desktop height, the history list begins below the fold.
    // Tabbing past the filters must reach the available run and skip the reference.
    await page.setViewportSize({ width: 1280, height: 500 })
    await expect(button('Refresh history')).toBeEnabled()
    await button('Refresh history').focus()
    await page.keyboard.press('Tab')
    await expect(short).toBeFocused()
    await expect(short).toBeInViewport()
    await page.keyboard.press('Enter')
    await expect(short).toBeDisabled()
    await page.setViewportSize({ width: 1440, height: 900 })
    await button('Compare selected').click()
    await expect(page.getByText('Differences withheld')).toBeVisible()
    const table = page.getByRole('table', { name: 'Changed settings for Run 2' })
    await expect(table.locator('tbody th')).toHaveText(['Output limit'])
    await expect(table.locator('tbody td')).toHaveText(['128 tokens', '1 token'])
    await expect(page.getByText(/A lower output limit/)).toBeVisible()
    await expect(page.getByText(/generation settings differ/)).toHaveCount(1)
    const paired = page.getByRole('region', { name: 'Paired results' })
    await expect(paired.getByText('Withheld', { exact: true })).toHaveCount(3)
    await expect(paired.getByText('Withheld', { exact: true }).first()).toHaveAccessibleDescription(
      /generation settings differ/
    )
    await paired.getByText('Exclusions').first().click()
    await expect(paired.getByText(/Normal stop missing/).first()).toBeVisible()
    await paired.getByText('Exclusions').first().click()
    await page.getByText('Condition differences and method').click()
    await expect(page.locator('main')).not.toContainText('num_predict')
    await expect(page.locator('main')).not.toContainText('No differences were found')
    const shots = process.env.MERIDIAN_SCREENSHOTS
    if (shots) {
      await page.mouse.move(5, 5)
      const card = page.locator('section.card').filter({ has: table })
      await card.screenshot({ path: path.join(shots, 'changed-settings.png') })
    }
    await page.setViewportSize({ width: 390, height: 844 })
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(390)
    await expect.poll(() => table.evaluate((t) => t.scrollWidth - t.clientWidth)).toBeLessThanOrEqual(1)
    if (shots) {
      await table.evaluate((t) => t.scrollIntoView({ block: 'center' }))
      await page.screenshot({ path: path.join(shots, 'changed-settings-mobile.png') })
    }
    await button('Use slot 2 as reference').click()
    await expect(table).toHaveCount(0)
    await button('Compare selected').click()
    await expect(table.locator('tbody td')).toHaveText(['1 token', '128 tokens'])
    expect(session.errors).toEqual([])
    expect(session.network).toEqual([])
  } finally {
    await session?.close()
    await rm(profile, { recursive: true, force: true })
  }
})

test('a saved earlier comparison can be recalculated without replacing it', async ({ page }) => {
  const profile = await mkdtemp(path.join(tmpdir(), 'meridian-history-'))
  let session: Awaited<ReturnType<typeof launch>> | undefined
  try {
    execFileSync('python', [path.resolve('tests/history_profile.py'), '--legacy'], { cwd: profile })
    session = await launch(page, profile)
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    const open = page.getByRole('button', { name: /^Open Earlier limits 2 runs/ })
    const current = page.getByRole('button', { name: /^Open Current limits 2 runs/ })
    const paired = page.getByRole('region', { name: 'Paired results' })
    const rates = paired.locator('tbody tr td:nth-child(3)')
    await page.locator('#rail').getByRole('button', { name: 'Comparison', exact: true }).click()
    await expect(open).toHaveAccessibleName(/Reference [a-f0-9]{8} · paired-observed-v2$/)
    await open.click()
    await expect(page.getByRole('status').filter({ hasText: 'earlier method' })).toBeVisible()
    await page.getByRole('combobox', { name: 'Measurement' }).selectOption('generation_tokens_per_second')
    await expect(rates).toHaveText(Array(3).fill(/1.000.000.*tokens\/s/))
    await button('Compare with current method').click()
    await expect(page.locator('#comparison-title')).toHaveText('Compare runs')
    await expect(button('Save comparison')).toBeVisible()
    await expect(page.getByRole('status').filter({ hasText: 'Generation speed needs' })).toBeVisible()
    await expect(rates).toHaveText(Array(3).fill('—'))
    await expect(paired.locator('tbody tr td:nth-child(2)')).toHaveText(Array(3).fill(/1.000.*tokens\/s/))
    await paired.getByText('Exclusions').first().click()
    await expect(paired.getByText(/3 · Generation speed needs/).first()).toBeVisible()
    await button('Save comparison').click()
    const dialog = page.getByRole('dialog')
    await dialog.getByRole('textbox').fill('Current limits')
    await dialog.getByRole('button', { name: 'Save comparison' }).click()
    await expect(current).toHaveAccessibleName(/Reference [a-f0-9]{8} · paired-observed-v3$/)
    await open.click()
    await expect(page.locator('#comparison-title')).toHaveText('Earlier limits')
    await expect(rates).toHaveText(Array(3).fill(/1.000.000.*tokens\/s/))
    await current.click()
    await expect(page.locator('#comparison-title')).toHaveText('Current limits')
    await expect(rates).toHaveText(Array(3).fill('—'))
    expect(session.errors).toEqual([])
    expect(session.network).toEqual([])
  } finally {
    await session?.close()
    await rm(profile, { recursive: true, force: true })
  }
})

test('five offline records keep the chosen reference across a worker restart', async ({
  context,
  page
}) => {
  const profile = await mkdtemp(path.join(tmpdir(), 'meridian-history-'))
  let session: Awaited<ReturnType<typeof launch>> | undefined
  try {
    execFileSync('python', [path.resolve('tests/history_profile.py')], { cwd: profile })
    session = await launch(page, profile)
    const nav = (name: string) => page.locator('#rail').getByRole('button', { name, exact: true }).click()
    await nav('Comparison')
    const rows = page.locator('.main-record')
    await expect(rows).toHaveCount(5)
    const ids = await rows.locator('code').allTextContents()
    for (let i = 0; i < 5; i++) {
      await rows.nth(i).click()
      await expect(rows.nth(i)).toBeDisabled()
    }
    await page.getByRole('button', { name: 'Use slot 4 as reference' }).click()
    await expect(page.locator('.slots .pad').first()).toContainText(ids[3])
    await page.getByRole('button', { name: 'Compare selected' }).click()
    await expect(page.getByText('Differences withheld')).toHaveCount(4)
    await page.getByRole('button', { name: 'Save comparison' }).click()
    const title = 'المقارنة · <script> ' + 'W'.repeat(55)
    await page.getByRole('dialog').getByRole('textbox').fill(title)
    await page.getByRole('dialog').getByRole('button', { name: 'Save comparison' }).click()
    await expect(page.getByRole('button', { name: 'Open ' + title })).toBeVisible()
    expect(session.errors).toEqual([])
    expect(session.network).toEqual([])
    await session.close()
    session = undefined
    const next = await context.newPage()
    session = await launch(next, profile)
    await next.locator('#rail').getByRole('button', { name: 'Comparison' }).click()
    await next.getByRole('button', { name: 'Open ' + title }).click()
    await expect(next.locator('#comparison-title')).toHaveText(title)
    await expect(next.locator('.slots .pad').first()).toContainText(ids[3])
    await expect(next.getByText('Differences withheld')).toHaveCount(4)
    await expect(next.getByText('No measured requests finished', { exact: false })).toHaveCount(5)
    await next.setViewportSize({ width: 390, height: 844 })
    await expect
      .poll(() => next.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(390)
    await next.getByRole('button', { name: 'Delete ' + title }).click()
    await expect(next.getByRole('dialog')).toContainText('5 source runs')
    await next.getByRole('button', { name: 'Delete comparison', exact: true }).click()
    await expect(next.getByText(/Save a selection to reopen/)).toBeVisible()
    await expect(next.locator('.main-record')).toHaveCount(5)
    await expect(next.locator('.main-record:disabled')).toHaveCount(0)
    expect(session.network).toEqual([])
    expect(session.errors).toEqual([])
  } finally {
    await session?.close()
    await rm(profile, { recursive: true, force: true })
  }
})
