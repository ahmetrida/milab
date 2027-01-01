import { expect, it } from 'vitest'
import type { Trial } from '../../src/contracts'
import { phaseSummary } from '../../src/phaseSummary'

const trial: Trial = {
  prompt_index: 0,
  repeat: 1,
  warmup: false,
  status: 'complete',
  answer_state: 'complete',
  has_thinking: false,
  grade: null,
  grade_reason: null,
  elapsed_ns: 100,
  load_ns: 0,
  first_output_ns: 6,
  first_answer_ns: 16,
  generation_ns: 70
}

it('separates warm-up and unloaded clocks, preserves zero and reports missing coverage', () => {
  const phases = phaseSummary([
    { ...trial, repeat: 0, warmup: true, load_ns: 30 },
    { ...trial, repeat: -1, cold_start: true, load_ns: 50 },
    trial,
    { ...trial, repeat: 2, load_ns: 10, first_answer_ns: 3 },
    { ...trial, repeat: 3, load_ns: undefined, first_answer_ns: 111 },
    { ...trial, repeat: 4, status: 'cancelled', load_ns: 100 },
    { ...trial, repeat: 0, load_ns: 500 }
  ])
  const byName = (name: string) => phases.find((r) => r.name === name)
  expect(byName('Measured · loading')).toMatchObject({ count: 2, attempts: 4, median: 5 })
  expect(byName('Warm-up · loading')?.median).toBe(30)
  expect(byName('Unloaded trial · loading')?.median).toBe(50)
  expect(byName('Measured · first visible answer')).toMatchObject({ count: 1, median: 16 })
  expect(byName('Measured · processing input')).toMatchObject({ count: 0, median: null })
  expect(phaseSummary([])).toEqual([])
})
