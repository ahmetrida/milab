import { expect, it } from 'vitest'
import { graphicsNote, readingLifetime } from '../../src/readings'

it('expires at five minutes and rejects invalid times while tolerating clock rounding', () => {
  const checked = '2026-03-01T10:00:00.123456+00:00'
  const now = Date.parse(checked)
  expect(readingLifetime(checked, now)).toBe(300000)
  expect(readingLifetime(checked, now + 299999)).toBe(1)
  expect(readingLifetime(checked, now + 300000)).toBe(0)
  expect(readingLifetime(checked, now - 1)).toBe(300000)
  expect(readingLifetime(checked, now - 1000)).toBe(300000)
  expect(readingLifetime(checked, now - 1001)).toBe(0)
  expect(readingLifetime(undefined, now)).toBe(0)
  expect(readingLifetime('unavailable', now)).toBe(0)
})

it('explains unavailable tools and partial readings without claiming no graphics device exists', () => {
  expect(graphicsNote('not_found')).toContain('CPU use may still be possible')
  expect(graphicsNote('unavailable')).toContain('system monitor')
  expect(graphicsNote('error')).toContain('refresh')
  expect(graphicsNote('partial')).toContain('Only valid')
  expect(graphicsNote('reported')).toContain('Ollama')
})
