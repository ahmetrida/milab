import { call, message, openResource, saveReport } from './bridge'
import {
  ui,
  prefs,
  byTag,
  go,
  detail,
  toast,
  openDialog,
  closeDialog,
  primaryOS,
  type DisplayModel
} from './store.svelte'
import { workloadId } from './models'
import { agreementVersion } from './preferences'
import type { Activity, Destination, Library } from './contracts'

const art = [0, 1, 2, 3, 4, 5, 1, 2, 1, 1, 3, 3, 7, 6, 5, 0]
function updateLibrary(value: Library) {
  ui.version = value.version || ''
  ui.online = !!value.version
  ui.device = value.machine
  ui.models = value.models.map((m, i) => ({ ...m, art: art[i] ?? i % 8 }))
  ui.inventory = ui.models.filter((m) => m.local)
  ui.suggestions = value.suggestions
  if (!ui.online) return
  const usable = (m: DisplayModel) => m.local && !m.problem && !!m.digest
  const current = byTag(ui.lab.model)
  if (ui.lab.model && (!current || !usable(current) || current.digest !== ui.lab.digest)) {
    ui.lab.info = 'The previous model is missing or changed. Choose an installed variant again.'
    ui.lab.model = ''
    ui.lab.digest = ''
    return
  }
  if (!ui.lab.model) {
    const preferred = ui.inventory.find(
      (m) => m.tag === prefs.defaultModel && m.digest === prefs.defaultDigest && usable(m)
    )
    const suggested = ui.inventory.find((m) => usable(m) && !m.external && m.fit !== 'Not Recommended')
    const first = preferred || suggested || ui.inventory.find(usable)
    if (first) {
      ui.lab.model = first.tag
      ui.lab.digest = first.digest || ''
      ui.lab.info = preferred
        ? 'Your preferred local model.'
        : first.external
          ? 'External installation. Verify its source before use.'
          : 'Selected from your installed text models. You can change it below.'
    }
  }
}
export async function recent() {
  const page = await call('history', { query: '', offset: 0 })
  ui.records = page.items.filter((r) => r.status !== 'running').slice(0, 3)
}
let pollTimer: ReturnType<typeof setTimeout>
let watching = false
function track(a: Activity) {
  ui.activity = a
  if (a.run && !a.run.finished) {
    ui.jobs = {
      kind: 'run',
      id: a.run.id,
      model: ui.lastModel || 'Local benchmark',
      label: ui.lastLabel || 'Benchmark running',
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
    ui.lastJob = ui.jobs.id
    ui.lastKind = ui.jobs.kind
  }
}
export function stopWatching() {
  clearTimeout(pollTimer)
}
export async function watch() {
  if (watching) return
  watching = true
  stopWatching()
  try {
    const data = await call('activity', {})
    ui.pollError = ''
    const before = ui.lastJob
    track(data)
    if (before && !ui.jobs) {
      await recent()
      if (ui.stopped && ui.online) updateLibrary(await call('disconnect', {}))
      if (ui.lastKind === 'download' && ui.online) updateLibrary(await call('refresh', {}))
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
    ui.pollError = message(e)
  } finally {
    watching = false
    if (ui.jobs && !ui.pollError) pollTimer = setTimeout(watch, 650)
  }
}
export async function initialize() {
  stopWatching()
  ui.ready = false
  ui.bootError = ''
  try {
    const startup = await call('hello', {})
    updateLibrary(startup.library)
    ui.workloads = startup.workloads
    ui.guideOS = primaryOS()
    track(startup.activity)
    await recent()
    ui.ready = true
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
    ui.problem = message(e)
  } finally {
    ui.working = false
  }
}
export async function connect() {
  if (ui.connecting) return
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
    ui.fault = message(e)
    ui.online = false
    if (ui.modal !== 'setup') openDialog('setup')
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
  ui.drawer = false
  if (ui.jobs?.owned) openDialog('stop')
  else if (ui.online) void disconnect()
  else if (prefs.accepted === agreementVersion) void connect()
  else openDialog('setup')
}
export async function refresh() {
  await runAction(async () => {
    try {
      updateLibrary(await call('refresh', {}))
      ui.fault = ''
      toast('Device and model information refreshed.')
    } catch (e) {
      ui.fault = message(e)
      if (ui.online) {
        ui.online = false
        ui.version = ''
        ui.inventory = []
        ui.models = ui.models.filter((m) => !m.local)
      }
      throw e
    }
  })
}
export async function review() {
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
    const preset = workloadId()
    ui.review = await call('review', {
      ...ui.lab.params,
      preset,
      model: model.tag,
      digest: model.digest!,
      custom: preset ? [] : [...ui.lab.custom]
    })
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
    ui.review = null
    ui.lastModel = r.model
    ui.lastLabel = r.label
    ui.lastJob = job.id
    ui.lastKind = 'run'
    go('work', true)
    await watch()
  })
}
export async function download(tag: string) {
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
    track(await call('cancel', { id: task.id }))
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
export const exportReport = () =>
  runAction(async () => {
    if (!ui.result) return
    if (await saveReport(ui.result.run_id, ui.reportMode)) toast('Redacted report saved.')
  })
export function showLatest() {
  if (ui.lastKind === 'run') detail(ui.lastJob)
  else go('library', false, true)
}
