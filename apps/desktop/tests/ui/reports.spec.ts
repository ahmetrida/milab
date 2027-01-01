import { test, expect, launch } from './session'
import { execFileSync } from 'node:child_process'
import { mkdtemp, rm } from 'node:fs/promises'
import path from 'node:path'
import { tmpdir } from 'node:os'

test('reviews exact offline files and returns from export without approving linked deletion', async ({
  page
}) => {
  const profile = await mkdtemp(path.join(tmpdir(), 'meridian-history-'))
  let session: Awaited<ReturnType<typeof launch>> | undefined
  try {
    execFileSync('python', [path.resolve('tests/history_profile.py')], { cwd: profile })
    session = await launch(page, profile)
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    const rows = page.locator('.main-record')
    const text = page.locator('pre.report-text')
    const frame = page.frameLocator('iframe[title="HTML report preview"]')
    const dialog = page.getByRole('dialog')
    await page.locator('#rail').getByRole('button', { name: 'Benchmark Results' }).click()
    await rows.first().click()
    await button('Export').click()
    await expect(frame.locator('h1')).toHaveText('Benchmark report')
    await expect(page.locator('iframe')).toHaveAttribute('sandbox', '')
    await button('View source').click()
    await expect(text).toContainText('default-src')
    const original = await text.textContent()
    expect(original).not.toContain('unavailable:local')
    await button('Show document').click()
    session.picker.next = 'cancel'
    await button('Save HTML').click()
    await expect(page.getByText(/Save cancelled/)).toBeVisible()
    expect(session.reports).toHaveLength(0)
    await button('Save HTML').click()
    await expect.poll(() => session?.reports.length).toBe(1)
    expect(session.reports[0].content).toBe(original)
    await button('Back').click()
    await expect(button('Export')).toBeFocused()
    await button('Compare').click()
    await rows.nth(1).click()
    await button('Compare selected').click()
    await page.getByRole('combobox', { name: 'Measurement', exact: true }).selectOption('first_answer_ns')
    await button('Save comparison').click()
    const title = 'Private notes <test> · Δ'
    await dialog.getByRole('textbox').fill(title)
    await dialog.getByRole('button', { name: 'Save comparison' }).click()
    await expect(page.getByRole('button', { name: 'Open ' + title + ' 2 runs' })).toBeVisible()
    await button('Export comparison').click()
    await expect(frame.locator('h1')).toHaveText('Comparison report')
    await expect(frame.locator('main')).toContainText('Differences withheld')
    await expect(frame.locator('main')).not.toContainText('Private notes')
    const screenshots = process.env.MERIDIAN_SCREENSHOTS
    if (screenshots) await page.screenshot({ path: path.join(screenshots, 'comparison-preview.png') })
    await page.setViewportSize({ width: 390, height: 844 })
    if (screenshots) await page.screenshot({ path: path.join(screenshots, 'comparison-narrow.png') })
    for (const format of ['html', 'csv', 'json']) {
      await page.locator('[data-format="' + format + '"]').click()
      const save = button('Save ' + format.toUpperCase())
      await expect(save).toBeEnabled()
      await expect
        .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
        .toBeLessThanOrEqual(390)
      const content =
        format === 'html' ? await page.locator('iframe').getAttribute('srcdoc') : await text.textContent()
      expect(content).not.toContain('Private notes')
      expect(content).not.toContain('unavailable:local')
      if (format === 'csv') {
        session.picker.next = 'fail'
        await save.click()
        await expect(page.getByRole('alert')).toContainText('writable folder')
        expect(await text.textContent()).toBe(content)
      }
      const before = session.reports.length
      await save.click()
      await expect.poll(() => session?.reports.length).toBe(before + 1)
      expect(session.reports.at(-1)?.format).toBe(format)
      expect(session.reports.at(-1)?.content).toBe(content)
    }
    const reviewed = session.reports.at(-1)!.content
    expect(JSON.parse(reviewed).pairs).toHaveLength(1)
    // A reply for an earlier format must not replace the most recent selection.
    await page.evaluate(async () => {
      for (const format of ['csv', 'html', 'json']) {
        document.querySelector<HTMLButtonElement>('[data-format="' + format + '"]')!.click()
        await Promise.resolve()
      }
    })
    await expect(button('Save JSON')).toBeEnabled()
    expect(await text.textContent()).toBe(reviewed)
    await page.setViewportSize({ width: 1440, height: 900 })
    await button('Back').click()
    await expect(button('Export comparison')).toBeFocused()
    await expect(page.getByRole('combobox', { name: 'Measurement', exact: true })).toHaveValue(
      'first_answer_ns'
    )
    await page.locator('.slots .link').first().click()
    await button('Delete run').click()
    await dialog.getByRole('checkbox').check()
    await button('Export ' + title).click()
    await expect(button('Save JSON')).toBeEnabled()
    expect(await text.textContent()).toBe(reviewed)
    await button('Back').click()
    await expect(dialog).not.toBeVisible()
    await button('Delete run').click()
    await expect(dialog.getByRole('checkbox')).not.toBeChecked()
    await expect(button('Delete run and comparisons')).toBeDisabled()
    await button('Cancel').click()
    expect(session.errors).toEqual([])
    expect(session.network).toEqual([])
  } finally {
    await session?.close()
    await rm(profile, { recursive: true, force: true })
  }
})
