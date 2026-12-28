import { invoke } from '@tauri-apps/api/core'
import type { Commands, Destination, Format } from './contracts'

let pending: Promise<void> = Promise.resolve()

/** Serialize access to the worker. Never retry a request whose reply may have been lost. */
export function call<K extends keyof Commands>(op: K, args: Commands[K][0]): Promise<Commands[K][1]> {
  const work = pending.then(() => invoke<Commands[K][1]>('request', { message: { op, args } }))
  pending = work.then(
    () => undefined,
    () => undefined
  )
  return work
}

export const saveReport = (id: string, format: Format) => invoke<boolean>('save_report', { id, format })
export const openResource = (resource: Destination) => invoke<void>('open_resource', { resource })

export function message(e: unknown) {
  if (e && typeof e === 'object' && 'message' in e && typeof e.message === 'string') return e.message
  return 'Meridian couldn’t complete this action. Check the local worker and try again.'
}
