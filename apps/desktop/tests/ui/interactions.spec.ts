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

test('plans every phase offline and keeps explicit limits separate from temperature edits', async ({
  page,
  session
}) => {
  await page.locator('#rail').getByRole('button', { name: 'Benchmark Lab', exact: true }).click()
  const plan = page.getByTestId('trial-plan')
  await expect(plan).toHaveText('12 total · 9 measured')
  await page.getByText('Advanced settings', { exact: true }).click()
  const limit = page.getByRole('spinbutton', { name: /Output limit/ })
  await page.getByRole('spinbutton', { name: /Temperature/ }).fill('0.2')
  await page.getByRole('button', { name: /Complete benchmark/ }).click()
  await expect(plan).toHaveText('480 total · 360 measured')
  await expect(limit).toHaveValue('1024')
  await page.getByRole('checkbox', { name: /Include a cold start/ }).check()
  await expect(plan).toHaveText('600 total · 360 measured')
  await page.getByRole('button', { name: /Task benchmark/ }).click()
  await page
    .getByRole('combobox', { name: 'Task', exact: true })
    .selectOption({ label: 'Instruction following' })
  await page.getByRole('combobox', { name: 'Difficulty' }).selectOption({ label: 'All' })
  await expect(plan).toHaveText('60 total · 36 measured')
  await limit.fill('150')
  await page.getByRole('button', { name: /Quick Check/ }).click()
  await expect(plan).toHaveText('15 total · 9 measured')
  await expect(limit).toHaveValue('150')
  await page.getByRole('spinbutton', { name: /Measured repeats/ }).fill('0')
  await expect(plan).toHaveCount(0)
  expect(session.network).toHaveLength(0)
})

test('each field lesson returns to its input without saving defaults or changing a plan', async ({
  page,
  session
}) => {
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  const nav = (name: string) => page.locator('#rail').getByRole('button', { name, exact: true }).click()
  await nav('Settings')
  await button('Test defaults').click()
  const tokens = page.locator('#lab-output_tokens')
  await tokens.fill('4096')
  await expect(tokens).toHaveAttribute('aria-invalid', 'true')
  await expect(button('Save defaults')).toBeDisabled()
  await tokens.fill('217')
  await expect.poll(() => session.drafts.at(-1)).toBe(true)
  for (const [name, target] of [
    ['Context window', 'lab-context_length'],
    ['Output limit', 'lab-output_tokens'],
    ['Measured repeats', 'lab-repeats'],
    ['Temperature', 'lab-temperature'],
    ['Seed', 'lab-seed'],
    ['Request time limit', 'lab-request_timeout'],
    ['Run time limit', 'lab-run_timeout'],
    ['Thinking mode', 'reasoning'],
    ['Record a runtime snapshot', 'snapshot'],
    ['Include a cold start', 'cold']
  ]) {
    await button('Lesson for ' + name).click()
    await button('Back').click()
    await expect(page.locator('[data-focus="' + target + '"]')).toBeFocused()
    await expect(tokens).toHaveValue('217')
  }
  await nav('Benchmark Lab')
  await page.getByText('Advanced settings', { exact: true }).click()
  await expect(tokens).toHaveValue('128')
  await nav('Settings')
  await expect(tokens).toHaveValue('217')
  await button('Save defaults').click()
  await expect.poll(() => session.drafts.at(-1)).toBe(false)
  await tokens.fill('456')
  await button('Discard edits').click()
  await expect(tokens).toHaveValue('217')
  await nav('Benchmark Lab')
  await expect(tokens).toHaveValue('128')
  await tokens.fill('29')
  await button('Lesson for Output limit').click()
  await button('Back').click()
  await expect(tokens).toHaveValue('29')
  await expect(tokens).toBeFocused()
  expect(session.errors).toEqual([])
  expect(session.network).toEqual([])
})

test('import preview, edits and undo stay local across route changes', async ({ page, session }) => {
  const nav = (name: string) => page.locator('#rail').getByRole('button', { name, exact: true }).click()
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await nav('Benchmark Lab')
  await page.getByText('Review prompts', { exact: false }).first().click()
  await button('Copy to custom').first().click()
  const first = page.getByRole('textbox', { name: 'Prompt 1', exact: true })
  const original = await first.inputValue()
  await first.fill('Edited copy')
  await page.getByText('Original prompt 1').click()
  await button('Restore original').click()
  await expect(first).toHaveValue(original)
  const file = page.locator('input[type=file]')
  const upload = (text: string) =>
    file.setInputFiles({ name: 'prompts.json', mimeType: 'application/json', buffer: Buffer.from(text) })
  await upload('[{"p":"x","p":"y"}]')
  await expect(page.getByText(/Prompt 1 must be valid/)).toBeVisible()
  const inert = '<img src="https://invalid.example/private-draft" onerror="throw Error()">'
  await upload(JSON.stringify([inert, 'Last prompt']))
  await expect(file).toBeDisabled()
  await nav('Settings')
  await nav('Benchmark Lab')
  await expect(page.getByText(inert)).toBeVisible()
  await page.getByPlaceholder('Write one prompt here…').fill('Typed in parallel')
  await button('Add prompt').click()
  await expect(page.getByText(inert)).toBeVisible()
  await button('Add to draft').click()
  await expect(file).toBeEnabled()
  await button('Remove prompt 2').click()
  await nav('Learning Hub')
  await nav('Benchmark Lab')
  await button('Undo removal').click()
  await expect(page.getByRole('textbox', { name: 'Prompt 2', exact: true })).toHaveValue(
    'Typed in parallel'
  )
  await expect(page.getByRole('textbox', { name: 'Prompt 3', exact: true })).toHaveValue(inert)
  expect(await page.evaluate(() => JSON.stringify(localStorage))).not.toMatch(
    /private-draft|Typed in parallel/
  )
  expect(session.errors).toEqual([])
  expect(session.network).toEqual([])
})

test('Strict Check is separate, counts only its subset and keeps all keys outside the renderer', async ({
  page,
  session
}) => {
  await page.locator('#rail').getByRole('button', { name: 'Benchmark Lab', exact: true }).click()
  const plan = page.getByTestId('trial-plan')
  await page.getByRole('button', { name: /Strict Check/ }).click()
  await expect(plan).toHaveText('72 total · 54 measured')
  await expect(page.getByText(/punctuation and internal spaces must match/)).toBeVisible()
  await page.getByRole('button', { name: 'Inspect prompts' }).click()
  await expect(page.getByText(/49 plus 38/)).toBeVisible()
  await page.getByRole('button', { name: 'Copy to custom' }).first().click()
  await expect(plan).toHaveText('4 total · 3 measured')
  await expect(page.getByText(/Answers are ungraded/)).toBeVisible()
  await page.getByRole('button', { name: /Complete benchmark/ }).click()
  await expect(plan).toHaveText('480 total · 360 measured')
  expect(session.network).toEqual([])
  expect(session.errors).toEqual([])
})

test('setup returns to the same decision and six guides stay offline', async ({ page, session }) => {
  const dialog = page.getByRole('dialog')
  await page.locator('main').getByRole('button', { name: 'Connect Ollama' }).click()
  await dialog.getByRole('checkbox').first().check()
  await dialog.getByRole('button', { name: 'Ollama setup guide' }).click()
  await expect(dialog).not.toBeVisible()
  await page.locator('.back').click()
  await expect(dialog.getByRole('checkbox').first()).toBeChecked()
  await expect(dialog.getByRole('checkbox').last()).not.toBeChecked()
  await expect(dialog.getByRole('button', { name: 'Connect Ollama' })).toBeDisabled()
  await page.keyboard.press('Escape')
  await page.locator('#rail').getByRole('button', { name: 'Learning Hub' }).click()
  const step = page.locator('.current-step')
  const pick = (label: string) =>
    page
      .getByRole('navigation', { name: 'Guide steps' })
      .getByRole('button', { name: new RegExp(label) })
      .click()
  for (const [index, count] of [6, 5, 4, 4, 5, 4].entries()) {
    const tile = page.locator('[data-focus="course-Guides' + index + '"]')
    await tile.click()
    await expect(page.locator('.sequence button')).toHaveCount(count)
    if ([0, 4, 5].includes(index)) {
      await pick(
        index === 0 ? 'Review the package' : index === 4 ? 'Verify before loading' : 'Verify the package'
      )
      for (const [os, prefix] of [
        ['Windows', 'Get-FileHash'],
        ['macOS', 'shasum -a 256'],
        ['Linux', 'sha256sum']
      ]) {
        await page
          .getByRole('group', { name: 'Operating system' })
          .getByRole('button', { name: os })
          .click()
        await expect(step.locator('code')).toContainText(prefix)
      }
    } else if (index === 1) {
      await page.getByRole('combobox', { name: 'Model variant' }).selectOption('gemma3:1b')
      await expect(step).toContainText('Gemma')
      await pick('Run a short test')
      await expect(step.getByRole('button', { name: 'Set up Quick Check' })).toBeDisabled()
    } else if (index === 3) {
      await pick('Write a Modelfile')
      await expect(step.locator('code')).toContainText('FROM gemma3:1b')
      await pick('Check before creating')
      await expect(step.getByRole('button', { name: 'Copy text' })).toHaveCount(0)
    }
    await page.locator('.sequence button').last().click()
    await step.getByRole('button', { name: 'Done' }).click()
    await expect(tile).toBeFocused()
  }
  expect(session.network).toEqual([])
})

test('profile checks, offline documents and updates work without a runtime', async ({ page, session }) => {
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await page.locator('#rail').getByRole('button', { name: 'Settings' }).click()
  await button('Recovery and updates').click()
  await button('Check local profile').click()
  await expect(page.getByText('Readable', { exact: true })).toHaveCount(3)
  await button('Verify Meridian').click()
  await page.locator('.back').click()
  await expect(button('Verify Meridian')).toBeFocused()
  await button('About Meridian').click()
  const documents = page.locator('.docs button')
  await expect(documents).toHaveCount(8)
  for (const item of await documents.all()) {
    const title = (await item.innerText()).trim()
    await item.click()
    const dialog = page.getByRole('dialog')
    await expect(dialog.getByRole('heading', { name: title, exact: true })).toBeVisible()
    if (title === 'Third-Party Licence Notices') {
      await expect(dialog).toContainText('THIRD-PARTY-NOTICES.txt')
      await expect(dialog.locator('summary')).toHaveCount(7)
    }
    await dialog.getByRole('button', { name: 'Done' }).click()
    await expect(item).toBeFocused()
  }
  expect(session.network).toEqual([])
})

test('failed preference writes can be retried and resetting defaults leaves a live plan intact', async ({
  page,
  session
}) => {
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  const nav = (name: string) => page.locator('#rail').getByRole('button', { name, exact: true }).click()
  await nav('Settings')
  await button('Test defaults').click()
  await page.evaluate(() => {
    const save = Storage.prototype.setItem
    Storage.prototype.setItem = function (key, value) {
      if (key === 'meridian.desktop.preferences.v1') {
        Storage.prototype.setItem = save
        throw new DOMException('Storage unavailable', 'QuotaExceededError')
      }
      return save.call(this, key, value)
    }
  })
  const limit = page.locator('#lab-output_tokens')
  await limit.fill('211')
  await button('Save defaults').click()
  await expect(page.getByRole('alert')).toContainText('could not be saved')
  await expect(page.getByText(/Defaults saved for new sessions/)).toHaveCount(0)
  await button('Retry saving preferences').click()
  await expect(button('Retry saving preferences')).toHaveCount(0)
  await page.reload()
  await nav('Settings')
  await button('Test defaults').click()
  await expect(limit).toHaveValue('211')
  await button('Privacy and data').click()
  await button('Reset preferences').click()
  await page.getByRole('dialog').getByRole('button', { name: 'Reset preferences' }).click()
  await button('Test defaults').click()
  await expect(limit).toHaveValue('128')
  await nav('Benchmark Lab')
  await page.getByText('Advanced settings', { exact: true }).click()
  await expect(limit).toHaveValue('211')
  expect(session.errors).toEqual([])
})

test('a returning user can inspect revised terms offline before deciding', async ({ page, session }) => {
  await page.evaluate(() =>
    localStorage.setItem(
      'meridian.desktop.preferences.v1',
      JSON.stringify({ accepted: 'local-1', theme: 'dark', completed: [1, 4] })
    )
  )
  await page.reload()
  await page.locator('main').getByRole('button', { name: 'Connect Ollama' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByText('Desktop terms · Revision 2', { exact: false })).toBeVisible()
  const connect = dialog.getByRole('button', { name: 'Connect Ollama' })
  await expect(connect).toBeDisabled()
  await dialog.getByRole('button', { name: 'General Terms and Conditions', exact: true }).click()
  await dialog.locator('summary').click()
  await expect(
    dialog.getByText(/This program is linked with and uses Microsoft Distributable Code/)
  ).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(dialog.getByRole('checkbox').first()).not.toBeChecked()
  await expect(dialog.getByRole('checkbox').last()).not.toBeChecked()
  await expect(connect).toBeDisabled()
  await dialog.getByRole('button', { name: 'Not now' }).click()
  expect(session.network).toEqual([])
})
