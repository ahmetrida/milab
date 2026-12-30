import { describe, expect, it } from 'vitest'
import type { Trial } from '../../src/contracts'
import { trialCounts } from '../../src/trialCounts'

const trial: Trial = {
  prompt_index: 0,
  repeat: 1,
  warmup: false,
  status: 'complete',
  answer_state: 'partial',
  has_thinking: false,
  grade: null,
  grade_reason: 'output_limit'
}
const warm = { ...trial, repeat: 0, warmup: true }
const execution = {
  attempted: 3,
  completed: 3,
  planned: 120,
  unrecorded: 117,
  failed: 0,
  cancelled: 0,
  interrupted: 0
}

describe('partial benchmark counts', () => {
  it('separates saved warm-ups from measured requests when the run is cancelled', () => {
    const samples = [warm, trial, warm, trial, warm, trial, { ...warm, status: 'cancelled' }]
    expect(trialCounts({ samples, execution })).toEqual({
      summary: '7 trials saved · 3 measured attempts · 4 warm-ups',
      notes: 'Warm-up cancelled'
    })
    expect(trialCounts({ samples: samples.slice(0, -1), execution }).notes).toBe('')
  })

  it('names only observed failure types and retains unclassified legacy attempts', () => {
    const samples = [
      { ...trial, repeat: -1, cold_start: true },
      warm,
      { ...trial, repeat: 0 },
      { ...trial, status: 'failed' },
      { ...trial, status: 'cancelled' }
    ]
    expect(
      trialCounts({
        samples,
        execution: { ...execution, attempted: 2, completed: 0, failed: 1, cancelled: 1 }
      })
    ).toEqual({
      summary: '5 trials saved · 2 measured attempts · 1 warm-up · 1 cold start · 1 other trial',
      notes: '1 failed measured request · 1 cancelled measured request'
    })
  })
})
