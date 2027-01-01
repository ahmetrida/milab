import source from '../assets/model-terms.json'
import type { Model } from './contracts'

const models: Record<string, { manifest: string; license: string; downloadBytes: number }> = source.models
const licenses: Record<string, { title: string; text: string }> = source.licenses

export function modelTerms(model: Pick<Model, 'tag' | 'manifest' | 'digest' | 'local' | 'external'>) {
  if (model.external || !Object.hasOwn(models, model.tag)) return null
  const row = models[model.tag]
  if (
    row.manifest !== model.manifest ||
    (model.local && model.digest?.replace(/^sha256:/, '') !== row.manifest)
  )
    return null
  return { ...licenses[row.license], digest: row.license, bytes: row.downloadBytes }
}

export const notices = Object.entries(licenses).map(([digest, license]) => [
  Object.keys(models)
    .filter((tag) => models[tag].license === digest)
    .join(' · ') +
    ' · ' +
    license.title,
  license.text
])
