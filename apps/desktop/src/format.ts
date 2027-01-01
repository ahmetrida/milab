import { number } from './store.svelte'
export const seconds = (n?: number | null) => (n == null ? 'Unavailable' : number(n, 3) + ' s')
export const elapsed = (ns?: number | null) => (ns == null ? '—' : number(ns / 1e6, 2) + ' ms')
export const words = (s?: string | null) =>
  s ? s.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase()) : 'Unavailable'
export const metricName: Record<string, string> = {
  elapsed_ns: 'Elapsed time',
  first_output_ns: 'First output',
  first_answer_ns: 'First visible answer',
  prompt_tokens_per_second: 'Prompt speed',
  generation_tokens_per_second: 'Generation speed'
}
export const metricHint: Record<string, string> = {
  elapsed_ns: 'Time from starting the request to finishing it, including loading and waiting.',
  first_output_ns:
    'Time to the first stream frame containing text or thinking. One frame can contain several tokens.',
  first_answer_ns: 'Time until the first visible answer text. Thinking alone does not count.',
  prompt_tokens_per_second:
    'Input tokens processed per second of prompt evaluation, as reported by Ollama.',
  generation_tokens_per_second:
    'Generated tokens per second of generation time. A higher value can still come with a longer wait for the first answer.'
}
export function measurement(value: number | null, unit: string) {
  if (value === null) return '—'
  return unit === 'ns' ? elapsed(value) : number(value, 2) + ' ' + unit
}
