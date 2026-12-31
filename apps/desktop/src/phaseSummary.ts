import type { Trial } from './contracts'

type Phase = 'warmup' | 'unloaded' | 'measured'
type Clock =
  'elapsed_ns' | 'load_ns' | 'first_output_ns' | 'first_answer_ns' | 'prompt_eval_ns' | 'generation_ns'

export function phaseSummary(samples: Trial[]) {
  const sections: { phase: Phase; clock: Clock; name: string }[] = [
    { phase: 'warmup', clock: 'elapsed_ns', name: 'Warm-up · elapsed' },
    { phase: 'warmup', clock: 'load_ns', name: 'Warm-up · loading' },
    { phase: 'unloaded', clock: 'elapsed_ns', name: 'Unloaded trial · elapsed' },
    { phase: 'unloaded', clock: 'load_ns', name: 'Unloaded trial · loading' },
    { phase: 'measured', clock: 'load_ns', name: 'Measured · loading' },
    { phase: 'measured', clock: 'prompt_eval_ns', name: 'Measured · processing input' },
    { phase: 'measured', clock: 'first_output_ns', name: 'Measured · first output' },
    { phase: 'measured', clock: 'first_answer_ns', name: 'Measured · first visible answer' },
    { phase: 'measured', clock: 'generation_ns', name: 'Measured · generation' }
  ]
  const groups: Record<Phase, Trial[]> = { warmup: [], unloaded: [], measured: [] }
  for (const row of samples) {
    if (row.cold_start) groups.unloaded.push(row)
    else if (row.warmup) groups.warmup.push(row)
    else if (Number.isInteger(row.repeat) && row.repeat > 0) groups.measured.push(row)
  }
  return sections
    .filter(({ phase }) => groups[phase].length)
    .map(({ phase, clock, name }) => {
      const values: number[] = []
      for (const row of groups[phase]) {
        const value = row[clock]
        if (row.status !== 'complete' || value == null || !Number.isSafeInteger(value) || value < 0)
          continue
        if (
          (clock === 'first_output_ns' || clock === 'first_answer_ns') &&
          (row.elapsed_ns == null || !Number.isSafeInteger(row.elapsed_ns) || value > row.elapsed_ns)
        )
          continue
        if (clock === 'first_answer_ns' && row.first_output_ns != null && row.first_output_ns > value)
          continue
        values.push(value)
      }
      values.sort((a, b) => a - b)
      const n = values.length
      const median = n ? (values[Math.floor((n - 1) / 2)] + values[Math.floor(n / 2)]) / 2 : null
      return { name, median, count: n, attempts: groups[phase].length }
    })
}
