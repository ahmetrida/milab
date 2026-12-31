import type { Device } from './contracts'

// An advisory display lifetime only. No timer should contact Ollama.
const lifetime = 5 * 60 * 1000
// Webviews can round the renderer clock independently of the local worker.
const clockTolerance = 1000

export function readingLifetime(checked: string | undefined, now = Date.now()) {
  const age = checked ? now - Date.parse(checked) : NaN
  if (!Number.isFinite(age) || age < -clockTolerance || age >= lifetime) return 0
  return lifetime - Math.max(0, age)
}

export const staleHint = 'Device readings are out of date. Refresh readings to check hardware fit.'

export function graphicsNote(status: Device['gpu_status']) {
  switch (status) {
    case 'reported':
      return 'NVIDIA memory comes from nvidia-smi. Only Ollama can report where it loaded a model.'
    case 'partial':
      return 'Only valid NVIDIA readings are shown. Check your system monitor for other devices.'
    case 'not_found':
      return 'The NVIDIA tool was not found. Check graphics memory in your system monitor. CPU use may still be possible.'
    case 'error':
      return 'The graphics check failed or timed out. Check the NVIDIA driver and refresh readings.'
    default:
      return 'No reliable NVIDIA memory reading was available. Check your system monitor. CPU use may still be possible.'
  }
}
