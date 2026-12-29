import { test, expect, launch } from './session'
import { execFileSync } from 'node:child_process'
import { mkdtemp, rm } from 'node:fs/promises'
import path from 'node:path'
import { tmpdir } from 'node:os'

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
