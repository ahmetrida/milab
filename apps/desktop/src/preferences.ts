import type { Settings, Theme } from './contracts'

export const preferenceKey = 'meridian.desktop.preferences.v1'
// A new terms revision must not reuse acceptance of the previous text.
const agreementRevision = 3
export const agreementVersion = `local-${agreementRevision}`
export const agreementLabel = `Desktop terms · Revision ${agreementRevision}`
export const defaults: Settings = {
  repeats: 3,
  output_tokens: 128,
  context_length: 4096,
  temperature: 0,
  seed: 0,
  think: null,
  cold_start: false,
  observe_runtime: true,
  request_timeout: 300,
  run_timeout: 1800
}

export function freshPreferences() {
  return {
    theme: 'system' as Theme,
    quiet: false,
    compact: false,
    completed: [] as number[],
    accepted: '',
    defaultModel: '',
    defaultDigest: '',
    config: { ...defaults }
  }
}
export type Preferences = ReturnType<typeof freshPreferences>
export function valid(settings: Settings) {
  const int = (v: number, min: number, max: number) => Number.isInteger(v) && v >= min && v <= max
  return (
    int(settings.repeats, 1, 20) &&
    int(settings.output_tokens, 1, 2048) &&
    int(settings.context_length, 256, 32768) &&
    settings.output_tokens < settings.context_length &&
    int(settings.seed, -1, 2147483647) &&
    int(settings.request_timeout, 1, 600) &&
    int(settings.run_timeout, 1, 7200) &&
    Number.isFinite(settings.temperature) &&
    settings.temperature >= 0 &&
    settings.temperature <= 2 &&
    (settings.think === null || typeof settings.think === 'boolean') &&
    typeof settings.cold_start === 'boolean' &&
    typeof settings.observe_runtime === 'boolean'
  )
}

/** Only restore recognised preferences. Neither drafts nor results live in webview storage. */
export function parsePreferences(raw: string | null): Preferences {
  const safe = freshPreferences()
  if (!raw || raw.length > 8192) return safe
  const data = JSON.parse(raw)
  if (!data || typeof data !== 'object') return safe
  if (['system', 'light', 'dark'].includes(data.theme)) safe.theme = data.theme
  safe.quiet = data.quiet === true
  safe.compact = data.compact === true
  if (data.accepted === agreementVersion) safe.accepted = agreementVersion
  if (Array.isArray(data.completed))
    safe.completed = Array.from(
      new Set<number>(
        data.completed.filter(
          (i: unknown) => typeof i === 'number' && Number.isInteger(i) && i >= 0 && i < 12
        )
      )
    )
  if (
    typeof data.defaultModel === 'string' &&
    data.defaultModel.length <= 254 &&
    typeof data.defaultDigest === 'string' &&
    /^(sha256:)?[a-f0-9]{64}$/.test(data.defaultDigest)
  ) {
    safe.defaultModel = data.defaultModel
    safe.defaultDigest = data.defaultDigest
  }
  if (data.config && valid(data.config)) {
    safe.config = Object.fromEntries(
      Object.keys(defaults).map((k) => [k, data.config[k]])
    ) as unknown as Settings
  }
  return safe
}
