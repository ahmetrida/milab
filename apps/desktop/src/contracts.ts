/** The desktop protocol exposes evidence and constrained actions. No paths or free-form URLs. */
export type Theme = 'system' | 'light' | 'dark'
export type Format = 'json' | 'html' | 'csv'
export type ReportSource =
  { kind: 'run'; id: string } | { kind: 'comparison'; ids: string[]; method: string }
export interface Preview {
  content: string
  digest: string
}
export type Fit = 'Recommended' | 'Conditional' | 'Not Recommended' | 'Unverified'
export type Destination =
  | {
      site:
        | 'project'
        | 'ollama'
        | 'models'
        | 'releases'
        | 'security'
        | 'ollama_license'
        | 'model_import'
        | 'model_file'
    }
  | { site: 'model'; tag: string }
export interface Device {
  os: string
  machine: string
  cpu: string | null
  ram_total: number | null
  ram_available: number | null
  group_memory: { limit: number; usage: number } | null
  gpu_status: 'reported' | 'partial' | 'unavailable' | 'not_found' | 'error'
  disk_free: number | null
  observed_at: string
  gpus: { name: string; total: number; free: number }[]
}
export interface Model {
  tag: string
  name: string
  local: boolean
  external: boolean
  changed: boolean
  manifest: string | null
  digest: string | null
  quant: string | null
  size: number | null
  tasks: string[]
  note: string
  source: string | null
  fit: Fit
  reason: string
  estimate: number | null
  weights: number | null
  host_budget: number | null
  gpu_budget: number | null
  listed_quant: string | null
  problem: string | null
  downloadable: boolean
}
export interface Library {
  version: string | null
  machine: Device
  models: Model[]
  suggestions: Record<string, string[]>
}
export interface Workload {
  id: string
  label: string
  prompts: string[]
  repeats: number
  output_tokens: number
  keyed: boolean
}
export interface Settings {
  repeats: number
  output_tokens: number
  context_length: number
  seed: number
  temperature: number
  think: boolean | null
  cold_start: boolean
  observe_runtime: boolean
  request_timeout: number
  run_timeout: number
}
export interface Selection extends Settings {
  preset: string | null
  custom: string[]
  model: string
  digest: string
}
export interface Counts {
  total: number
  measured: number
  warmups: number
  unloaded: number
}
export interface Review extends Counts {
  review_id: string
  model: string
  digest: string
  version: string
  label: string
  prompts: string[]
  keyed: boolean
  maximum_output: number
  quant: string | null
  available_ram: number | null
  allocations: { context: number; resident: number; graphics: number; observed_at: string }[]
  capabilities: { thinking: boolean; max_context: number | null }
  warnings: string[]
  settings: Settings & { preset: string | null }
}
export interface Job {
  storage_pending?: boolean
  id: string
  model: string | null
  label: string
  planned: number
  completed: number
  answers: Summary['answers']
  status: string
  finished: boolean
  total: number
  saved: number
  error: string | null
  cancel_requested: boolean
  awaiting_update: boolean
  owned: boolean
}
export interface Transfer {
  pace?: { bytes_per_second: number; seconds_left: number } | null
  id: string
  state: string
  stage: string
  model: string
  total: number
  completed: number
  cancel_requested: number
  awaiting_update: boolean
  error: string | null
  owned: boolean
}
export interface Activity {
  run: Job | null
  download: Transfer | null
}
export type Order = 'newest' | 'oldest'
export type RunStatus = 'all' | 'complete' | 'running' | 'cancelled' | 'failed' | 'interrupted'
export type RecordKind = 'run' | 'comparison'
export interface SavedComparison {
  id: string
  title: string
  revision: string
  method: string
  created_at: string
  ids: string[]
  problem: string | null
}
export interface Edit {
  kind: RecordKind
  id: string
  title: string
  revision: string
}
export interface Deletion extends Edit {
  ids: string[]
  token: string
  linked: SavedComparison[]
}
export interface Entry {
  run_id: string
  title: string | null
  revision: string
  created_at: string
  model: string
  label: string
  status: string
  preset: string | null
  prompt_count: number
  repeats: number
  output_token_limit?: number | null
}
export interface Page<T> {
  items: T[]
  notice?: string
  offset: number
  limit: number
  total: number
}
export type HistoryPage = Page<Entry>
export interface Trial {
  prompt_index: number
  repeat: number
  warmup: boolean
  cold_start?: boolean
  status: string
  answer_state: string
  has_thinking: boolean | null
  grade: string | null
  grade_reason: string | null
  done_reason?: string
  elapsed_ns?: number
  first_output_ns?: number
  first_output_kind?: string
  first_answer_ns?: number
  output_tokens?: number
  prompt_tokens?: number
  load_ns?: number
  prompt_eval_ns?: number
  generation_ns?: number
  prompt_tokens_per_second?: number
  generation_tokens_per_second?: number | null
}
export interface Summary extends Entry {
  generation_rate_note?: string
  verified_workload: boolean
  observe_runtime: boolean | null
  request_timeout_seconds?: number
  run_timeout_seconds?: number
  error?: string
  model_digest?: string
  model_identity: string
  quantization?: string
  engine_version?: string
  evaluation_summary: null | {
    accuracy: number | null
    correct: number
    scored: number
    planned: number
    status: string
  }
  answers: {
    complete: number
    visible: number
    no_answer: number
    truncated: number
    thinking_only: number
    unknown: number
  }
  execution: {
    planned: number | null
    attempted: number
    completed: number
    failed: number
    unrecorded: number | null
    cancelled: number
    interrupted: number
  }
  findings: { completion: string; score: string; limits: string }
  interpretation_version: string
  median_elapsed_seconds: number | null
  elapsed_range_seconds: [number, number] | null
  elapsed_iqr_seconds: number | null
  timed_measured_trials: number
  run_elapsed_seconds?: number
  generation_options?: {
    temperature: number
    seed: number
    num_ctx?: number
    num_predict: number
    think?: boolean
  }
  runtime_observation?: { context_length: number | null; vram_reported: boolean | null }
  load_policy?: string
  limits: string[]
  hardware?: { processor?: string; logical_cpus?: number; machine?: string }
}
export interface Result extends Summary {
  host_load?: {
    cpu_intervals: number
    median_busy: number | null
    ram_samples: number
    lowest_available: number | null
  } | null
  memory: {
    state: 'off' | 'unavailable' | 'unmatched' | 'not_recorded' | 'unverified' | 'recorded' | 'incomplete'
    preflight_at: string | null
    available_bytes: number | null
    runtime_at: string | null
    resident_bytes: number | null
    vram_bytes: number | null
  }
  samples: Trial[]
  prompt_metrics: {
    prompt_index: number
    label: string
    completed: number
    attempted: number
    eligible: number
    correct: number
    count: number
    median: number | null
    min: number | null
    max: number | null
  }[]
}
interface Metric {
  unit: string
  left: { count: number; median: number | null }
  right: { count: number; median: number | null }
  paired_measurements: number
  median_paired_delta_right_minus_left: number | null
  delta_unavailable_reason: string | null
  excluded_pairs: Record<string, number>
}
export interface Comparison {
  legacy_notice: string | null
  runs: Summary[]
  pairs: {
    method_version: string
    delta_blockers: string[]
    condition_differences: { field: string; left: unknown; right: unknown }[]
    prompts: { prompt_index: number; paired_trials: number; metrics: Record<string, Metric> }[]
    limits: string[]
  }[]
}
interface Startup {
  windows_validation?: boolean
  library: Library
  activity: Activity
  workloads: Workload[]
  tasks: string[]
  levels: string[]
}
type Empty = Record<string, never>
export interface Commands {
  hello: [Empty, Startup]
  connect: [{ terms: boolean; usage: boolean }, Library]
  disconnect: [Empty, Library]
  refresh: [Empty, Library]
  activity: [Empty, Activity]
  estimate: [{ prompts: number; repeats: number; cold_start: boolean }, Counts]
  history: [{ query: string; offset: number; status?: RunStatus; order?: Order }, HistoryPage]
  comparisons: [{ query: string; offset: number; order: Order }, Page<SavedComparison>]
  open_comparison: [{ id: string }, { saved: SavedComparison; comparison: Comparison }]
  save_comparison: [{ title: string; ids: string[]; method: string }, SavedComparison]
  rename: [Edit, { title: string; revision: string }]
  review_delete: [{ kind: RecordKind; id: string }, Deletion]
  discard_delete: [{ token: string }, Empty]
  delete: [{ token: string; confirm: true; include_linked: boolean }, Empty]
  detail: [{ id: string }, Result]
  review: [Selection, Review]
  start: [{ review_id: string }, { id: string }]
  discard: [{ review_id: string }, Empty]
  cancel: [{ id: string }, Activity]
  compare: [{ ids: string[] }, Comparison]
  download: [{ tag: string; manifest: string; confirm: boolean }, { id: string }]
}
