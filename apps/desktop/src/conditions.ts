import type { Entry, Summary } from './contracts'

const missing = 'Unavailable'

function tokens(value: number | null | undefined, min: number, max: number) {
  if (value == null || !Number.isInteger(value) || value < min || value > max) return missing
  return value.toLocaleString('en-GB') + (value === 1 ? ' token' : ' tokens')
}

export function outputLimit(run: Pick<Entry, 'output_token_limit'>) {
  const limit = tokens(run.output_token_limit, 1, 2048)
  return limit === missing ? 'Output limit unavailable' : 'Output limit ' + limit
}

type Settings = Pick<Summary, 'generation_options' | 'output_token_limit'>

// Use the worker's approved summary fields. Never render an arbitrary options
// object from a saved comparison or treat a missing value as a current default.
function values(run: Settings) {
  const options = run.generation_options
  const seed = options?.seed
  const temperature = options?.temperature
  return {
    'Output limit':
      options?.num_predict === run.output_token_limit ? tokens(run.output_token_limit, 1, 2048) : missing,
    'Requested context': tokens(options?.num_ctx, 256, 32768),
    Temperature:
      typeof temperature === 'number' && temperature >= 0 && temperature <= 2
        ? String(temperature)
        : missing,
    Seed:
      seed === -1
        ? 'Random'
        : seed != null && Number.isInteger(seed) && seed >= 0 && seed <= 2147483647
          ? String(seed)
          : missing,
    'Thinking mode': !options
      ? missing
      : options.think === undefined
        ? 'No override recorded'
        : options.think === true
          ? 'On'
          : options.think === false
            ? 'Off'
            : missing
  }
}

export function changedSettings(reference: Settings, candidate: Settings) {
  const left = values(reference)
  const right = values(candidate)
  return (Object.keys(left) as Array<keyof typeof left>)
    .filter((label) => left[label] !== right[label])
    .map((label) => ({ label, reference: left[label], candidate: right[label] }))
}

export function limitsDiffer(reference: Settings, candidate: Settings) {
  const left = values(reference)['Output limit']
  const right = values(candidate)['Output limit']
  return left !== missing && right !== missing && left !== right
}

export function conditionValue(field: string, value: unknown): string {
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'number' && Number.isFinite(value)) return String(value)
  if (typeof value === 'string' && value.trim()) return value
  if (field === 'hardware' && value && typeof value === 'object') {
    const { processor, machine, logical_cpus } = value as Record<string, unknown>
    return (
      [
        typeof processor === 'string' && processor,
        typeof machine === 'string' && machine,
        Number.isInteger(logical_cpus) && String(logical_cpus) + ' logical CPUs'
      ]
        .filter(Boolean)
        .join(' · ') || missing
    )
  }
  return missing
}
