import type { Model } from './contracts'

type Installed = Pick<Model, 'tag' | 'digest' | 'problem'>

/** Reconcile the current catalogue with a fresh listing. A historical transfer
 * can stay interrupted even when another client subsequently installed the model.
 */
export function transferEvidence(
  model: Pick<Model, 'local' | 'digest' | 'manifest' | 'problem'> | undefined,
  online: boolean,
  checking: boolean
) {
  if (!online)
    return {
      label: 'Installation unknown.',
      detail: 'Connect Ollama to check the local model list. Nothing restarts automatically.'
    }
  if (checking) return { label: 'Checking installation…', detail: '' }
  if (!model?.local)
    return {
      label: 'No installed copy listed.',
      detail: 'Ollama may still be downloading. Check any other client and refresh before retrying.'
    }
  if (model.problem || !model.manifest || !model.digest)
    return {
      label: 'Installed copy unverified.',
      detail: 'Check the source and identity in Model Library.'
    }
  if (model.digest.replace(/^sha256:/, '') !== model.manifest)
    return { label: 'Different variant installed.', detail: 'Check its source and digest before use.' }
  return {
    label: 'Installed model matches the current catalogue.',
    detail: 'No further download is needed.'
  }
}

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

type Variant = Pick<
  Model,
  'tag' | 'local' | 'external' | 'downloadable' | 'problem' | 'quant' | 'fit' | 'tasks' | 'weights'
>

/** Compare only identified weights, with a usable route and a task in common. */
export function lighterOptions<T extends Variant>(models: T[], selected: T, task?: string) {
  const weights = selected.weights
  if (!weights || selected.external || selected.problem) return []
  const tasks = task ? [task] : selected.tasks
  return models
    .filter(
      (m) =>
        m.tag !== selected.tag &&
        !m.external &&
        !m.problem &&
        !!m.quant &&
        !!m.weights &&
        m.weights < weights &&
        (m.local || m.downloadable) &&
        (m.fit === 'Conditional' || m.fit === 'Recommended') &&
        m.tasks.some((t) => tasks.includes(t))
    )
    .sort(
      (a, b) =>
        Number(b.local) - Number(a.local) ||
        Number(b.fit === 'Recommended') - Number(a.fit === 'Recommended') ||
        a.weights! - b.weights!
    )
    .slice(0, 2)
}
