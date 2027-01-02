import { test as base, expect, type Page } from '@playwright/test'
import { createHash } from 'node:crypto'
import type { ReportSource } from '../../src/contracts'
import { spawn } from 'node:child_process'
import { createInterface } from 'node:readline'
import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { once } from 'node:events'

/**
 * Renderer tests use actual bundled files and the packaged Python process.
 * Only the native message transport is replaced in this isolated test page.
 * The Rust supervisor and native file dialogs have their own tests.
 */
export async function launch(page: Page, profile: string, windowsValidation = false) {
  const folder = path.resolve('dist')
  const executable = path.resolve(
    'src-tauri/resources/worker/meridian-worker' + (process.platform === 'win32' ? '.exe' : '')
  )
  const child = spawn(executable, [], {
    cwd: profile,
    env: {
      PATH: process.env.PATH,
      SystemRoot: process.env.SystemRoot,
      TEMP: process.env.TEMP,
      TMP: process.env.TMP,
      HOME: profile,
      USERPROFILE: profile,
      LOCALAPPDATA: profile,
      XDG_DATA_HOME: profile
    }
  })
  const replies = createInterface({ input: child.stdout })[Symbol.asyncIterator]()
  const errors: string[] = []
  const network: string[] = []
  const reports: { format: string; content: string }[] = []
  const picker = { next: 'save' as 'save' | 'cancel' | 'fail' }
  const drafts: boolean[] = []
  const review = {
    accepted: false,
    fail: false,
    decisions: [] as string[],
    beforeAcceptance: [] as string[]
  }
  let sequence = 0
  const exited = once(child, 'exit')
  child.stderr.resume()
  page.on('pageerror', (err) => errors.push(err.message))
  await page.exposeFunction('testInvoke', async (command: string, params: Record<string, unknown>) => {
    if (command === 'review_package') {
      const decision = params.decision as { choice: string; revision?: string }
      const revision = 'a'.repeat(64)
      const { choice } = decision
      review.decisions.push(choice)
      if (choice === 'inspect') return windowsValidation && !review.accepted ? revision : null
      if (!windowsValidation) throw Error('Unexpected portable decision')
      if (choice === 'decline') return null
      if (choice !== 'accept' || decision.revision !== revision) throw Error('Wrong revision')
      if (review.fail) throw { kind: 'file', message: 'Could not save this decision.' }
      review.accepted = true
      return null
    }
    if (windowsValidation && !review.accepted) {
      review.beforeAcceptance.push(command)
      throw Error('The review must precede desktop commands')
    }
    let request
    if (command === 'draft') {
      if (typeof params.present !== 'boolean' || Object.keys(params).length !== 1)
        throw Error('Invalid draft flag')
      drafts.push(params.present)
      return
    }
    if (command === 'request') request = params.message
    else if (command === 'preview_report' || command === 'save_report') {
      const source = params.source as ReportSource
      const format = params.format
      request =
        source.kind === 'run'
          ? { op: 'export', args: { id: source.id, format } }
          : { op: 'export_comparison', args: { ids: source.ids, method: source.method, format } }
    } else throw Error('Unexpected native command in offline tests')
    if (!request || typeof request !== 'object') throw Error('Missing desktop request')
    const id = ++sequence
    child.stdin.write(JSON.stringify({ ...request, v: 1, id }) + '\n')
    const { value, done } = await replies.next()
    if (done) throw Error('Worker exited unexpectedly')
    const packet = JSON.parse(value)
    if (packet.id !== id || packet.v !== 1) throw Error('Worker reply mismatch')
    if (packet.error) throw Error(packet.error)
    if (command === 'preview_report' || command === 'save_report') {
      const content: string = packet.result.content
      const digest = createHash('sha256').update(content).digest('hex')
      if (command === 'preview_report') return { content, digest }
      if (digest !== params.digest) throw Error('Report changed after preview')
      const choice = picker.next
      picker.next = 'save'
      if (choice === 'cancel') return false
      if (choice === 'fail') throw Error('Choose a new filename in a writable folder.')
      reports.push({ format: String(params.format), content })
      return true
    }
    if (windowsValidation && 'op' in request && request.op === 'hello')
      return { ...packet.result, windows_validation: true }
    return packet.result
  })
  await page.addInitScript(() => {
    const bridge = window as unknown as { __TAURI_INTERNALS__: unknown; testInvoke: unknown }
    bridge.__TAURI_INTERNALS__ = { invoke: bridge.testInvoke }
  })
  await page.route('**/*', async (route) => {
    const url = new URL(route.request().url())
    if (
      url.origin !== 'http://tauri.localhost' ||
      (url.pathname !== '/' && !url.pathname.startsWith('/assets/'))
    ) {
      network.push(url.origin)
      return route.abort()
    }
    const file = path.resolve(folder, '.' + (url.pathname === '/' ? '/index.html' : url.pathname))
    if (!file.startsWith(folder + path.sep)) return route.abort()
    return route.fulfill({ path: file })
  })
  await page.goto('http://tauri.localhost/')
  async function close() {
    await page.close()
    child.stdin.end()
    const timeout = setTimeout(() => child.kill(), 8000)
    try {
      await exited
    } finally {
      clearTimeout(timeout)
    }
  }
  return { errors, network, reports, picker, drafts, review, close }
}

type Session = Awaited<ReturnType<typeof launch>>
export const test = base.extend<{ session: Session }>({
  session: async ({ page }, use) => {
    const profile = await mkdtemp(path.join(tmpdir(), 'meridian-ui-'))
    let session: Session | undefined
    try {
      session = await launch(page, profile)
      await use(session)
      expect(session.network).toEqual([])
      expect(session.errors).toEqual([])
    } finally {
      await session?.close()
      await rm(profile, { recursive: true, force: true })
    }
  }
})
export { expect }
