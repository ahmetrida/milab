import { invoke } from '@tauri-apps/api/core'
import type { Commands, Destination, Format, Preview, ReportSource } from './contracts'

let pending: Promise<void> = Promise.resolve()

/** Serialize access to the worker. Never retry a request whose reply may have been lost. */
function enqueue<T>(action: () => Promise<T>) {
  const work = pending.then(action)
  pending = work.then(
    () => undefined,
    () => undefined
  )
  return work
}

export function call<K extends keyof Commands>(op: K, args: Commands[K][0]): Promise<Commands[K][1]> {
  return enqueue(() => invoke<Commands[K][1]>('request', { message: { op, args } }))
}

export const previewReport = (source: ReportSource, format: Format) =>
  enqueue(() => invoke<Preview>('preview_report', { source, format }))
export const saveReport = (source: ReportSource, format: Format, digest: string) =>
  enqueue(() => invoke<boolean>('save_report', { source, format, digest }))
export const openResource = (resource: Destination) => invoke<void>('open_resource', { resource })

export function message(e: unknown) {
  if (e && typeof e === 'object' && 'message' in e && typeof e.message === 'string') return e.message
  return 'Meridian couldn’t complete this action. Check the local worker and try again.'
}
