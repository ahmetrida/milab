import { tick } from 'svelte'
import { call, message } from './bridge'
import { recent, runAction } from './runtime'
import { ui, closeDialog, openDialog, go, toast } from './store.svelte'
import type { Entry, RecordKind, SavedComparison } from './contracts'

export function clearComparison() {
  ui.comparison = null
  ui.group = null
}

export function startCompare(run: Entry) {
  ui.selected = [run]
  clearComparison()
  go('compare')
}

export function rename(item: Entry | SavedComparison) {
  ui.edit = {
    kind: 'run_id' in item ? 'run' : 'comparison',
    id: 'run_id' in item ? item.run_id : item.id,
    title: item.title || '',
    revision: item.revision
  }
  openDialog('rename')
}

async function refreshRecords() {
  ui.historyRevision++
  try {
    await recent()
  } catch (e) {
    ui.problem = message(e)
  }
}

export function saveName(title: string) {
  return runAction(async () => {
    if (ui.modal === 'saveComparison' && ui.comparison) {
      const current = ui.comparison
      ui.group = await call('save_comparison', {
        title,
        ids: current.runs.map((r) => r.run_id),
        method: current.pairs[0].method_version
      })
      ui.savedOffset = 0
      ui.savedOrder = 'newest'
      ui.savedQuery = ''
      toast('Comparison saved on this device.')
    } else if (ui.edit && ui.modal === 'rename') {
      const { id, kind, revision } = ui.edit
      const changed = await call('rename', { id, kind, revision, title })
      if (kind === 'run') {
        if (ui.result?.run_id === id) Object.assign(ui.result, changed)
        for (const row of [...ui.selected, ...(ui.comparison?.runs || [])]) {
          if (row.run_id === id) Object.assign(row, changed)
        }
      } else if (ui.group?.id === id) Object.assign(ui.group, changed)
      toast(kind === 'run' ? 'Run renamed.' : 'Comparison renamed.')
    } else return
    ui.edit = null
    closeDialog(true)
    await refreshRecords()
  })
}

export function openSaved(item: SavedComparison) {
  return runAction(async () => {
    const nav = ui.navigation
    const selection = ui.selected.map((r) => r.run_id).join()
    const current = await call('open_comparison', { id: item.id })
    if (
      ui.route !== 'compare' ||
      nav !== ui.navigation ||
      ui.modal ||
      selection !== ui.selected.map((r) => r.run_id).join()
    )
      return
    ui.group = current.saved
    ui.comparison = current.comparison
    ui.selected = [...current.comparison.runs]
    await tick()
    const heading = document.getElementById('comparison-title')
    heading?.focus({ preventScroll: true })
    window.scrollTo({ top: 0, behavior: 'instant' })
  })
}

export function reviewDelete(kind: RecordKind, id: string) {
  const nav = ui.navigation
  return runAction(async () => {
    const view = await call('review_delete', { kind, id })
    if (ui.navigation !== nav || ui.modal) {
      await call('discard_delete', { token: view.token })
      return
    }
    ui.deletion = view
    openDialog('delete')
  })
}

export function dismissEdit() {
  const pending = ui.deletion
  ui.deletion = null
  ui.edit = null
  closeDialog(true)
  if (pending) {
    void call('discard_delete', { token: pending.token }).catch((e) => {
      ui.problem = message(e)
    })
  }
}

export function confirmDelete(includeLinked: boolean) {
  return runAction(async () => {
    const review = ui.deletion
    if (!review) return
    try {
      await call('delete', { token: review.token, confirm: true, include_linked: includeLinked })
    } catch (e) {
      // The worker consumes even a failed confirmation. A retry needs a new review.
      ui.deletion = null
      closeDialog(true)
      await refreshRecords()
      throw e
    }
    ui.deletion = null
    closeDialog(true)
    if (review.kind === 'run') {
      ui.selected = ui.selected.filter((row) => row.run_id !== review.id)
      if (ui.comparison?.runs.some((row) => row.run_id === review.id)) clearComparison()
      if (ui.result?.run_id === review.id) ui.result = null
      ui.activeId = ''
      go('results', false, true)
      toast(review.linked.length ? 'Run and linked comparisons deleted.' : 'Run deleted.')
    } else {
      if (ui.group?.id === review.id) {
        clearComparison()
        ui.selected = []
      }
      toast('Comparison deleted. All source runs are still in history.')
      document.getElementById('saved-title')?.focus({ preventScroll: true })
    }
    await refreshRecords()
  })
}
