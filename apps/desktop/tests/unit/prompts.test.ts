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

it('allows a UTF-8 marker and rejects nested structures, duplicate objects and other encodings', async () => {
  for (const source of [
    '['.repeat(5000) + ']'.repeat(5000),
    '[{"a":1,"a":2}]',
    '[["x"]]',
    new Uint8Array([0xff, 0xfe, 91, 0, 34, 0, 65, 0, 34, 0, 93, 0])
  ])
    await expect(readPrompts(new File([source], 'input.json'))).rejects.toThrow()
  await expect(readPrompts(new File(['\ufeff["🌟"]'], 'input.json'))).resolves.toEqual(['🌟'])
})
