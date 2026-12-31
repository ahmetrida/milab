import { expect, it } from 'vitest'
import {
  lighterOptions,
  inventoryChanges,
  modelChoice,
  transferEvidence,
  verifiedChoice
} from '../../src/inventory'

const local = { tag: 'local:private', digest: 'a'.repeat(64), problem: null }
const alias = { ...local, tag: 'local:alias' }

it('distinguishes a current installation from the previous transfer outcome', () => {
  const model = { local: true, digest: 'sha256:' + local.digest, manifest: local.digest, problem: null }
  expect(transferEvidence(model, false, false).label).toContain('unknown')
  expect(transferEvidence(model, true, true).label).toContain('Checking')
  expect(transferEvidence({ ...model, local: false }, true, false).label).toContain('No installed')
  expect(transferEvidence({ ...model, digest: null }, true, false).label).toContain('unverified')
  expect(transferEvidence({ ...model, problem: 'unsupported' }, true, false).label).toContain('unverified')
  expect(transferEvidence({ ...model, manifest: 'b'.repeat(64) }, true, false).label).toContain('Different')
  expect(transferEvidence(model, true, false).label).toContain('matches')
})
const writer = {
  ...local,
  local: true,
  external: false,
  size: 10,
  fit: 'Recommended' as const,
  tasks: ['Writing']
}
const coder = { ...writer, ...alias, tasks: ['Coding'], size: 40 }

it('matches task evidence before size without mutating the list or assuming unknown fit', () => {
  const choices = [coder, writer]
  expect(modelChoice(choices, '', '', 'Coding').model).toBe(coder)
  expect(modelChoice(choices, '', '', 'Research').model).toBeUndefined()
  expect(modelChoice(choices, '', '', undefined).model).toBe(writer)
  expect(choices).toEqual([coder, writer])
  for (const change of [
    { external: true },
    { local: false },
    { digest: null },
    { problem: 'embed only' },
    { fit: 'Unverified' },
    { fit: 'Conditional' },
    { fit: 'Not Recommended' }
  ] as const) {
    expect(modelChoice([{ ...coder, ...change }, writer], '', '', 'Coding').model).toBeUndefined()
  }
})

it('honours a verified preference and explains gaps without substituting a fallback', () => {
  const pin = { ...coder, external: true, fit: 'Unverified' as const }
  const pick = modelChoice([writer, pin], coder.tag, coder.digest, 'Writing')
  expect(pick.model).toBe(pin)
  expect(pick.info).toContain('No listed match')
  expect(pick.info).toContain('Check hardware fit')
  for (const change of [
    { digest: 'c'.repeat(64) },
    { problem: 'unsupported' },
    { local: false },
    { fit: 'Not Recommended' }
  ] as const) {
    expect(
      modelChoice([writer, { ...coder, ...change }], coder.tag, coder.digest, 'Writing').model
    ).toBeUndefined()
  }
})

it('distinguishes tags from identities without guessing a rename or disclosing local names', () => {
  expect(inventoryChanges([local, alias], [alias, local])).toBe('')
  expect(inventoryChanges([local], [alias])).toBe('1 added · 1 removed')
  expect(inventoryChanges([local], [alias, { ...local, digest: 'b'.repeat(64) }])).toBe(
    '1 added · 1 changed'
  )
  expect(inventoryChanges([local], [{ ...local, problem: 'embedding only' }])).toBe('1 changed')
  expect(inventoryChanges([local, alias], [])).toBe('2 removed')
})

it('requires a usable model with the same tag and recorded digest', () => {
  expect(verifiedChoice([alias, local], local.tag, local.digest)).toBe(local)
  expect(verifiedChoice([alias], local.tag, local.digest)).toBeUndefined()
  expect(verifiedChoice([local], local.tag, 'b'.repeat(64))).toBeUndefined()
  expect(verifiedChoice([{ ...local, digest: null }], local.tag, '')).toBeUndefined()
  expect(verifiedChoice([{ ...local, problem: 'unsupported' }], local.tag, local.digest)).toBeUndefined()
})

it('suggests smaller identified weights for the same task without assuming an installation', () => {
  const model = { ...writer, tag: 'large', weights: 100, quant: 'Q8_0', downloadable: false }
  const small = { ...model, tag: 'small', weights: 75, fit: 'Conditional' as const }
  const remote = { ...model, tag: 'available', local: false, downloadable: true, weights: 50 }
  const unknown = { ...model, tag: 'unknown', weights: null }
  const models = [
    model,
    unknown,
    remote,
    small,
    { ...small, external: true },
    { ...small, quant: null },
    { ...small, problem: 'unverified' },
    { ...small, fit: 'Unverified' as const },
    { ...small, weights: 100 },
    { ...small, tasks: ['Coding'], tag: 'other' },
    { ...remote, downloadable: false }
  ]
  expect(lighterOptions(models, model)).toEqual([small, remote])
  expect(lighterOptions(models, model, 'Analysis')).toEqual([])
  expect(lighterOptions(models, unknown)).toEqual([])
  expect(models[0]).toBe(model)
})
