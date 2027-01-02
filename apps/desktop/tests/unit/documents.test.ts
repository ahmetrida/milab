import { it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { documents } from '../../src/documents'
import { agreementLabel, agreementVersion, freshPreferences, parsePreferences } from '../../src/preferences'

it('requires a new decision on revised terms without discarding other preferences', () => {
  const prior = {
    ...freshPreferences(),
    accepted: 'local-1',
    theme: 'dark',
    completed: [1, 4],
    compact: true
  }
  expect(agreementVersion).toBe('local-2')
  expect(agreementLabel).toBe('Desktop terms · Revision 2')
  expect(parsePreferences(JSON.stringify(prior))).toEqual({ ...prior, accepted: '' })
  const current = { ...prior, accepted: agreementVersion }
  expect(parsePreferences(JSON.stringify(current))).toEqual(current)
  expect(parsePreferences(JSON.stringify({ ...prior, accepted: 'local-3' })).accepted).toBe('')
})

it('preserves the project licence and the full Windows conditions in the offline reader', () => {
  expect(Object.keys(documents)).toEqual([
    'terms',
    'usage',
    'privacy',
    'security',
    'mit',
    'third',
    'limits',
    'help'
  ])
  const read = (file: string) => readFileSync(file, 'utf8').replaceAll('\r\n', '\n')
  expect(documents.mit.notices![0][1].replaceAll('\r\n', '\n')).toBe(read('../../LICENSE'))
  expect(documents.terms.notices![0][1].replaceAll('\r\n', '\n')).toBe(
    read('windows/notices/python-windows-conditions.txt')
  )
})
