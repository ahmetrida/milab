import { test as base, expect, type Page } from '@playwright/test'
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
export async function launch(page: Page, profile: string) {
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
  let sequence = 0
  const exited = once(child, 'exit')
  child.stderr.resume()
  page.on('pageerror', (err) => errors.push(err.message))
  await page.exposeFunction('testInvoke', async (command: string, params: Record<string, unknown>) => {
    let request
    if (command === 'request') request = params.message
    else if (command === 'save_report') request = { op: 'export', args: params }
    else throw Error('Unexpected native command in offline tests')
    if (!request || typeof request !== 'object') throw Error('Missing desktop request')
    const id = ++sequence
    child.stdin.write(JSON.stringify({ ...request, v: 1, id }) + '\n')
    const { value, done } = await replies.next()
    if (done) throw Error('Worker exited unexpectedly')
    const packet = JSON.parse(value)
    if (packet.id !== id || packet.v !== 1) throw Error('Worker reply mismatch')
    if (packet.error) throw Error(packet.error)
    if (command === 'save_report') {
      reports.push({ format: String(params.format), content: packet.result.content })
      return true
    }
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
  return { errors, network, reports, close }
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
