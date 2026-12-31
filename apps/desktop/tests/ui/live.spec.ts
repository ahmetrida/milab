import { test, expect } from './session'
import type { Page } from '@playwright/test'

const tag = process.env.MERIDIAN_TEST_MODEL
const screenshot = async (page: Page, name: string) => {
  const dir = process.env.MERIDIAN_SCREENSHOTS
  if (dir) await page.screenshot({ path: dir + '/' + name + '.png' })
}

test('reviews a real model, saves evidence and stops a second run in place', async ({ page, session }) => {
  test.skip(!tag, 'Set MERIDIAN_TEST_MODEL to an installed local model for real inference.')
  test.setTimeout(360000)
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await page.locator('main').getByRole('button', { name: 'Connect Ollama' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('checkbox').nth(0).check()
  await dialog.getByRole('checkbox').nth(1).check()
  await dialog.getByRole('button', { name: 'Connect Ollama' }).click()
  await expect(dialog).not.toBeVisible({ timeout: 15000 })
  await button('Open Benchmark Lab').click()
  await page.getByRole('combobox', { name: 'Model', exact: true }).selectOption(tag!)
  await page.getByRole('button', { name: /Exact Check/ }).click()
  await button('Review benchmark').click()
  await expect(dialog).toContainText('Exact Check V1')
  await dialog.getByText('Variant and memory history').click()
  await expect(dialog).toContainText('Reported context limit')
  await expect(dialog).not.toContainText('Earlier runs on this profile')
  await dialog.getByText('Variant and memory history').click()
  await screenshot(page, 'review')
  await dialog.getByRole('button', { name: 'Start benchmark' }).click()
  await expect(page.getByText('Measured requests completed')).toBeVisible()
  await screenshot(page, 'running')
  await expect(page.locator('.observations dd').first()).toHaveText('9 of 9', { timeout: 160000 })
  await button('Open results').click()
  await expect(page.getByText('9 of 9 measured requests completed.', { exact: false })).toBeVisible()
  await expect(page.locator('#rail [aria-current="page"]')).toHaveAccessibleName('Benchmark Results')
  await screenshot(page, 'results')
  const memory = page.getByText('Memory readings for this run', { exact: true })
  await memory.click()
  await expect(page.getByText('Available RAM', { exact: true })).toBeVisible()
  await expect(page.getByText(/Memory amounts and observation times stay out/)).toBeVisible()
  await memory.evaluate((element) => element.parentElement?.scrollIntoView({ block: 'center' }))
  await screenshot(page, 'run-memory')
  await memory.click()
  await button('Rename run').click()
  await dialog.getByRole('textbox').fill('Private test <tag> Δ')
  await dialog.getByRole('textbox').press('Enter')
  await expect(page.getByRole('heading', { name: 'Private test <tag> Δ' })).toBeVisible()
  await button('Export').click()
  for (const format of ['HTML', 'CSV', 'JSON']) {
    await page.getByRole('button', { name: new RegExp('^' + format) }).click()
    await button('Save ' + format).click()
    await expect.poll(() => session.reports.at(-1)?.format).toBe(format.toLowerCase())
    expect(session.reports.at(-1)?.content).not.toContain('"processor":')
    expect(session.reports.at(-1)?.content).not.toContain('Private test')
    expect(session.reports.at(-1)?.content).not.toMatch(
      /resident_bytes|vram_bytes|preflight_checked_at|observed_at/
    )
  }
  expect(JSON.parse(session.reports.at(-1)!.content).samples).toHaveLength(12)
  await page.locator('#rail').getByRole('button', { name: 'Benchmark Lab', exact: true }).click()
  await page.getByRole('button', { name: /Complete benchmark/ }).click()
  await button('Review benchmark').click()
  await dialog.getByText('Variant and memory history').click()
  await expect(dialog).toContainText('Available RAM at review')
  if (await dialog.getByText('Earlier runs on this profile').count()) {
    await expect(dialog).toContainText('Same context')
    await screenshot(page, 'prior-context')
  }
  await dialog.getByRole('button', { name: 'Start benchmark' }).click()
  await expect(page.getByText('Benchmark running', { exact: true })).toBeVisible()
  await button('Model Library').first().click()
  await page.getByRole('button', { name: /View progress/ }).click()
  await button('Stop benchmark').click()
  await button('Stop operation').click()
  await expect(page.getByText('Benchmark cancelled', { exact: true })).toBeVisible({ timeout: 12000 })
  await page.locator('#rail').getByRole('button', { name: 'Comparison' }).click()
  await page.locator('.main-record').nth(1).click()
  await expect(page.locator('.main-record').nth(1)).toBeDisabled()
  await page.locator('.main-record').first().click()
  await button('Compare selected').click()
  await expect(page.getByText('Differences withheld')).toBeVisible()
  await screenshot(page, 'comparison-live')
  await button('Save comparison').click()
  await dialog.getByRole('textbox').fill('My first comparison')
  await dialog.getByRole('button', { name: 'Save comparison' }).click()
  await expect(page.getByRole('button', { name: /^Open My first comparison 2 runs/ })).toBeVisible()
  await button('Rename My first comparison').click()
  await dialog.getByRole('textbox').fill('Restart check')
  await button('Save name').click()
  const saved = page.getByRole('button', { name: /^Open Restart check 2 runs/ })
  await expect(saved).toBeVisible()
  await button('Stop Meridian').click()
  await expect(page.getByRole('heading', { name: 'What the runs show' })).toBeVisible()
  await button('Start Meridian').click()
  await expect(button('Stop Meridian')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'What the runs show' })).toBeVisible()
  await button('Stop Meridian').click()
  await expect(button('Start Meridian')).toBeVisible()
  await page.reload()
  const nav = (name: string) => page.locator('#rail').getByRole('button', { name, exact: true }).click()
  await nav('Comparison')
  await saved.click()
  await expect(page.locator('.slots .link').first()).toHaveText('Private test <tag> Δ')
  await expect(page.getByText('Differences withheld')).toBeVisible()
  await screenshot(page, 'comparison-reopened')
  await page.setViewportSize({ width: 390, height: 844 })
  await expect
    .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
    .toBeLessThanOrEqual(390)
  await page.setViewportSize({ width: 1440, height: 900 })
  await nav('Benchmark Results')
  await page.getByLabel('Filter run status').selectOption('cancelled')
  await expect(page.locator('.main-record')).toHaveCount(1)
  await expect(page.locator('.main-record')).toContainText('cancelled')
  await button('Clear filters').click()
  await page.getByLabel('Sort runs').selectOption('oldest')
  await expect(page.locator('.main-record').first()).toContainText('Private test')
  await page.locator('.main-record').first().click()
  await button('Delete run').click()
  await expect(dialog).toContainText('Restart check')
  await expect(button('Delete run and comparisons')).toBeDisabled()
  await screenshot(page, 'delete-review')
  await page.keyboard.press('Escape')
  await expect(dialog).not.toBeVisible()
  await button('Delete run').click()
  await dialog.getByRole('checkbox').check()
  await button('Delete run and comparisons').click()
  await expect(page.locator('.main-record')).toHaveCount(1)
  await expect(page.locator('.main-record')).toContainText('cancelled')
  await nav('Comparison')
  await expect(page.getByText(/Save a selection to reopen/)).toBeVisible()
  await expect(saved).toHaveCount(0)
})

test('a short real run can be reviewed and copied without starting another job', async ({
  page,
  session
}) => {
  test.skip(!tag, 'Set MERIDIAN_TEST_MODEL to an installed local model for real inference.')
  test.setTimeout(210000)
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  const dialog = page.getByRole('dialog')
  await page.locator('main').getByRole('button', { name: 'Connect Ollama' }).click()
  for (const agreement of await dialog.getByRole('checkbox').all()) await agreement.check()
  await dialog.getByRole('button', { name: 'Connect Ollama' }).click()
  await expect(dialog).not.toBeVisible({ timeout: 15000 })
  await button('Open Benchmark Lab').click()
  const model = page.getByRole('combobox', { name: 'Model', exact: true })
  await model.selectOption(tag!)
  await page.getByRole('button', { name: /Exact Check/ }).click()
  await page.getByText('Advanced settings', { exact: true }).click()
  const cap = page.locator('#lab-output_tokens')
  await cap.fill('1')
  await button('Review benchmark').click()
  await expect(dialog).toContainText('short output limit')
  // Simulate space lost after the review. The first start never reaches the worker.
  await page.evaluate(() => {
    const bridge = (
      window as unknown as {
        __TAURI_INTERNALS__: {
          invoke: (command: string, params: { message?: { op: string } }) => Promise<unknown>
        }
      }
    ).__TAURI_INTERNALS__
    const invoke = bridge.invoke
    bridge.invoke = async (command, params) => {
      if (params.message?.op === 'start') {
        bridge.invoke = invoke
        throw { kind: 'application', message: 'Insufficient free space for benchmark history.' }
      }
      return invoke(command, params)
    }
  })
  await dialog.getByRole('button', { name: 'Start benchmark' }).click()
  await expect(dialog).not.toBeVisible()
  await expect(page.getByRole('alert')).toContainText('Insufficient free space')
  await expect(cap).toHaveValue('1')
  await expect(model).toHaveValue(tag!)
  await button('Review benchmark').click()
  await expect(dialog).toContainText('short output limit')
  await dialog.getByRole('button', { name: 'Start benchmark' }).click()
  await expect(button('Open results')).toBeVisible({ timeout: 160000 })
  await button('Open results').click()
  await expect(page.getByText(/9 of 9 measured requests completed/)).toBeVisible()
  await page.getByText('Prepare another run', { exact: true }).click()
  // A model may finish a valid answer in one token. Only offer a change if it did truncate.
  const reached = Number(await page.locator('.lead .stats strong').nth(2).textContent())
  const raise = page.getByRole('checkbox', { name: /Try a 128-token limit/ })
  if (reached > 0) {
    await expect(raise).not.toBeChecked()
    await raise.check()
  } else await expect(raise).toHaveCount(0)
  await screenshot(page, 'short-limit')
  await button('Use settings in Lab').click()
  await expect(model).toHaveValue(tag!)
  await expect(cap).toHaveValue(reached ? '128' : '1')
  await expect(dialog).not.toBeVisible()
  await button('Review benchmark').click()
  await expect(dialog).toContainText('Exact Check V1')
  await page.keyboard.press('Escape')
  await page.locator('#rail').getByRole('button', { name: 'Benchmark Results' }).click()
  await expect(page.locator('.main-record')).toHaveCount(1)
  await page.locator('.main-record').click()
  await button('Export').click()
  await page.getByRole('button', { name: /^JSON/ }).click()
  const report = JSON.parse((await page.locator('pre.report-text').textContent())!)
  expect(report.output_token_limit).toBe(1)
  for (const trial of report.samples) {
    if (trial.output_tokens === 1) {
      expect(trial.generation_tokens_per_second).toBeNull()
      expect(report.generation_rate_note).toContain('at least two generated tokens')
    }
  }
  expect(report.answers.truncated).toBe(reached)
  expect(report.evaluation_summary.scored).toBeLessThanOrEqual(9 - reached)
  expect(session.network).toEqual([])
  expect(session.errors).toEqual([])
})
