const limit = 1024 * 1024
export function validatePrompts(items: unknown): asserts items is string[] {
  if (!Array.isArray(items) || !items.length || items.length > 100)
    throw new Error('Use a JSON array of 1 to 100 prompt strings.')
  for (const [i, t] of items.entries()) {
    if (typeof t !== 'string' || !t.trim() || /[\0\uD800-\uDFFF]/u.test(t) || [...t].length > 16000)
      throw new Error('Prompt ' + (i + 1) + ' must be valid, nonempty text of up to 16,000 characters.')
  }
  if (new TextEncoder().encode(JSON.stringify(items)).length > limit)
    throw new Error('The prompt list exceeds 1 MiB. Shorten it and try again.')
}
export async function readPrompts(file: File) {
  if (file.size > limit) throw new Error('Choose a JSON file no larger than 1 MiB.')
  let items: unknown
  try {
    items = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer()))
  } catch {
    throw new Error('This file needs to be valid UTF-8 JSON. Choose an array of prompt strings.')
  }
  validatePrompts(items)
  return items
}
export function increment(value: number, step: number, min: number, max: number) {
  return Math.max(min, Math.min(max, Math.round((value + step) * 10) / 10))
}
