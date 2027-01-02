<script lang="ts">
  import { tick, untrack } from 'svelte'
  import { X, ChevronRight, ArrowRight, Download, ArrowUpRight, LoaderCircle } from '@lucide/svelte'
  import {
    ui,
    prefs,
    names,
    icons,
    pages,
    go,
    closeDialog,
    readDoc,
    byTag,
    tasks,
    lessons,
    lesson,
    guide,
    detail,
    browse,
    number,
    bytes,
    when,
    primaryOS,
    runLabel
  } from './store.svelte'
  import { agreementLabel, freshPreferences } from './preferences'
  import { documents } from './documents'
  import OfflineDocuments from './OfflineDocuments.svelte'
  import { guides } from './guides'
  import { fits } from './models'
  import { graphicsNote, staleHint } from './readings'
  import { external, refresh, discard, start, download, cancel } from './runtime'
  import Finder from './Finder.svelte'
  import ModelTerms from './ModelTerms.svelte'
  import FitDetails from './FitDetails.svelte'
  import VariantReview from './VariantReview.svelte'
  import Setup from './Setup.svelte'
  import HistoryDialogs from './HistoryDialogs.svelte'
  import { dismissEdit } from './history'
  import Icon from './Icon.svelte'

  let box: HTMLDialogElement
  let trigger: HTMLElement | null = null
  let query = $state('')
  const titles: Record<string, string> = {
    setup: 'Connect Ollama',
    runtime: 'Local AI connection',
    device: 'Your device',
    fit: 'Hardware fit',
    download: 'Download model',
    cancel: 'Stop this operation?',
    stop: 'Stop Meridian?',
    search: 'Search Meridian',
    review: 'Review benchmark',
    reset: 'Reset preferences?',
    rename: 'Rename',
    saveComparison: 'Save comparison',
    delete: 'Delete from history?'
  }
  let doc = $derived(documents[ui.parameter])
  let model = $derived(byTag(ui.parameter))
  let title = $derived(ui.modal === 'document' ? doc?.title : titles[ui.modal])
  let busy = $derived(ui.working || ui.connecting)
  let choices = $derived.by(() => {
    const q = query.trim().toLowerCase()
    const matches = (s: string) => s.toLowerCase().includes(q)
    if (q.length < 3) return []
    return [
      ...pages
        .filter((k) => matches(names[k]))
        .map((k) => ({ label: names[k], group: 'Pages', icon: icons[k], pick: () => go(k, false, true) })),
      ...tasks.flatMap((t, i) =>
        matches(t) ? [{ label: t, group: 'Tasks', icon: 'LayoutGrid', pick: () => browse(i) }] : []
      ),
      ...ui.models
        .filter((m) => matches(m.name + ' ' + m.tag))
        .slice(0, 6)
        .map((m) => ({
          label: m.name,
          detail: m.tag,
          group: 'Models',
          icon: 'Layers',
          pick: () => browse(-1, m.tag)
        })),
      ...ui.records
        .filter((r) => matches(runLabel(r)))
        .map((r) => ({
          label: runLabel(r),
          detail: when(r.created_at),
          group: 'Recent results',
          icon: 'FileText',
          pick: () => detail(r.run_id)
        })),
      ...lessons.flatMap((l, i) =>
        matches(l.name + ' ' + l.question)
          ? [{ label: l.name, group: 'Lessons', icon: 'BookOpen', pick: () => lesson(i) }]
          : []
      ),
      ...guides.flatMap((g, i) =>
        matches(g.name) ? [{ label: g.name, group: 'Guides', icon: g.icon, pick: () => guide(i) }] : []
      ),
      ...Object.entries(documents)
        .filter(([, p]) => matches(p.title))
        .map(([k, p]) => ({
          label: p.title,
          group: 'Help and documents',
          icon: 'FileText',
          pick: () => readDoc(k)
        }))
    ]
  })
  let previousDocument = ''
  $effect(() => {
    const key = ui.modal
    const returning = previousDocument
    previousDocument = key === 'document' ? ui.parameter : ''
    if (!key) {
      if (box.open) {
        box.close()
        if (trigger?.isConnected) trigger.focus({ preventScroll: true })
      }
      return
    }
    if (!box.open) {
      trigger = document.activeElement as HTMLElement
      box.showModal()
      if (key === 'search') query = ''
    }
    untrack(() =>
      tick().then(() => {
        if (!box.open || ui.modal !== key) return
        if (returning && (key === 'setup' || key === 'download')) {
          const link = box.querySelector<HTMLButtonElement>('[data-notice="' + CSS.escape(returning) + '"]')
          if (link && !link.disabled) {
            link.focus({ preventScroll: true })
            link.scrollIntoView({ block: 'center', behavior: 'instant' })
            return
          }
        }
        box.scrollTo({ top: 0 })
        box.querySelector<HTMLElement>('[data-initial],#modalHeading')?.focus({ preventScroll: true })
        if (key === 'search' || key === 'rename' || key === 'saveComparison') {
          const field = box.querySelector<HTMLInputElement>('input')
          field?.focus()
          if (key === 'rename') field?.select()
        }
      })
    )
  })
  function dismiss() {
    if (busy) return
    if (ui.modal === 'review') discard()
    else if (['rename', 'saveComparison', 'delete'].includes(ui.modal)) dismissEdit()
    else closeDialog()
  }
  function handleEscape(event: KeyboardEvent) {
    if (event.key !== 'Escape' || event.defaultPrevented || event.isComposing) return
    // A webview may make repeated native cancel events non-cancellable. Resolve
    // one layer here so closing a document cannot also dismiss its parent.
    event.preventDefault()
    event.stopPropagation()
    if (!event.repeat) dismiss()
  }
</script>

<dialog
  bind:this={box}
  class={ui.modal}
  aria-labelledby="modalHeading"
  onkeydown={handleEscape}
  oncancel={(e) => {
    e.preventDefault()
    dismiss()
  }}
>
  {#if ui.modal}
    <header class="split modal-title">
      <h2 tabindex="-1" id="modalHeading">{title}</h2>
      <button class="icon" aria-label="Close dialog" disabled={busy} onclick={dismiss}>
        <X size={21} />
      </button>
    </header>
    <div class="stack modal-body">
      {#key ui.modal}
        {#if ui.modal === 'setup' || ui.modal === 'runtime'}<Setup />
        {:else if ui.modal === 'search'}
          <Finder bind:value={query} {choices} title="Models, tasks, results and more" wide initial />
          {#if query.trim().length < 3}
            <div class="group tight mini">
              <div class="eyebrow">{query ? 'Type at least 3 characters' : 'Quick access'}</div>
              {#each ['library', 'lab', 'results', 'learn'] as k}<button onclick={() => go(k, false, true)}>
                  <Icon name={icons[k]} /><span class="fill">{names[k]}</span><ChevronRight size={17} />
                </button>{/each}
            </div>
          {:else if !choices.length}<p class="copy">
              No matches. Try a model name, a task or a lesson.
            </p>{/if}
          <p class="small topline">Use ↑ and ↓ to select, Enter to open and Esc to dismiss.</p>
        {:else if ui.modal === 'document' && doc}
          {#if ui.parameter === 'terms' || ui.parameter === 'usage'}
            <p class="small">{agreementLabel}</p>
          {/if}
          <div class="flow">
            {#each doc.sections as [heading, copy]}<h3>{heading}</h3>
              <p>{copy}</p>{/each}
          </div>
          {#each doc.notices || [] as [notice, text]}<details open={ui.parameter === 'mit'}>
              <summary>{notice}</summary>
              <pre>{text}</pre>
            </details>{/each}
          {#if ui.parameter === 'security'}
            <div>
              <button class="link" onclick={() => external({ site: 'security' })}>
                Open GitHub Security<ArrowUpRight size={16} />
              </button>
            </div>
          {:else if ui.parameter === 'help'}<div class="wrap">
              {#if ui.ready}<button class="secondary" onclick={() => guide(0)}>
                  Setup guide
                </button>{/if}<button class="link" onclick={() => external({ site: 'project' })}>
                Project on GitHub<ArrowUpRight size={16} />
              </button>
            </div>{/if}
          <div class="actions topline"><button class="primary" onclick={dismiss}>Done</button></div>
        {:else if ui.modal === 'device' && ui.device}
          {const d = $derived(ui.device)}
          <div class="row">
            <span class="badge"><Icon name="Cpu" /></span>
            <div>
              <h3>{primaryOS()} · {d.machine || 'Architecture unknown'}</h3>
              <p class="small">Checked {when(d.observed_at)}</p>
            </div>
          </div>
          {#if ui.readingsStale}<p class="callout warn" role="status">{staleHint}</p>{/if}
          <dl class="facts">
            <dt>Processor</dt>
            <dd>{d.cpu || 'Unavailable'}</dd>
            <dt>System memory</dt>
            <dd>{bytes(d.ram_total)}</dd>
            <dt>Available memory</dt>
            <dd>{ui.readingsStale ? 'Refresh to check' : bytes(d.ram_available)}</dd>
            {#if d.group_memory}
              <dt>Meridian’s Linux memory group</dt>
              <dd>
                {ui.readingsStale
                  ? 'Refresh to check'
                  : bytes(d.group_memory.usage) + ' used of ' + bytes(d.group_memory.limit)}
              </dd>
            {/if}
            <dt>Model drive, estimated free</dt>
            <dd>{ui.readingsStale ? 'Refresh to check' : bytes(d.disk_free)}</dd>
            {#each d.gpus as gpu}<dt>{gpu.name}</dt>
              <dd>
                {ui.readingsStale ? 'Refresh to check' : bytes(gpu.free) + ' free of ' + bytes(gpu.total)}
              </dd>
            {:else}<dt>Dedicated NVIDIA memory</dt>
              <dd>Unverified</dd>{/each}
          </dl>
          {#if !ui.readingsStale}
            {#if d.ram_available == null}<p class="small">
                Available memory could not be confirmed. Check your system monitor before testing.
              </p>{/if}
            {#if d.group_memory}<p class="small">
                Group usage includes cached files. Ollama can run under a different memory limit.
              </p>{/if}
            <p class="small">{graphicsNote(d.gpu_status)}</p>
            <p class="small">
              The model drive estimate uses Meridian’s local settings. Ollama can store models elsewhere.
            </p>
          {/if}
          <div class="actions">
            <button class="link" onclick={() => lesson(2)}>How memory works</button><button
              class="primary"
              onclick={refresh}
              disabled={busy || ui.checkingModels || !!ui.jobs}
            >
              {busy ? 'Refreshing…' : 'Refresh readings'}
            </button>
          </div>
        {:else if ui.modal === 'fit' && model}
          <div class="split">
            <h3>{model.name}</h3>
            <span class={'pill ' + fits(model).tone}>{fits(model).label}</span>
          </div>
          <p>{fits(model).hint}</p>
          {#if ui.device}<small>Checked {when(ui.device.observed_at)}</small>{/if}
          <FitDetails {model} />
          <div class="actions">
            <button class="link" onclick={() => lesson(2)}>Learn about memory</button><button
              class="secondary"
              onclick={refresh}
              disabled={busy || ui.checkingModels || !!ui.jobs}
            >
              {busy ? 'Refreshing…' : 'Refresh readings'}
            </button>
            <button class="primary" onclick={dismiss}> Done </button>
          </div>
        {:else if ui.modal === 'fit'}
          <p role="status">
            This model is no longer listed. Refresh the Model Library to check what is available.
          </p>
          <div class="actions"><button class="primary" onclick={dismiss}>Done</button></div>
        {:else if ui.modal === 'download' && model}
          <div class="split">
            <h3>{model.name}</h3>
            <span class="pill">{bytes(model.size)}</span>
          </div>
          <p>
            Meridian checks the registry and installed models before asking Ollama to download this variant.
            Confirm you accept its licence and the storage and network usage.
          </p>
          <p class="small">
            If another app is downloading this model, wait for it to finish and refresh the library.
          </p>
          <dl class="facts">
            <dt>Source</dt>
            <dd>registry.ollama.ai</dd>
            <dt>Variant</dt>
            <dd>{model.tag} · {model.quant || 'Format unconfirmed'}</dd>
            <dt>Layers and configuration</dt>
            <dd>{number(model.size)} bytes</dd>
            <dt>Destination</dt>
            <dd>Ollama’s configured model storage</dd>
            <dt>Free space estimate</dt>
            <dd>{ui.readingsStale ? 'Refresh to check' : bytes(ui.device?.disk_free)}</dd>
          </dl>
          <ModelTerms {model} />
          <OfflineDocuments />
          <details><summary>Expected SHA-256</summary><code>{model.manifest}</code></details>
          <button class="link left" onclick={() => external({ site: 'model', tag: ui.parameter })}>
            Model source and terms<ArrowUpRight size={16} />
          </button>
          {#if ui.readingsStale || model.fit === 'Not Recommended'}<p class="callout warn">
              {fits(model).hint}
            </p>{/if}
          <div class="actions">
            <button class="quiet" disabled={busy} onclick={dismiss}>Cancel</button><button
              class="primary"
              disabled={busy || !!ui.jobs || ui.checkingModels || ui.checkingActivity}
              onclick={() => download(ui.parameter)}
            >
              <Download size={17} />Download {bytes(model.size)}
            </button>
          </div>
        {:else if ui.modal === 'review' && ui.review}
          {const r = $derived(ui.review)}
          <div class="group tight">
            <h3>{r.label}</h3>
            <p class="copy">{r.model} · Ollama {r.version}</p>
          </div>
          <div class="stats">
            <div><small>Prompts</small><strong>{r.prompts.length}</strong></div>
            <div><small>Measured</small><strong>{number(r.measured)}</strong></div>
            <div><small>Total requests</small><strong>{number(r.total)}</strong></div>
          </div>
          <p>
            {r.warmups} warm-ups{r.unloaded ? ' and ' + r.unloaded + ' unloaded trials' : ''} are outside the
            measured set. {r.settings.preset === 'strict-check-v1'
              ? 'Strict Check grades 10 maths and 8 text prompts. It trims outer whitespace and requires exact case, punctuation and internal spaces. Only visible answers with a normal stop qualify.'
              : r.keyed
                ? 'Exact Check grades complete, visible answers. Extra words can cause a mismatch.'
                : 'This workload measures execution and timing. It has no answer key.'}
          </p>
          <dl class="facts">
            <dt>Output per request</dt>
            <dd>{number(r.settings.output_tokens)} tokens</dd>
            <dt>Requested context</dt>
            <dd>{number(r.settings.context_length)} tokens</dd>
            <dt>Maximum output</dt>
            <dd>{number(r.maximum_output)} tokens</dd>
            <dt>Temperature · Seed</dt>
            <dd>{r.settings.temperature} · {r.settings.seed}</dd>
            <dt>Request · Run time limits</dt>
            <dd>{r.settings.request_timeout}s · {r.settings.run_timeout}s</dd>
          </dl>
          {#if r.settings.observe_runtime}
            <p class="small">
              Local history will include available system CPU and RAM readings around measured requests and
              an Ollama snapshot after testing.
            </p>
          {/if}
          <VariantReview review={r} />
          {#each r.warnings as warning}<p class="callout warn">{warning}</p>{/each}
          <details>
            <summary>Model digest and prompts</summary><code>{r.digest}</code>
            <ol>
              {#each r.prompts as prompt}<li>{prompt}</li>{/each}
            </ol>
          </details>
          <p class="small">
            This sends the prompts to local Ollama. Benchmark history stores measurements and a prompt
            fingerprint. It omits prompt text, answer text and thinking text.
          </p>
          <div class="actions">
            <button class="quiet" onclick={dismiss} disabled={busy}>Edit settings</button><button
              class="primary"
              onclick={start}
              disabled={busy}
            >
              {#if busy}<LoaderCircle size={17} class="spin" />{/if}Start benchmark<ArrowRight size={17} />
            </button>
          </div>
        {:else if ui.modal === 'cancel' || ui.modal === 'stop'}
          <p>
            {ui.jobs?.kind === 'download'
              ? 'Ollama may retain downloaded layers and continue briefly. Refresh the library before retrying.'
              : 'Your completed trials will remain in Benchmark Results. Ollama may finish its current request.'}
          </p>
          {#if ui.modal === 'stop'}<p>
              Meridian will also disconnect. Your current screen and form entries will stay here.
            </p>{/if}
          <div class="actions">
            <button class="secondary" disabled={busy} onclick={dismiss}>Keep running</button><button
              class="danger"
              disabled={busy || !ui.jobs?.owned}
              onclick={() => cancel(ui.modal === 'stop')}
            >
              {ui.modal === 'stop' ? 'Stop and disconnect' : 'Stop operation'}
            </button>
          </div>
        {:else if ['saveComparison', 'rename', 'delete'].includes(ui.modal)}
          <HistoryDialogs />
        {:else if ui.modal === 'reset'}
          <p>
            This resets appearance, lesson progress, agreements, model preference and future test defaults,
            including unsaved edits to those defaults. Your current test settings, saved runs and installed
            models will stay intact.
          </p>
          <div class="actions">
            <button class="secondary" onclick={dismiss}>Cancel</button><button
              class="danger"
              onclick={() => {
                Object.assign(prefs, freshPreferences())
                ui.defaultsDraft = { ...prefs.config }
                ui.setupTerms = ui.setupUse = false
                ui.answers = {}
                ui.sliders = {}
                dismiss()
              }}
            >
              Reset preferences
            </button>
          </div>
        {/if}
      {/key}
      {#if ui.problem}<p class="callout error" role="alert">{ui.problem}</p>{/if}
    </div>
  {/if}
</dialog>

<style>
  dialog {
    --inset: clamp(20px, 3vw, 31px);
    color: var(--ink);
    border: 1px solid var(--border);
    border-radius: 29px;
    padding: 0;
    max-height: calc(100dvh - 60px);
    width: min(576px, calc(100vw - 30px));
    max-width: none;
    background: var(--paper);
    box-shadow:
      0 40px 125px #170f2b42,
      0 8px 26px #1915270d;
    overscroll-behavior: contain;
    scrollbar-width: thin;
    overflow: auto;
    overflow-wrap: anywhere;
    scroll-padding-top: 82px;
  }
  dialog[open] {
    animation: enter 0.33s var(--ease);
  }
  dialog::backdrop {
    background: #16142050;
    backdrop-filter: blur(8px) saturate(0.82);
    animation: veil 0.26s var(--ease);
  }
  :global(.dark) dialog::backdrop {
    background: #07050d91;
  }
  :global(.still) dialog::backdrop {
    animation: none;
  }
  @keyframes enter {
    from {
      transform: translateY(14px) scale(0.98);
      opacity: 0.2;
    }
  }
  @keyframes veil {
    from {
      opacity: 0;
    }
  }
  dialog.document,
  dialog.fit,
  dialog.review {
    width: min(752px, calc(100vw - 30px));
  }
  dialog.cancel,
  dialog.stop {
    width: min(490px, calc(100vw - 30px));
  }
  dialog.search {
    margin-top: clamp(20px, 13vh, 152px);
    max-height: calc(85dvh - 20px);
  }
  .modal-title {
    position: sticky;
    top: 0;
    padding: calc(var(--inset) - 7px) var(--inset) 16px;
    flex-wrap: nowrap;
    z-index: 4;
    background: color-mix(in srgb, var(--paper), transparent 5%);
    backdrop-filter: blur(20px);
  }
  .modal-title h2 {
    flex: 1;
    font-size: clamp(22px, 2vw, 28px);
    outline: 0;
  }
  .modal-title .icon {
    background: var(--well);
    border-radius: 50%;
    width: 36px;
    height: 36px;
    margin-right: -3px;
  }
  .modal-title .icon:hover {
    background: var(--press);
  }
  .modal-body {
    padding: 3px var(--inset) var(--inset);
    --gap: 20px;
  }
  .modal-body :global(:focus-visible) {
    scroll-margin-block-start: 6rem;
  }
  .mini {
    gap: 4px;
  }
  .mini .eyebrow {
    padding: 0 9px 5px;
  }
  .mini button {
    padding: 12px 9px;
    justify-content: flex-start;
    text-align: left;
    gap: 12px;
  }
  .mini button:hover {
    background: var(--well);
  }
  .mini :global(svg) {
    color: var(--muted);
  }
  @media (max-width: 600px) {
    dialog {
      --inset: 19px;
      border-radius: 26px;
      max-height: calc(100dvh - 24px);
    }
    dialog.search {
      margin-top: 10px;
      max-height: calc(100dvh - 20px);
    }
    .modal-body {
      --gap: 17px;
    }
  }
</style>
