import type { Result } from './contracts'

// A run can be cancelled during a warm-up or between requests, without
// cancelling a measured request. Keep the saved and measured totals distinct.
export function trialCounts({ samples, execution }: Pick<Result, 'samples' | 'execution'>) {
  const warmups = samples.filter((row) => row.warmup && !row.cold_start).length
  const cold = samples.filter((row) => row.cold_start).length
  const other = samples.length - execution.attempted - warmups - cold
  const counted = (n: number, noun: string) => n.toLocaleString('en-GB') + ' ' + noun + (n === 1 ? '' : 's')
  const parts = [counted(execution.attempted, 'measured attempt')]
  if (warmups) parts.push(counted(warmups, 'warm-up'))
  if (cold) parts.push(counted(cold, 'cold start'))
  if (other > 0) parts.push(counted(other, 'other trial'))
  const notes = []
  for (const status of ['failed', 'cancelled', 'interrupted'] as const) {
    if (execution[status]) notes.push(counted(execution[status], status + ' measured request'))
  }
  const last = samples.at(-1)
  if (last?.status === 'cancelled') {
    if (last.cold_start) notes.push('Cold start cancelled')
    else if (last.warmup) notes.push('Warm-up cancelled')
  }
  return {
    summary: [counted(samples.length, 'trial') + ' saved', ...parts].join(' · '),
    notes: notes.join(' · ')
  }
}
