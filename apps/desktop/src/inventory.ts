import type { Model } from './contracts'

type Installed = Pick<Model, 'tag' | 'digest' | 'problem'>

/** Describe changes without putting local names, IDs or paths in a notice. */
export function inventoryChanges(previous: Installed[], current: Installed[]) {
  const before = new Map(previous.map((m) => [m.tag, m]))
  let added = 0
  let changed = 0
  for (const model of current) {
    const old = before.get(model.tag)
    if (!old) added++
    else if (old.digest !== model.digest || old.problem !== model.problem) changed++
    before.delete(model.tag)
  }
  // An alias can share a digest. A new tag does not prove a rename.
  return [
    added && `${added} added`,
    before.size && `${before.size} removed`,
    changed && `${changed} changed`
  ]
    .filter(Boolean)
    .join(' · ')
}

export function verifiedChoice<T extends Installed>(models: T[], tag: string, digest: string) {
  return models.find((m) => m.tag === tag && !!m.digest && m.digest === digest && !m.problem)
}

type Candidate = Installed & Pick<Model, 'local' | 'external' | 'tasks' | 'fit' | 'size'>

/** Only suggest an installed, identified variant with evidence for this workload.
 * A saved preference is a user choice. Never replace a missing pin with another model.
 */
export function modelChoice(
  models: Candidate[],
  preferredTag: string,
  preferredDigest: string,
  task: string | undefined
) {
  const installed = models.filter((m) => m.local && !!m.digest && !m.problem)
  if (preferredTag) {
    const model = verifiedChoice(installed, preferredTag, preferredDigest)
    if (!model)
      return {
        info: 'Your preferred model could not be verified. Choose a model or update your preference in Settings.'
      }
    if (model.fit === 'Not Recommended')
      return {
        info: 'Your preferred model may exceed available memory. Check its fit before selecting it.'
      }
    const info = ['Your preferred local model.']
    if (task && !model.tasks.includes(task)) info.push('No listed match for this task.')
    if (model.fit !== 'Recommended') info.push('Check hardware fit before testing.')
    return { model, info: info.join(' ') }
  }
  const candidates = installed.filter(
    (m) => !m.external && m.fit === 'Recommended' && (!task || m.tasks.includes(task))
  )
  // Use the same size tie-break as the library, without changing its display order.
  const model = candidates.sort((a, b) => (a.size ?? Infinity) - (b.size ?? Infinity))[0]
  if (model)
    return {
      model,
      info: task
        ? `Selected for ${task} from installed models with a recommended fit. You can change it here.`
        : 'Selected an installed model with a recommended fit. You can change it here.'
    }
  return {
    info: task
      ? `No installed model has a recommended fit and a listed match for ${task}. Check the options before choosing.`
      : 'Check the source and fit of an installed model, then choose it here.'
  }
}
