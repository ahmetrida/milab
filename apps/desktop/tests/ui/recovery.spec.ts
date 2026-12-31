import { test, expect, launch } from './session'
import { execFileSync } from 'node:child_process'
import { mkdtemp, rm } from 'node:fs/promises'
import path from 'node:path'
import { tmpdir } from 'node:os'

test('observes an expired run, reopens saved trials and prepares an independent draft offline', async ({
  page
}) => {
  const profile = await mkdtemp(path.join(tmpdir(), 'meridian-history-'))
  let session: Awaited<ReturnType<typeof launch>> | undefined
  const fixture = (action: string) =>
    execFileSync('python', [path.resolve('tests/recovery_profile.py'), action], { cwd: profile })
  try {
    fixture('seed')
    session = await launch(page, profile)
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    await page.getByRole('button', { name: /View progress/ }).click()
    await expect(page.getByText('Waiting for an update')).toBeVisible()
    await expect(button('Stop benchmark')).toHaveCount(0)
    await expect(page.getByText('2 of 12 trials saved')).toBeVisible()
    fixture('expire')
    await expect(page.getByText('Benchmark interrupted', { exact: true })).toBeVisible()
    await button('Open results').click()
    await expect(page.getByText('1 of 9 measured requests completed.')).toBeVisible()
    await page.reload()
    await expect(page.getByRole('heading', { name: 'Your last benchmark was interrupted' })).toBeVisible()
    const shots = process.env.MERIDIAN_SCREENSHOTS
    if (shots) await page.screenshot({ path: path.join(shots, 'recovered.png') })
    await button('Review saved trials').click()
    const active = page.locator('#rail [aria-current="page"]')
    await expect(active).toHaveAccessibleName('Benchmark Results')
    await button('Back').click()
    await expect(active).toHaveAccessibleName('Overview')
    await expect(button('Review saved trials')).toBeFocused()
    await button('Review saved trials').click()
    await expect(page.getByText('2 trials saved · 1 measured attempt · 1 warm-up')).toBeVisible()
    await expect(page.getByText(/8 planned measured requests have no saved attempt/)).toBeVisible()
    await expect(page.getByText(/Cancelled 0/)).toHaveCount(0)
    await expect(page.getByText(/Inconclusive. No answers/)).toBeVisible()
    const memory = page.getByText('Memory readings for this run', { exact: true })
    await memory.click()
    await expect(page.getByText(/This run has no saved runtime snapshot/)).toBeVisible()
    await memory.click()
    await page.getByText('Prepare another run', { exact: true }).click()
    const larger = page.getByRole('checkbox', { name: /Try a 256-token limit/ })
    await expect(larger).not.toBeChecked()
    await larger.check()
    await page.setViewportSize({ width: 390, height: 844 })
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(390)
    await page.setViewportSize({ width: 1440, height: 900 })
    await button('Use settings in Lab').scrollIntoViewIfNeeded()
    if (shots) await page.screenshot({ path: path.join(shots, 'retry.png') })
    await button('Use settings in Lab').click()
    await expect(page.getByRole('button', { name: /Exact Check/ })).toHaveAttribute('aria-pressed', 'true')
    await expect(
      page.getByLabel('Output limit', { exact: false }).and(page.getByRole('spinbutton'))
    ).toHaveValue('256')
    await expect(page.getByRole('spinbutton', { name: /Temperature/ })).toHaveValue('0.3')
    await expect(page.getByRole('spinbutton', { name: /Request time limit/ })).toHaveValue('90')
    await expect(page.getByRole('checkbox', { name: /Include a cold start/ })).not.toBeChecked()
    await expect(button('Start benchmark')).toHaveCount(0)
    await page.locator('#rail').getByRole('button', { name: 'Benchmark Results' }).click()
    await expect(page.locator('.main-record')).toHaveCount(1)
    await page.locator('.main-record').click()
    await button('Export').click()
    await page.getByRole('button', { name: /^JSON/ }).click()
    const report = JSON.parse((await page.locator('pre.report-text').textContent())!)
    expect(report.status).toBe('interrupted')
    expect(report.output_token_limit).toBe(128)
    expect(report.samples).toHaveLength(2)
    expect(report.execution.not_attempted).toBeNull()
    expect(report.execution.unrecorded).toBe(8)
    expect(JSON.stringify(report)).not.toContain('fixture:local')
    expect(session.errors).toEqual([])
    expect(session.network).toEqual([])
  } finally {
    await session?.close()
    await rm(profile, { recursive: true, force: true })
  }
})

test('a stopped writer shows saved counts and waits for an explicit storage check', async ({ page }) => {
  const profile = await mkdtemp(path.join(tmpdir(), 'meridian-history-'))
  let session: Awaited<ReturnType<typeof launch>> | undefined
  const fixture = (action: string) =>
    execFileSync('python', [path.resolve('tests/recovery_profile.py'), action], { cwd: profile })
  try {
    fixture('seed')
    await page.clock.install()
    session = await launch(page, profile)
    await page.getByRole('button', { name: /View progress/ }).click()
    await expect(page.getByText('2 of 12 trials saved')).toBeVisible()
    // The packaged worker test forces the actual write failure. Here overlay
    // its pending state on an isolated progress reply to exercise the window.
    await page.evaluate(() => {
      const view = window as unknown as {
        __TAURI_INTERNALS__: {
          invoke: (command: string, params: { message?: { op: string } }) => Promise<unknown>
        }
        checks: number
      }
      const bridge = view.__TAURI_INTERNALS__
      const invoke = bridge.invoke
      view.checks = 0
      bridge.invoke = async (command, params) => {
        const reply = await invoke(command, params)
        if (params.message?.op === 'activity' && ++view.checks === 1) {
          const activity = reply as { run: Record<string, unknown> }
          Object.assign(activity.run, {
            storage_pending: true,
            error: 'Free space or restore folder access, then check progress again.'
          })
        }
        return reply
      }
    })
    const check = page.getByRole('button', { name: 'Check progress', exact: true })
    await expect(check).toBeVisible()
    await expect(page.getByText('Benchmark stopped · status not saved')).toBeVisible()
    await expect(page.getByText('2 of 12 trials saved')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Stop benchmark' })).toHaveCount(0)
    await expect(page.getByText(/started in another session/)).toHaveCount(0)
    await page.setViewportSize({ width: 420, height: 500 })
    await expect(check).toBeInViewport()
    const lines = await check.evaluate((button) => {
      const label = document.createRange()
      label.selectNodeContents(button)
      return label.getClientRects().length
    })
    expect(lines).toBe(1)
    fixture('expire')
    await page.clock.fastForward(5000)
    const checks = () => page.evaluate(() => (window as unknown as { checks: number }).checks)
    expect(await checks()).toBe(1)
    await check.click()
    await expect(page.getByText('Benchmark interrupted', { exact: true })).toBeVisible()
    await expect(check).toHaveCount(0)
    expect(await checks()).toBe(2)
    await page.getByRole('button', { name: 'Open results' }).click()
    await expect(page.getByText('2 trials saved · 1 measured attempt · 1 warm-up')).toBeVisible()
    expect(session.errors).toEqual([])
    expect(session.network).toEqual([])
  } finally {
    await session?.close()
    await rm(profile, { recursive: true, force: true })
  }
})

test('a lost reply pauses the queue until an explicit offline handshake and retains the private draft', async ({
  page,
  session
}) => {
  const nav = (name: string) => page.locator('#rail').getByRole('button', { name, exact: true }).click()
  await nav('Benchmark Lab')
  await page.getByRole('button', { name: /Custom prompts/ }).click()
  const draft = page.getByPlaceholder('Write one prompt here…')
  await draft.fill('Private in-memory draft')
  await expect.poll(() => session.drafts.at(-1)).toBe(true)
  // Simulate the native IPC failure shape without contacting a model or closing a real service.
  await page.evaluate(() => {
    const view = window as unknown as {
      __TAURI_INTERNALS__: {
        invoke: (command: string, params: { message?: { op: string } }) => Promise<unknown>
      }
      invokes: string[]
    }
    const bridge = view.__TAURI_INTERNALS__
    const invoke = bridge.invoke
    view.invokes = []
    let once = true
    bridge.invoke = async (command, params) => {
      const op = params.message?.op
      if (op) view.invokes.push(op)
      if (once && op === 'history') {
        once = false
        throw { kind: 'worker', message: 'Lost contact while opening history.' }
      }
      return invoke(command, params)
    }
  })
  await nav('Benchmark Results')
  const restart = page.getByRole('button', { name: 'Reopen local history' })
  await expect(restart).toBeFocused()
  await expect(page.getByRole('alert')).toContainText('No operation will be repeated')
  await restart.click()
  await expect(page.getByText('No benchmarks yet', { exact: true })).toBeVisible()
  const calls = await page.evaluate(() => (window as unknown as { invokes: string[] }).invokes)
  expect(calls.slice(0, 2)).toEqual(['history', 'hello'])
  expect(calls.every((op) => op === 'history' || op === 'hello')).toBe(true)
  await nav('Benchmark Lab')
  await expect(draft).toHaveValue('Private in-memory draft')
  await draft.fill('')
  await expect.poll(() => session.drafts.at(-1)).toBe(false)
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toContain('in-memory draft')
  expect(session.errors).toEqual([])
  expect(session.network).toEqual([])
})
