import { describe, expect, it } from 'vitest'
import { readPrompts, validatePrompts } from '../../src/prompts'

describe('custom workload import', () => {
  it('requires flat, nonempty, valid Unicode prompts', () => {
    for (const bad of [
      [],
      {},
      [''],
      ['\0'],
      ['\ud800'],
      ['x'.repeat(16001)],
      ['a', {}],
      Array(101).fill('x')
    ])
      expect(() => validatePrompts(bad)).toThrow()
    expect(() => validatePrompts(['<img onerror="example">', '\u{1f31f}'])).not.toThrow()
  })
  it('checks byte limits before decoding and after combining drafts', async () => {
    await expect(readPrompts(new File(['a'.repeat(1024 ** 2 + 1)], 'too-large.json'))).rejects.toThrow(
      '1 MiB'
    )
    expect(() => validatePrompts(Array(100).fill('中'.repeat(4000)))).toThrow('1 MiB')
  })
  it('rejects malformed encodings and parses inert text only', async () => {
    await expect(
      readPrompts(new File([new Uint8Array([91, 34, 255, 34, 93])], 'invalid.json'))
    ).rejects.toThrow()
    await expect(readPrompts(new File(['["First","Second"]'], 'input.json'))).resolves.toEqual([
      'First',
      'Second'
    ])
  })
})
