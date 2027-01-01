import { describe, expect, it } from 'vitest'
import { changedSettings, conditionValue, limitsDiffer, outputLimit } from '../../src/conditions'

const original = {
  output_token_limit: 128,
  generation_options: { temperature: 0, seed: 0, num_ctx: 4096, num_predict: 128 }
}

describe('recorded comparison settings', () => {
  it('distinguishes a one-token ceiling from a missing limit', () => {
    expect(outputLimit(original)).toBe('Output limit 128 tokens')
    expect(outputLimit({ output_token_limit: 1 })).toBe('Output limit 1 token')
    for (const limit of [undefined, null, NaN, 0, -1, 0.1, 2049]) {
      expect(outputLimit({ output_token_limit: limit })).toBe('Output limit unavailable')
    }
  })

  it('shows only what changed and preserves reference order and decimal precision', () => {
    const changed = {
      output_token_limit: 1,
      generation_options: { temperature: 0.25, seed: -1, num_ctx: 8192, num_predict: 1, think: false }
    }
    expect(changedSettings(original, original)).toEqual([])
    expect(limitsDiffer(original, changed)).toBe(true)
    expect(changedSettings(original, changed)).toEqual([
      { label: 'Output limit', reference: '128 tokens', candidate: '1 token' },
      { label: 'Requested context', reference: '4,096 tokens', candidate: '8,192 tokens' },
      { label: 'Temperature', reference: '0', candidate: '0.25' },
      { label: 'Seed', reference: '0', candidate: 'Random' },
      { label: 'Thinking mode', reference: 'No override recorded', candidate: 'Off' }
    ])
    expect(changedSettings(changed, original)[0].reference).toBe('1 token')
  })

  it('does not present conflicting limits, arbitrary fields or absent settings as confirmed', () => {
    const options = { ...original.generation_options, text: 'private' }
    const mismatch = { output_token_limit: 1, generation_options: options }
    expect(limitsDiffer(original, mismatch)).toBe(false)
    expect(changedSettings(original, mismatch)).toEqual([
      { label: 'Output limit', reference: '128 tokens', candidate: 'Unavailable' }
    ])
    expect(changedSettings(original, {}).every((row) => row.candidate === 'Unavailable')).toBe(true)
    expect(changedSettings(original, { ...original, generation_options: options })).toEqual([])
    expect(conditionValue('hardware', { processor: 'test', text: 'private' })).toBe('test')
    expect(conditionValue('other', { text: 'private' })).toBe('Unavailable')
    expect(conditionValue('observed_vram_reported', false)).toBe('No')
  })
})
