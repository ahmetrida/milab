import { tick } from 'svelte'
import type {
  Activity,
  Comparison,
  Device,
  Deletion,
  Edit,
  Entry,
  Order,
  RunStatus,
  SavedComparison,
  ReportSource,
  Format,
  HistoryPage,
  Model,
  Result,
  Review,
  Theme,
  Workload
} from './contracts'
import { defaults, freshPreferences, parsePreferences, preferenceKey } from './preferences'
import { descriptions, lessons } from './learning.json'
export { descriptions, lessons }

export const tasks = [
  'Everyday',
  'Writing',
  'Coding',
  'Research',
  'Reasoning',
  'Study',
  'Planning',
  'Mathematics',
  'Analysis',
  'Instruction following'
]
export const levels = ['Easy', 'Intermediate', 'Advanced', 'All']
export const names: Record<string, string> = {
  home: 'Overview',
  library: 'Model Library',
  lab: 'Benchmark Lab',
  results: 'Benchmark Results',
  compare: 'Comparison',
  learn: 'Learning Hub',
  settings: 'Settings',
  details: 'Run details',
  lesson: 'Lesson',
  guide: 'Guide',
  work: 'Activity',
  report: 'Export report'
}
export const pages = ['home', 'library', 'lab', 'results', 'compare', 'learn', 'settings']
export const icons: Record<string, string> = {
  home: 'LayoutGrid',
  library: 'Layers',
  lab: 'FlaskConical',
  results: 'ChartNoAxesColumn',
  compare: 'ArrowLeftRight',
  learn: 'BookOpen',
  settings: 'Settings2',
  details: 'ChartNoAxesColumn',
  guide: 'Compass',
  lesson: 'BookOpen',
  report: 'FileText'
}
export const repo = 'https://github.com/ahmetrida/milab'
const artwork = import.meta.glob<string>('../assets/object-*.webp', { eager: true, import: 'default' })
export const object = (i: number) => artwork['../assets/object-' + i + '.webp']
export const osMotion = matchMedia('(prefers-reduced-motion: reduce)')
export const osTheme = matchMedia('(prefers-color-scheme: dark)')
let prefWarning = false
function read() {
  try {
    return parsePreferences(localStorage.getItem(preferenceKey))
  } catch {
    prefWarning = true
    return freshPreferences()
  }
}
export const prefs = $state(read())
export type Modal =
  | 'setup'
  | 'runtime'
  | 'device'
  | 'fit'
  | 'download'
  | 'cancel'
  | 'search'
  | 'document'
  | 'review'
  | 'rename'
  | 'saveComparison'
  | 'delete'
  | 'stop'
  | 'reset'
  | ''
export type Mode = 'quick' | 'exact' | 'strict' | 'task' | 'full' | 'custom'
export type DisplayModel = Model & { art: number }
interface JobView {
  id: string
  model: string
  label: string
  kind: 'run' | 'download'
  owned: boolean
}
export const ui = $state({
  ready: false,
  windowsValidation: false,
  bootError: '',
  workerLost: false,
  draftWarning: false,
  dismissedRun: '',
  dismissedTransfer: '',
  prefWarning,
  prefWriteFailed: false,
  drawer: false,
  theme: osTheme.matches,
  reduce: osMotion.matches,
  section: 'home',
  route: 'home',
  navigation: 0,
  notice: '',
  modal: '' as Modal,
  parameter: '',
  problem: '',
  working: false,
  online: false,
  connecting: false,
  version: '',
  stopped: false,
  fault: '',
  setupTerms: false,
  setupUse: false,
  device: null as Device | null,
  readingsStale: true,
  models: [] as DisplayModel[],
  inventory: [] as DisplayModel[],
  checkingModels: false,
  modelChanges: '',
  suggestions: {} as Record<string, string[]>,
  task: -1,
  more: false,
  libTask: -1,
  libQuery: '',
  filter: 'All',
  expanded: '',
  libPage: 0,
  list: false,
  records: [] as Entry[],
  history: null as HistoryPage | null,
  resultQuery: '',
  trialPage: 0,
  resultOffset: 0,
  resultOrder: 'newest' as Order,
  resultStatus: 'all' as RunStatus,
  historyRevision: 0,
  savedQuery: '',
  savedOffset: 0,
  savedOrder: 'newest' as Order,
  group: null as SavedComparison | null,
  edit: null as Edit | null,
  deletion: null as Deletion | null,
  activeId: '',
  result: null as Result | null,
  selected: [] as Entry[],
  comparison: null as Comparison | null,
  reportMode: 'html' as Format,
  reportSource: null as ReportSource | null,
  compareMetric: 'elapsed_ns',
  activity: { run: null, download: null } as Activity,
  jobs: null as JobView | null,
  lastJob: '',
  lastLabel: '',
  lastModel: '',
  lastKind: 'run' as 'download' | 'run',
  pollError: '',
  checkingActivity: false,
  lab: {
    model: '',
    digest: '',
    autoSelect: true,
    mode: 'quick' as Mode,
    task: 0,
    level: 0,
    params: { ...prefs.config },
    advanced: false,
    custom: [] as string[],
    originals: [] as (string | null)[],
    removed: null as { index: number; text: string; original: string | null } | null,
    preview: [] as string[],
    reading: false,
    promptIssue: '',
    draft: '',
    promptPage: 0,
    changed: prefs.config.output_tokens !== defaults.output_tokens,
    info: '',
    error: ''
  },
  workloads: [] as Workload[],
  review: null as Review | null,
  setting: 'Appearance',
  defaultsDraft: { ...prefs.config },
  lesson: 0,
  guide: 0,
  step: 0,
  studyTab: 'All',
  studyQuery: '',
  answers: {} as Record<number, number>,
  sliders: {} as Record<number, number>,
  guideModel: 'smollm2:135m',
  guideOS: ''
})
export const defaultsDirty = () =>
  (Object.keys(defaults) as (keyof typeof defaults)[]).some((k) => ui.defaultsDraft[k] !== prefs.config[k])
export const pendingPrompts = () =>
  ui.lab.mode === 'custom' && (!!ui.lab.draft.trim() || ui.lab.reading || ui.lab.preview.length > 0)
export const motionOff = () => prefs.quiet || ui.reduce
export const dark = () => (prefs.theme === 'system' ? ui.theme : prefs.theme === 'dark')
export const primaryOS = () => (ui.device?.os === 'Darwin' ? 'macOS' : ui.device?.os || 'Unavailable')
export function persist() {
  try {
    localStorage.setItem(preferenceKey, JSON.stringify(prefs))
    ui.prefWriteFailed = false
  } catch {
    ui.prefWriteFailed = true
  }
}
export async function preferenceFeedback(success: string) {
  await tick()
  if (!ui.prefWriteFailed) toast(success)
}
export const number = (x: number | null | undefined, places = 1) =>
  x != null && Number.isFinite(x)
    ? x.toLocaleString('en-GB', { maximumFractionDigits: places })
    : 'Unavailable'
export function bytes(n: number | null | undefined) {
  if (n == null || !Number.isFinite(n) || n < 0) return 'Unavailable'
  return n >= 1e9
    ? number(n / 1e9, 2) + ' GB'
    : n >= 1e6
      ? number(n / 1e6) + ' MB'
      : n >= 1000
        ? number(n / 1000) + ' KB'
        : n + ' bytes'
}
export const when = (date: string) =>
  Number.isFinite(Date.parse(date))
    ? new Date(date).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
    : 'Time unavailable'
export const runLabel = (entry: Entry) =>
  [entry.title, entry.model, entry.label].filter(Boolean).join(' · ')
export const byTag = (tag: string) => ui.models.find((m) => m.tag === tag)
let clearTimer: ReturnType<typeof setTimeout>
export function toast(text: string) {
  ui.notice = text
  clearTimeout(clearTimer)
  clearTimer = setTimeout(() => (ui.notice = ''), 4600)
}
const dialogs: { name: Modal; parameter: string; problem: string }[] = []
export function openDialog(name: Modal, parameter = '', stack = false) {
  if (stack && ui.modal) dialogs.push({ name: ui.modal, parameter: ui.parameter, problem: ui.problem })
  else dialogs.length = 0
  ui.modal = name
  ui.parameter = parameter
  ui.problem = ''
}
export const readDoc = (key: string) => openDialog('document', key, true)
export function closeDialog(all = false) {
  if (all) dialogs.length = 0
  const last = dialogs.pop()
  ui.modal = last?.name ?? ''
  ui.parameter = last?.parameter ?? ''
  ui.problem = last?.problem ?? ''
}

interface Position {
  info?: { name: 'device' | 'fit' | 'setup'; parameter: string }
  route: string
  section: string
  y: number
  focus: string
  lesson: number
  guide: number
  step: number
  activeId: string
}
const trail: Position[] = []
const scroll = new Map<string, number>()
function focusPage(y = 0, key = '') {
  tick().then(() => {
    const target = key
      ? document.querySelector<HTMLElement>('[data-focus="' + CSS.escape(key) + '"]')
      : null
    ;(target || document.getElementById('routeTitle'))?.focus({ preventScroll: true })
    window.scrollTo({ top: y, behavior: 'instant' })
    if (target) {
      const bounds = target.getBoundingClientRect()
      if (bounds.top < 80 || bounds.bottom > innerHeight)
        target.scrollIntoView({ block: 'center', behavior: 'instant' })
    }
  })
}
export function go(route: string, sub = false, restore = false, returnFocus = '') {
  if (!Object.hasOwn(names, route)) return
  ui.navigation++
  scroll.set(ui.route, scrollY)
  if (sub && ui.route !== route) {
    trail.push({
      route: ui.route,
      section: ui.section,
      y: scrollY,
      focus: returnFocus || (document.activeElement as HTMLElement)?.dataset.focus || '',
      info:
        (route === 'lesson' && (ui.modal === 'device' || ui.modal === 'fit')) ||
        (route === 'guide' && ui.modal === 'setup')
          ? { name: ui.modal, parameter: ui.parameter }
          : undefined,
      lesson: ui.lesson,
      guide: ui.guide,
      step: ui.step,
      activeId: ui.activeId
    })
    if (trail.length > 24) trail.shift()
  }
  if (!sub) {
    ui.section = route
    trail.length = 0
  }
  ui.drawer = false
  closeDialog(true)
  ui.route = route
  focusPage(restore ? scroll.get(route) : 0)
}
export function back() {
  const last = trail.pop()
  if (!last) {
    go(ui.section, false, true)
    return
  }
  closeDialog(true)
  ui.navigation++
  ui.route = last.route
  ui.section = last.section
  ui.lesson = last.lesson
  ui.guide = last.guide
  ui.step = last.step
  ui.activeId = last.activeId
  focusPage(last.y, last.focus)
  if (last.info && !(last.info.name === 'setup' && ui.online))
    openDialog(last.info.name, last.info.parameter)
}
export function chooseTask(i: number) {
  ui.task = i
  if (i >= 5) ui.more = true
}
export function browse(task = -1, tag = '') {
  ui.libTask = task
  ui.libQuery = ''
  ui.filter = 'All'
  ui.libPage = 0
  ui.expanded = tag
  go('library')
}
export function lesson(i: number, returnFocus = '') {
  go('lesson', true, false, returnFocus)
  ui.lesson = i
}
export function guide(i: number) {
  go('guide', true)
  ui.guide = i
  ui.step = 0
}
export function report(source: ReportSource) {
  ui.reportSource = source
  go('report', true)
}
export function detail(id: string) {
  if (ui.result?.run_id !== id) {
    ui.result = null
    ui.trialPage = 0
  }
  go('details', true)
  // The return trail keeps the opener, including the Lab and Overview.
  ui.section = 'results'
  ui.activeId = id
}
export function setTheme(mode: Theme, el?: HTMLElement) {
  const apply = () => {
    prefs.theme = mode
  }
  if (!el || motionOff() || !document.startViewTransition || matchMedia('(forced-colors:active)').matches)
    return apply()
  const rect = el.getBoundingClientRect()
  document.documentElement.style.setProperty(
    '--reveal',
    rect.left + rect.width / 2 + 'px ' + (rect.top + rect.height / 2) + 'px'
  )
  const transition = document.startViewTransition(async () => {
    apply()
    await tick()
  })
  transition.ready.catch(() => {})
}
