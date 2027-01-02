import { it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { componentTerms, documents, windowsNotice } from '../../src/documents'
import { agreementLabel, agreementVersion, freshPreferences, parsePreferences } from '../../src/preferences'

it('requires a new decision on revised terms without discarding other preferences', () => {
  const prior = {
    ...freshPreferences(),
    accepted: 'local-1',
    theme: 'dark',
    completed: [1, 4],
    compact: true
  }
  expect(agreementVersion).toBe('local-3')
  expect(agreementLabel).toBe('Desktop terms · Revision 3')
  expect(parsePreferences(JSON.stringify(prior))).toEqual({ ...prior, accepted: '' })
  const current = { ...prior, accepted: agreementVersion }
  expect(parsePreferences(JSON.stringify(current))).toEqual(current)
  for (const accepted of ['local-2', 'local-4']) {
    expect(parsePreferences(JSON.stringify({ ...prior, accepted }))).toEqual({ ...prior, accepted: '' })
  }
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
  for (const doc of Object.values(documents)) {
    expect(doc.sections[0][1]).toContain('I, Ahmet Rida,')
  }
  expect(documents.terms.sections.slice(-2).map(([, text]) => text)).toEqual(componentTerms)
  expect(documents.terms.notices).toEqual([windowsNotice])
  const read = (file: string) => readFileSync(file, 'utf8').replaceAll('\r\n', '\n')
  expect(documents.mit.notices![0][1].replaceAll('\r\n', '\n')).toBe(read('../../LICENSE'))
  expect(documents.terms.notices![0][1].replaceAll('\r\n', '\n')).toBe(
    read('windows/notices/python-windows-conditions.txt')
  )
})
