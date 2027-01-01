import { it, expect } from 'vitest'
import { createHash } from 'node:crypto'
import catalogue from '../../../../src/localinferencelab/models-v1.json'
import { modelTerms } from '../../src/modelTerms'

it('binds each offline licence and full download size to the reviewed manifest', () => {
  const managed = catalogue.slice(0, 4)
  expect(managed.map((r) => r.tag)).toEqual([
    'smollm2:135m',
    'qwen2.5:0.5b',
    'qwen2.5-coder:1.5b',
    'gemma3:1b'
  ])
  for (const row of managed) {
    const entry = { ...row, local: false, external: false, digest: null }
    const terms = modelTerms(entry)!
    expect(terms.bytes).toBe(row.download_bytes)
    expect(createHash('sha256').update(terms.text).digest('hex')).toBe(terms.digest)
    expect(terms.title).toContain(row.tag === 'gemma3:1b' ? 'Gemma' : 'Apache')
    expect(modelTerms({ ...entry, local: true, digest: 'sha256:' + row.manifest })).toEqual(terms)
    expect(modelTerms({ ...entry, manifest: 'a'.repeat(64) })).toBeNull()
    expect(modelTerms({ ...entry, external: true })).toBeNull()
    expect(modelTerms({ ...entry, local: true, digest: 'b'.repeat(64) })).toBeNull()
  }
})
