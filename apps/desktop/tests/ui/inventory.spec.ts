import type { Page } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import type { Library } from '../../src/contracts'
import { test, expect, launch } from './session'

const tag = 'qwen3:4b'
const fallback = 'smollm2:135m'
const nav = (page: Page, name: string) =>
  page.locator('#rail').getByRole('button', { name, exact: true }).click()
const focusWindow = (page: Page) =>
  page.evaluate(() => {
    window.dispatchEvent(new Event('focus'))
  })

// Keep the real offline catalogue and renderer. Substitute only the changing
// local inventory. The packaged worker exercises the HTTP boundary separately.
async function installInventoryBridge(page: Page) {
  await expect(page.getByRole('heading', { name: 'Your device' })).toBeVisible()
  return page.evaluate(async () => {
    const bridge = (
      window as unknown as {
        __TAURI_INTERNALS__: {
          invoke: (command: string, params: { message: { op: string; args: object } }) => Promise<unknown>
        }
      }
    ).__TAURI_INTERNALS__
    const invoke = bridge.invoke
    const { library } = (await invoke('request', { message: { op: 'hello', args: {} } })) as {
      library: Library
    }
    bridge.invoke = async (command, params) => {
      const op = params.message?.op
      if (command === 'request' && op === 'download') throw Error('Unexpected transfer in inventory test')
      if (command === 'request' && ['connect', 'refresh', 'disconnect'].includes(op))
        return (window as unknown as { listModels: (op: string) => Promise<Library> }).listModels(op)
      return invoke(command, params)
    }
    return library
  })
}

async function inventory(page: Page) {
  const offline = await installInventoryBridge(page)
  const state = {
    tags: [] as string[],
    observedAt: offline.machine.observed_at,
    fit: 'Recommended' as Library['models'][number]['fit'],
    changed: false,
    unavailable: false,
    calls: [] as string[],
    hold: undefined as Promise<void> | undefined
  }
  await page.exposeFunction('listModels', async (op: string) => {
    state.calls.push(op)
    if (op === 'disconnect') return offline
    await state.hold
    if (state.unavailable) throw Error('Local service unavailable')
    return {
      ...offline,
      version: '1.0.0',
      machine: { ...offline.machine, observed_at: state.observedAt },
      models: offline.models.map((m) =>
        state.tags.includes(m.tag)
          ? {
              ...m,
              local: true,
              downloadable: false,
              fit: state.fit,
              digest: state.changed && m.tag === tag ? 'a'.repeat(64) : m.manifest
            }
          : m
      )
    }
  })
  return state
}

async function connect(page: Page) {
  await page.locator('main').getByRole('button', { name: 'Connect Ollama' }).click()
  const dialog = page.getByRole('dialog')
  for (const box of await dialog.getByRole('checkbox').all()) await box.check()
  await dialog.getByRole('button', { name: 'Connect Ollama' }).click()
  await expect(dialog).not.toBeVisible()
}

test('an interrupted transfer remains historical when another client completes installation', async ({
  page
}) => {
  const profile = await mkdtemp(path.join(tmpdir(), 'meridian-history-'))
  const fixture = (action: string) =>
    execFileSync('python', [path.resolve('tests/recovery_profile.py'), action], { cwd: profile })
  let session: Awaited<ReturnType<typeof launch>> | undefined
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  try {
    fixture('transfer')
    session = await launch(page, profile)
    await page.getByRole('button', { name: /View progress/ }).click()
    await expect(page.getByText('Waiting for an update')).toBeVisible()
    await expect(button('Stop waiting')).toHaveCount(0)
    await expect(page.getByRole('progressbar', { name: 'Observed layer bytes' })).toHaveAttribute(
      'value',
      '12000000'
    )
    await nav(page, 'Settings')
    await expect(page.getByRole('button', { name: /View progress/ })).toBeVisible()
    fixture('expire-transfer')
    await expect(page.getByRole('button', { name: /View progress/ })).toHaveCount(0)
    await page.reload()
    await expect(page.getByText('Installation unknown.')).toBeVisible()
    const state = await inventory(page)
    expect(state.calls).toEqual([])
    await connect(page)
    await expect(page.getByText('No installed copy listed.')).toBeVisible()
    await button('Open Model Library').click()
    await expect(button('Review download')).toBeEnabled()
    await button('Review download').click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toContainText('If another app is downloading')
    await dialog.getByRole('button', { name: 'Cancel' }).click()
    state.tags = [fallback]
    await focusWindow(page)
    await expect(page.getByText('Installed model matches the current catalogue.')).toBeVisible()
    await expect(button('Review download')).toHaveCount(0)
    await expect(button('Use in Lab')).toBeEnabled()
    await expect(page.getByText('Last transfer · Tracking interrupted')).toBeVisible()
    const shots = process.env.MERIDIAN_SCREENSHOTS
    if (shots) await page.screenshot({ path: path.join(shots, 'transfer-reconciled.png') })
    await nav(page, 'Overview')
    await expect(page.getByText(/12 MB observed/)).toBeVisible()
    await expect(page.getByText('Installed model matches the current catalogue.')).toBeVisible()
    await page.reload()
    await expect(page.getByText('Installation unknown.')).toBeVisible()
    expect(session.errors).toEqual([])
    expect(session.network).toEqual([])
  } finally {
    await session?.close()
    await rm(profile, { recursive: true, force: true })
  }
})

test('ageing readings lose their recommendation without polling or replacing a draft', async ({
  page,
  session
}) => {
  await page.clock.install({ time: new Date() })
  await page.reload()
  const state = await inventory(page)
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  const model = page.getByRole('combobox', { name: 'Model', exact: true })
  const dialog = page.getByRole('dialog')
  state.tags = [tag]
  state.observedAt = await page.evaluate(() => new Date().toISOString())
  await connect(page)
  await nav(page, 'Benchmark Lab')
  await expect(model).toHaveValue(tag)
  await expect(button('Refresh inventory')).toBeEnabled()
  await page.getByText('Advanced settings', { exact: true }).click()
  const temp = page.getByRole('spinbutton', { name: /Temperature/ })
  await temp.fill('0.2')
  await button('Check fit').click()
  await expect(dialog.getByText('Recommended', { exact: true })).toBeVisible()
  const calls = state.calls.length
  await page.clock.fastForward(301000)
  await expect(dialog.getByText('Unverified', { exact: true })).toBeVisible()
  await expect(dialog).toContainText('out of date')
  // A backwards wall-clock change must not revive the old recommendation.
  await page.clock.setSystemTime(new Date(Date.parse(state.observedAt) + 60000))
  await focusWindow(page)
  await expect(dialog.getByText('Unverified', { exact: true })).toBeVisible()
  expect(state.calls).toHaveLength(calls)
  state.observedAt = await page.evaluate(() => new Date().toISOString())
  state.fit = 'Conditional'
  await button('Refresh readings').click()
  await expect(dialog.getByText('Conditional', { exact: true })).toBeVisible()
  await button('Done').click()
  await expect(model).toHaveValue(tag)
  await expect(temp).toHaveValue('0.2')
  await expect(page.getByText(/Check its current hardware fit/)).toBeVisible()
  expect(state.calls).toHaveLength(calls + 1)
  await nav(page, 'Settings')
  await page
    .getByRole('navigation', { name: 'Settings sections' })
    .getByRole('button', { name: 'Local AI' })
    .click()
  await page.clock.fastForward(301000)
  await expect(page.getByText(/Refresh inventory to check which models/)).toBeVisible()
  expect(state.calls).toHaveLength(calls + 1)
  expect(session.errors).toEqual([])
})

test('entry and focus reconcile external changes and preserve the Lab draft', async ({ page, session }) => {
  const state = await inventory(page)
  const model = page.getByRole('combobox', { name: 'Model', exact: true })
  const refresh = page.getByRole('button', { name: 'Refresh inventory' })
  const status = page.locator('main small[role=status]')
  await nav(page, 'Benchmark Lab')
  await focusWindow(page)
  expect(state.calls).toEqual([])
  await connect(page)
  await expect(page.getByText(/No local models found/)).toBeVisible()
  state.tags = [tag]
  await nav(page, 'Model Library')
  await expect(status).toContainText('1 added')
  await page.getByRole('button', { name: 'Installed', exact: true }).click()
  await page.locator('[data-model="qwen3:4b"]').click()
  await page.getByRole('button', { name: 'Use in Lab' }).click()
  await expect(refresh).toBeEnabled()
  await expect(model).toHaveValue(tag)
  await page.getByRole('button', { name: /Custom prompts/ }).click()
  const draft = page.getByPlaceholder('Write one prompt here…')
  await draft.fill('Local unsaved text')
  await page.getByText('Advanced settings', { exact: true }).click()
  const temp = page.getByRole('spinbutton', { name: /Temperature/ })
  await temp.fill('0.2')
  let release!: () => void
  state.hold = new Promise<void>((resolve) => (release = resolve))
  state.tags = [tag, fallback]
  const before = state.calls.length
  await focusWindow(page)
  await focusWindow(page)
  await expect(status).toContainText('Checking installed models')
  await expect(model).toBeDisabled()
  await expect(refresh).toBeDisabled()
  release()
  await expect(status).toContainText('1 added')
  expect(state.calls.length).toBe(before + 1)
  await expect(model).toHaveValue(tag)
  state.changed = true
  await refresh.click()
  await expect(status).toContainText('1 changed')
  await expect(model).toHaveValue('')
  await expect(page.getByText(/selected model changed/)).toBeVisible()
  await expect(draft).toHaveValue('Local unsaved text')
  await expect(temp).toHaveValue('0.2')
  await model.selectOption(tag)
  state.tags = [fallback]
  await focusWindow(page)
  await expect(status).toContainText('1 removed')
  await expect(model).toHaveValue('')
  await expect(page.getByText(/selected model is no longer listed/)).toBeVisible()
  await expect(model.locator('option[value="qwen3:4b"]')).toHaveCount(0)
  state.unavailable = true
  await focusWindow(page)
  await expect(page.getByText(/couldn’t verify the installed models/)).toBeVisible()
  await expect(page.getByText(/No local models found/)).toHaveCount(0)
  await expect(model).toBeDisabled()
  await expect(model.locator('option')).toHaveCount(1)
  await focusWindow(page)
  await nav(page, 'Model Library')
  await expect(page.getByText('Connect to check installed models')).toBeVisible()
  expect(state.calls.at(-1)).toBe('refresh')
  expect(state.calls.filter((op) => op === 'connect')).toHaveLength(1)
  expect(session.errors).toEqual([])
})

test('task choices guide automatic selection and respect a manual model', async ({ page, session }) => {
  const state = await inventory(page)
  state.tags = [fallback, tag]
  await connect(page)
  await nav(page, 'Benchmark Lab')
  const model = page.getByRole('combobox', { name: 'Model', exact: true })
  const task = page.getByRole('combobox', { name: 'Task', exact: true })
  await expect(model).toHaveValue(fallback)
  await page.getByRole('button', { name: /Task benchmark/ }).click()
  await task.selectOption({ label: 'Coding' })
  await expect(model).toHaveValue(tag)
  await expect(page.getByText(/Selected for Coding/)).toBeVisible()
  await task.selectOption({ label: 'Research' })
  await expect(model).toHaveValue('')
  await expect(page.getByText(/listed match for Research/)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Review benchmark' })).toBeDisabled()
  await model.selectOption(tag)
  await task.selectOption({ label: 'Writing' })
  await focusWindow(page)
  await expect(page.getByRole('button', { name: 'Refresh inventory' })).toBeEnabled()
  await expect(model).toHaveValue(tag)
  await expect(page.getByText(/Selected for Writing/)).toHaveCount(0)
  expect(session.errors).toEqual([])
})

test('a replaced preference never silently switches to the suggested model', async ({ page, session }) => {
  const state = await inventory(page)
  state.tags = [tag]
  await connect(page)
  await nav(page, 'Model Library')
  await page.locator('[data-model="qwen3:4b"]').click()
  await page.getByRole('button', { name: 'Pin as preferred model' }).click()
  await page.getByRole('button', { name: 'Stop Meridian' }).click()
  await expect(page.getByRole('button', { name: 'Start Meridian' })).toBeVisible()
  const before = state.calls.length
  await focusWindow(page)
  await nav(page, 'Benchmark Lab')
  await focusWindow(page)
  expect(state.calls.length).toBe(before)
  state.tags = [fallback, tag]
  state.changed = true
  await page.getByRole('button', { name: 'Start Meridian' }).click()
  const model = page.getByRole('combobox', { name: 'Model', exact: true })
  await expect(model).toBeEnabled()
  await expect(model).toHaveValue('')
  await expect(page.getByRole('button', { name: 'Review benchmark' })).toBeDisabled()
  // On a fresh window the preference is the only evidence of the original
  // model. An unrelated recommendation must still require an explicit choice.
  await page.reload()
  await installInventoryBridge(page)
  await nav(page, 'Connect Ollama')
  await expect(page.locator('#rail').getByRole('button', { name: 'Stop Meridian' })).toBeVisible()
  await nav(page, 'Benchmark Lab')
  await expect(page.getByText(/Your preferred model could not be verified/)).toBeVisible()
  await expect(model).toHaveValue('')
  await expect(page.getByRole('button', { name: 'Review benchmark' })).toBeDisabled()
  await nav(page, 'Settings')
  await page
    .getByRole('navigation', { name: 'Settings sections' })
    .getByRole('button', { name: 'Local AI' })
    .click()
  await page.getByRole('button', { name: 'Clear preference' }).click()
  await expect(page.getByRole('button', { name: 'Clear preference' })).toHaveCount(0)
  await nav(page, 'Benchmark Lab')
  await expect(model).toHaveValue(fallback)
  expect(session.errors).toEqual([])
})

test('explains a specific format and separate memory budgets without a download', async ({
  page,
  session
}) => {
  await nav(page, 'Model Library')
  await page.locator('[data-model="qwen3:4b"]').click()
  await page.getByRole('button', { name: /Check hardware fit/ }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('qwen3:4b')
  await expect(dialog).toContainText('Q4_K_M')
  await expect(dialog).toContainText('Host RAM')
  await expect(dialog).toContainText('One graphics device')
  await dialog.getByRole('button', { name: 'How weight formats differ' }).click()
  await page.getByRole('button', { name: 'Back', exact: true }).click()
  await expect(dialog).toContainText('qwen3:4b')
  if (process.env.MERIDIAN_SCREENSHOTS)
    await page.screenshot({ path: process.env.MERIDIAN_SCREENSHOTS + '/fit-options.png' })
  await page.setViewportSize({ width: 340, height: 690 })
  expect(await dialog.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1)
  await page.keyboard.press('Escape')
  await expect(page.locator('.model-panel')).toContainText('qwen3:4b')
  expect(session.network).toEqual([])
  expect(session.errors).toEqual([])
})

test('download consent shows the exact offline licence before transfer and respects installed tags', async ({
  page,
  session
}) => {
  const state = await inventory(page)
  state.tags = [tag]
  await connect(page)
  await nav(page, 'Model Library')
  for (const [name, licence] of [
    [fallback, 'Apache'],
    ['gemma3:1b', 'Gemma']
  ]) {
    await page.locator('[data-model="' + name + '"]').click()
    await page.locator('.model-panel').getByRole('button', { name: 'Review download' }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toContainText(name)
    await dialog.locator('summary').filter({ hasText: 'Read offline' }).click()
    await expect(dialog.getByRole('region', { name: new RegExp(licence) })).toBeVisible()
    await dialog.getByRole('button', { name: 'Cancel' }).click()
    await expect(dialog).not.toBeVisible()
  }
  await nav(page, 'Learning Hub')
  await page.locator('[data-focus="course-Guides1"]').click()
  await page.getByRole('combobox', { name: 'Model variant' }).selectOption(tag)
  await page.locator('.sequence button').nth(2).click()
  await expect(page.locator('.current-step')).toContainText('already present')
  await page.locator('.sequence button').last().click()
  await page.getByRole('button', { name: 'Set up Quick Check' }).click()
  await expect(page.getByRole('combobox', { name: 'Model', exact: true })).toHaveValue(tag)
  expect(session.errors).toEqual([])
})

test('review every notice from download consent without starting a transfer or losing the selected tag', async ({
  page,
  session
}) => {
  await inventory(page)
  await connect(page)
  await nav(page, 'Model Library')
  await page.locator('[data-model="' + fallback + '"]').click()
  const trigger = page.locator('.model-panel').getByRole('button', { name: 'Review download' })
  await trigger.press('Enter')
  const dialog = page.getByRole('dialog')
  const links = dialog.locator('button[data-notice]')
  await expect(links).toHaveCount(8)
  await page.setViewportSize({ width: 370, height: 610 })
  for (const link of await links.all()) {
    const title = (await link.innerText()).trim()
    await link.press('Space')
    await expect(dialog).toHaveAccessibleName(title)
    await dialog.getByRole('button', { name: 'Done' }).press('Enter')
    await expect(link).toBeFocused()
    await expect(dialog).toContainText(fallback)
    await expect.poll(() => dialog.evaluate((d) => d.scrollWidth - d.clientWidth)).toBeLessThanOrEqual(2)
  }
  await dialog.getByRole('button', { name: 'Cancel' }).press('Enter')
  await expect(trigger).toBeFocused()
  expect(session.network).toEqual([])
})
