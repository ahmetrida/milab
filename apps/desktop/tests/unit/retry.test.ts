import { describe, it, expect } from 'vitest'
import { retryPlan, taskId } from '../../src/retry'

const evidence = {
  verified_workload: true,
  preset: 'exact-check-v1',
  repeats: 3,
  model_identity: 'unavailable',
  model_digest: '7'.repeat(64),
  generation_options: { temperature: 0.3, num_predict: 128, seed: 7, num_ctx: 4096 },
  output_token_limit: 128,
  request_timeout_seconds: 90,
  run_timeout_seconds: 840,
  observe_runtime: true,
  load_policy: 'unloaded_then_warmup'
}
const plan = (changes: Partial<Parameters<typeof retryPlan>[0]> = {}) =>
  retryPlan({ ...evidence, ...changes }, ['Study', 'Instruction following'], ['Easy', 'Advanced', 'All'])

describe('preparing another run', () => {
  it('keeps the original controls, requires a new cold-start choice and only proposes a larger cap', () => {
    const next = plan()!
    expect(next.workload.mode).toBe('exact')
    expect(next.settings).toEqual({
      temperature: 0.3,
      output_tokens: 128,
      repeats: 3,
      context_length: 4096,
      seed: 7,
      think: null,
      request_timeout: 90,
      run_timeout: 840,
      observe_runtime: true,
      cold_start: false
    })
    expect(next.larger).toBe(256)
    expect(plan({ observe_runtime: null })!.settings.observe_runtime).toBe(false)
    expect(plan({ model_identity: 'changed' })!.digest).toBe('')
    expect(plan({ model_digest: 'private' })!.digest).toBe('')
  })
  it('requires a verified built-in workload and complete recognized settings', () => {
    for (const input of [
      { preset: null },
      { preset: 'quick-check-v3' },
      { verified_workload: false },
      { repeats: 0 },
      { request_timeout_seconds: 0 },
      { generation_options: undefined },
      { output_token_limit: 512 }
    ]) {
      expect(plan(input)).toBeNull()
    }
    expect(plan({ preset: 'complete-v1' })!.workload.mode).toBe('full')
    expect(plan({ preset: 'quick-check-v1' })!.workload.mode).toBe('quick')
    expect(plan({ preset: 'task-instruction-following-advanced-v1' })!.workload).toEqual({
      mode: 'task',
      task: 1,
      level: 1
    })
    expect(taskId('Instruction following', 'All')).toBe('task-instruction-following-all-v1')
  })
  it('never proposes a limit at or above the context or beyond the supported range', () => {
    function cap(limit: number, context: number) {
      return plan({
        output_token_limit: limit,
        generation_options: { ...evidence.generation_options, num_predict: limit, num_ctx: context }
      })?.larger
    }
    expect(cap(1, 4096)).toBe(128)
    expect(cap(256, 512)).toBe(511)
    expect(cap(511, 512)).toBeNull()
    expect(cap(1200, 4096)).toBe(2048)
    expect(cap(2048, 4096)).toBeNull()
  })
})
