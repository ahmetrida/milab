import { describe, expect, it } from 'vitest'
import { defaults, freshPreferences, parsePreferences, valid } from '../../src/preferences'
import { increment } from '../../src/prompts'

describe('settings control boundaries', () => {
  it('steps a decimal in both directions without accumulating rounding errors', () => {
    expect(increment(0.2, 0.1, 0, 2)).toBe(0.3)
    expect(increment(0.3, -0.1, 0, 2)).toBe(0.2)
    expect(increment(0, -0.1, 0, 2)).toBe(0)
    expect(increment(2, 0.1, 0, 2)).toBe(2)
  })
  it('never restores invalid choices or unrecognised private data', () => {
    const safe = parsePreferences(
      JSON.stringify({
        theme: 'broken',
        accepted: true,
        defaultModel: 'bad',
        completed: [2, 2, 99, '2'],
        config: { ...defaults, repeats: 21 },
        prompt: 'private'
      })
    )
    expect(safe).toEqual({ ...freshPreferences(), completed: [2] })
  })
  it('recognises allowed values and rejects missing controls', () => {
    expect(valid(defaults)).toBe(true)
    expect(valid({ ...defaults, temperature: 0.2, seed: -1 })).toBe(true)
    expect(valid({ ...defaults, output_tokens: 512, context_length: 512 })).toBe(false)
    expect(valid({ ...defaults, request_timeout: 0 })).toBe(false)
    expect(valid({ ...defaults, repeats: 1.2 })).toBe(false)
    expect(valid({ ...defaults, temperature: NaN })).toBe(false)
  })
})
