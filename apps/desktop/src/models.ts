import { byTag, bytes, go, levels, tasks, ui, type DisplayModel, type Mode } from './store.svelte'
import type { Model } from './contracts'

export const official = (m: Model) => m.source || ''
export const modelSize = (m: Model) => bytes(m.size)
export const fits = (m: Model) => ({
  label: m.fit,
  hint: m.reason,
  tone: { Recommended: 'good', Conditional: 'lilac', 'Not Recommended': 'error', Unverified: 'warn' }[m.fit]
})
export function optionsFor(index: number) {
  return (ui.suggestions[tasks[index]] || []).map(byTag).filter((m): m is DisplayModel => !!m)
}
export function labFor(tag: string, task = -1) {
  const model = byTag(tag)
  ui.lab.model = tag
  ui.lab.digest = model?.digest || ''
  if (task >= 0) {
    ui.lab.task = task
    selectMode('task')
  }
  ui.lab.info = ''
  go('lab')
}
export function workloadId(mode = ui.lab.mode) {
  if (mode === 'task')
    return (
      'task-' +
      tasks[ui.lab.task].toLowerCase().replaceAll(' ', '-') +
      '-' +
      levels[ui.lab.level].toLowerCase() +
      '-v1'
    )
  return { quick: 'quick-check-v1', exact: 'exact-check-v1', full: 'complete-v1', custom: null }[mode]
}
export const workload = () => ui.workloads.find((p) => p.id === workloadId())
export function selectMode(mode: Mode) {
  ui.lab.mode = mode
  ui.lab.promptPage = 0
  ui.lab.error = ''
  const chosen = workload()
  if (!ui.lab.changed) ui.lab.params.output_tokens = chosen?.output_tokens ?? 512
}
