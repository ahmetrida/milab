import { call, message, onWorkerLoss, openResource } from './bridge'
import {
  ui,
  prefs,
  byTag,
  go,
  browse,
  detail,
  toast,
  openDialog,
  closeDialog,
  primaryOS,
  pendingPrompts
} from './store.svelte'
import { suggestModel, workloadId } from './models'
import { inventoryChanges, verifiedChoice } from './inventory'
import { readingLifetime } from './readings'
import { agreementVersion } from './preferences'
import type { Activity, Destination, Entry, Library } from './contracts'

let disconnected: Library | undefined
const art = [0, 1, 2, 3, 4, 5, 1, 2, 1, 1, 3, 3, 7, 6, 5, 0]
function updateLibrary(value: Library) {
  if (!value.version) disconnected = value
  const previous = ui.online ? ui.inventory : null
  ui.version = value.version || ''
  ui.online = !!value.version
  ui.device = value.machine
  ui.readingsStale = !readingLifetime(value.machine.observed_at)
  ui.models = value.models.map((m, i) => ({ ...m, art: art[i] ?? i % 8 }))
  ui.inventory = ui.models.filter((m) => m.local)
  ui.modelChanges = previous && ui.online ? inventoryChanges(previous, ui.inventory) : ''
  ui.suggestions = value.suggestions
  if (!ui.online) return
  if (ui.expanded && !byTag(ui.expanded)) ui.expanded = ''
  if (ui.lab.model && !verifiedChoice(ui.inventory, ui.lab.model, ui.lab.digest)) {
    const selected = byTag(ui.lab.model)
    ui.lab.info = !selected?.local
      ? 'The selected model is no longer listed. Choose another installed model.'
      : selected.problem ||
        'The selected model changed. Check its source and select the intended version again.'
    ui.lab.model = ''
    ui.lab.digest = ''
    ui.lab.error = ''
    ui.lab.autoSelect = false
    return
  }
  // A background refresh must not replace an existing selection with a new arrival.
  if (!previous || !ui.lab.model) suggestModel()
  else if (ui.lab.autoSelect && byTag(ui.lab.model)?.fit !== 'Recommended') {
    ui.lab.info = 'The selected model is still installed. Check its current hardware fit before testing.'
  }
}
export async function recent() {
  const page = await call('history', { query: '', offset: 0 })
  ui.records = page.items.filter((r) => r.status !== 'running').slice(0, 3)
}
let pollTimer: ReturnType<typeof setTimeout>
let watching = false
let checkAgain = false
let ownRun = ''
function track(a: Activity) {
  ui.activity = a
  if (a.run?.owned) ownRun = a.run.id
  if (a.run && !a.run.finished) {
    ui.jobs = {
      kind: 'run',
      id: a.run.id,
      model: a.run.model || 'Local benchmark',
      label: a.run.label,
      owned: a.run.owned
    }
  } else if (a.download?.state === 'running') {
    ui.jobs = {
      kind: 'download',
      id: a.download.id,
      model: a.download.model,
      label: a.download.stage,
      owned: a.download.owned
    }
  } else ui.jobs = null
  if (ui.jobs) {
    ui.lastModel = ui.jobs.model
    ui.lastLabel = ui.jobs.label
    ui.lastJob = ui.jobs.id
    ui.lastKind = ui.jobs.kind
  }
}
export function stopWatching() {
  clearTimeout(pollTimer)
}
onWorkerLoss((error) => {
  stopWatching()
  checkAgain = false
  ui.workerLost ||= ui.ready
  ui.ready = false
  ui.bootError = message(error)
  loseConnection(error)
  ui.review = null
  ui.deletion = null
  ui.jobs = null
  ownRun = ''
  ui.activity = { run: null, download: null }
  closeDialog(true)
})

export function followRun(entry: Entry) {
  ui.lastJob = entry.run_id
  ui.lastKind = 'run'
  ui.lastModel = entry.model
  ui.lastLabel = entry.label
  go('work', true)
  void watch()
}
export async function watch() {
  if (!ui.ready) return
  if (watching) {
    checkAgain = true
    return
  }
  watching = true
  ui.checkingActivity = true
  stopWatching()
  try {
    const data = await call('activity', {})
    // A stopped writer cannot promise a saved status. Pause automatic polling
    // until the user can restore space or folder access and check again.
    ui.pollError = data.run?.storage_pending ? data.run.error || 'Check history storage.' : ''
    const before = ui.lastJob
    track(data)
    if (ui.stopped && ui.online && !ui.jobs?.owned) updateLibrary(await call('disconnect', {}))
    if (before && !ui.jobs) {
      if (ui.modal === 'cancel' || ui.modal === 'stop') closeDialog(true)
      const checkConnection = data.run?.id === ownRun && data.run?.status === 'failed'
      ownRun = ''
      await recent()
      if ((ui.lastKind === 'download' || checkConnection || modelScreen()) && ui.online)
        await refreshLibrary()
      if (ui.route !== 'work') {
        if (ui.lastKind === 'run')
          toast(
            data.run?.status === 'complete'
              ? 'Benchmark saved in Benchmark Results.'
              : 'The benchmark ended. Check Benchmark Results for details.'
          )
        else toast(data.download?.stage || 'Check the Model Library for updates.')
      }
    }
  } catch (e) {
    if (ui.ready) ui.pollError = message(e)
  } finally {
    watching = false
    ui.checkingActivity = false
    if (checkAgain) {
      checkAgain = false
      void watch()
    } else if (ui.jobs && !ui.pollError) pollTimer = setTimeout(watch, 650)
  }
}
export async function initialize() {
  stopWatching()
  ui.ready = false
  ui.bootError = ''
  ui.pollError = ''
  ui.problem = ''
  try {
    const startup = await call('hello', {})
    ui.windowsValidation = startup.windows_validation === true
    updateLibrary(startup.library)
    ui.workloads = startup.workloads
    ui.guideOS = primaryOS()
    track(startup.activity)
    await recent()
    ui.historyRevision++
    ui.ready = true
    ui.fault = ''
    if (ui.workerLost) {
      ui.workerLost = false
      toast('Local history reopened. Connect to Ollama when you’re ready.')
    }
    if (ui.jobs) void watch()
  } catch (e) {
    ui.bootError = message(e)
  }
}
export async function runAction(action: () => Promise<void>) {
  if (ui.working) return
  ui.working = true
  ui.problem = ''
  try {
    await action()
  } catch (e) {
    if (!ui.bootError) ui.problem = message(e)
  } finally {
    ui.working = false
  }
}
export async function connect() {
  if (!ui.ready || ui.connecting) return
  const accepted = prefs.accepted === agreementVersion
  if (!accepted && (!ui.setupTerms || !ui.setupUse)) {
    openDialog('setup')
    return
  }
  ui.connecting = true
  ui.fault = ''
  ui.problem = ''
  try {
    const library = await call('connect', {
      terms: accepted || ui.setupTerms,
      usage: accepted || ui.setupUse
    })
    updateLibrary(library)
    prefs.accepted = agreementVersion
    ui.stopped = false
    closeDialog(true)
    toast('Connected to Ollama ' + ui.version + '.')
  } catch (e) {
    loseConnection(e)
    if (ui.ready && ui.modal !== 'setup') openDialog('setup')
  } finally {
    ui.connecting = false
  }
}
export async function disconnect() {
  await runAction(async () => {
    updateLibrary(await call('disconnect', {}))
    ui.fault = ''
    ui.stopped = true
    closeDialog(true)
    toast('Disconnected. Your local Ollama service is unchanged.')
  })
}
export function power() {
  if (!ui.ready) return
  ui.drawer = false
  if (ui.jobs?.owned) openDialog('stop')
  else if (ui.online) void disconnect()
  else if (prefs.accepted === agreementVersion) void connect()
  else openDialog('setup')
}
function loseConnection(e: unknown) {
  ui.fault = message(e)
  if (disconnected) {
    // Keep the fit decisions with the readings and timestamp that produced them.
    updateLibrary(disconnected)
  } else {
    ui.online = false
    ui.version = ''
    ui.inventory = []
  }
}

async function refreshLibrary(automatic = false) {
  if (ui.checkingModels || ui.review) return
  ui.checkingModels = true
  try {
    updateLibrary(await call('refresh', {}))
    ui.fault = ''
  } catch (e) {
    loseConnection(e)
    // Automatic checks surface connection loss inline, without opening setup.
    if (!automatic) throw e
  } finally {
    ui.checkingModels = false
  }
}

const modelScreen = () => ui.route === 'library' || ui.route === 'lab'

// Check on entry or return from another window while connected and idle.
// Refresh invalidates an approval in the worker, so never interrupt a review.
export function checkInventory() {
  if (
    !modelScreen() ||
    !ui.ready ||
    !ui.online ||
    ui.stopped ||
    ui.connecting ||
    ui.working ||
    ui.jobs ||
    ui.checkingActivity ||
    ui.modal ||
    ui.review
  )
    return
  void refreshLibrary(true)
}

export async function refresh() {
  if (ui.jobs || ui.review || ui.checkingModels || ui.connecting) return
  await runAction(async () => {
    await refreshLibrary()
    toast(ui.online ? 'Device and model information refreshed.' : 'Device readings refreshed.')
  })
}
export async function review() {
  if (ui.checkingModels || ui.checkingActivity || pendingPrompts()) return
  if (!ui.online) {
    openDialog('setup')
    return
  }
  const model = byTag(ui.lab.model)
  if (!model?.digest || model.digest !== ui.lab.digest) {
    ui.lab.error = 'Select an installed local model again.'
    return
  }
  ui.lab.error = ''
  await runAction(async () => {
    const navigation = ui.navigation
    const request = () => ({
      ...ui.lab.params,
      preset: workloadId(),
      model: ui.lab.model,
      digest: ui.lab.digest,
      custom: ui.lab.mode === 'custom' ? [...ui.lab.custom] : []
    })
    const plan = request()
    const approval = await call('review', plan)
    if (
      navigation !== ui.navigation ||
      ui.modal ||
      !ui.online ||
      pendingPrompts() ||
      JSON.stringify(plan) !== JSON.stringify(request())
    ) {
      void call('discard', { review_id: approval.review_id }).catch(() => {})
      if (ui.route === 'lab')
        ui.lab.error = 'The plan changed during review. Review the current settings again.'
      return
    }
    ui.review = approval
    openDialog('review')
  })
  if (ui.problem && !ui.modal) {
    ui.lab.error = ui.problem
    ui.problem = ''
  }
}
export async function start() {
  const r = ui.review
  if (!r || ui.jobs) return
  await runAction(async () => {
    const job = await call('start', { review_id: r.review_id })
    ownRun = job.id
    ui.review = null
    ui.lastModel = r.model
    ui.lastLabel = r.label
    ui.lastJob = job.id
    ui.lastKind = 'run'
    go('work', true)
    await watch()
  })
  if (ui.ready && ui.problem && ui.modal === 'review' && ui.review === r) {
    // A start attempt consumes the approval even if reservation failed.
    // Keep the draft and make the next start require a fresh review.
    ui.lab.error = ui.problem
    discard()
  }
}
export async function download(tag: string) {
  if (ui.checkingModels || ui.checkingActivity) return
  if (!ui.online) {
    openDialog('setup')
    return
  }
  const model = byTag(tag)
  if (!model?.downloadable || !model.manifest || ui.jobs) return
  const manifest = model.manifest
  await runAction(async () => {
    const task = await call('download', { tag, manifest, confirm: true })
    ui.lastModel = tag
    ui.lastLabel = 'Downloading'
    ui.lastJob = task.id
    ui.lastKind = 'download'
    go('work', true)
    await watch()
  })
}
export async function cancel(stop = false) {
  const task = ui.jobs
  if (!task?.owned) return
  await runAction(async () => {
    const activity = await call('cancel', { id: task.id })
    track(activity)
    closeDialog(true)
    if (stop) ui.stopped = true
    await watch()
  })
}
export function discard() {
  if (ui.review) void call('discard', { review_id: ui.review.review_id }).catch(() => {})
  ui.review = null
  closeDialog()
}
export async function external(destination: Destination) {
  try {
    await openResource(destination)
  } catch (e) {
    if (ui.modal) ui.problem = message(e)
    else toast(message(e))
  }
}
export function showLatest() {
  if (ui.lastKind === 'run') detail(ui.lastJob)
  else browse(-1, ui.lastModel)
}
