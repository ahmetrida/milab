import type { Settings, Summary } from './contracts'
import { defaults, valid } from './preferences'

export const presets = {
  quick: 'quick-check-v1',
  exact: 'exact-check-v1',
  strict: 'strict-check-v1',
  full: 'complete-v1'
} as const
export const taskId = (task: string, level: string) =>
  'task-' + task.toLowerCase().replaceAll(' ', '-') + '-' + level.toLowerCase() + '-v1'

function identify(preset: string, tasks: string[], levels: string[]) {
  for (const mode of ['quick', 'exact', 'strict', 'full'] as const) {
    if (presets[mode] === preset) return { mode }
  }
  for (const [task, name] of tasks.entries()) {
    for (const [level, difficulty] of levels.entries()) {
      if (taskId(name, difficulty) === preset) return { mode: 'task' as const, task, level }
    }
  }
  return null
}

type Evidence = Pick<
  Summary,
  | 'verified_workload'
  | 'preset'
  | 'generation_options'
  | 'output_token_limit'
  | 'repeats'
  | 'request_timeout_seconds'
  | 'run_timeout_seconds'
  | 'observe_runtime'
  | 'load_policy'
  | 'model_digest'
  | 'model_identity'
>

// Only copy controls we can verify. The worker must still recheck the selected
// model, workload, capabilities and hardware before it can issue a new review.
export function retryPlan(run: Evidence, tasks: string[], levels: string[]) {
  if (run.verified_workload !== true || !run.preset) return null
  const workload = identify(run.preset, tasks, levels)
  const options = run.generation_options
  if (
    !workload ||
    !options?.num_ctx ||
    options.num_predict !== run.output_token_limit ||
    !run.request_timeout_seconds ||
    !run.run_timeout_seconds
  )
    return null
  const settings: Settings = {
    repeats: run.repeats,
    output_tokens: options.num_predict,
    context_length: options.num_ctx,
    temperature: options.temperature,
    seed: options.seed,
    think: options.think ?? null,
    request_timeout: run.request_timeout_seconds,
    run_timeout: run.run_timeout_seconds,
    observe_runtime: run.observe_runtime === true,
    // Loading a draft must never authorize unloading an externally managed model.
    cold_start: false
  }
  if (!valid(settings)) return null
  const digest =
    run.model_identity !== 'changed' &&
    run.model_digest &&
    /^(sha256:)?[a-f0-9]{64}$/.test(run.model_digest)
      ? run.model_digest
      : ''
  const target = Math.max(defaults.output_tokens, settings.output_tokens * 2)
  const larger = Math.min(target, 2048, settings.context_length - 1)
  return { workload, settings, digest, larger: larger > settings.output_tokens ? larger : null }
}
