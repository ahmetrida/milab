<script lang="ts">
  import { tick } from 'svelte'
  import type { Counts } from './contracts'
  import { call, message } from './bridge'
  import {
    Check,
    ArrowRight,
    ArrowUpRight,
    FlaskConical,
    ListChecks,
    SlidersHorizontal,
    LoaderCircle
  } from '@lucide/svelte'
  import {
    ui,
    prefs,
    byTag,
    pendingPrompts,
    browse,
    go,
    openDialog,
    tasks,
    levels,
    number,
    type Mode
  } from './store.svelte'
  import { workload, selectMode } from './models'
  import { review } from './runtime'
  import { valid } from './preferences'
  import Icon from './Icon.svelte'
  import Origami from './Origami.svelte'
  import Parameters from './Parameters.svelte'
  import Prompts from './Prompts.svelte'
  import Activity from './Activity.svelte'
  import InventoryStatus from './InventoryStatus.svelte'
  const lab = ui.lab
  const modes = [
    ['quick', 'Quick Check', 'Timer', 'Three everyday prompts for speed and responsiveness.'],
    ['exact', 'Exact Check', 'FileCheck2', 'Three fixed prompts with exact answer keys.'],
    ['strict', 'Strict Check', 'Scale', '18 short answers in maths, formatting and extraction.'],
    ['task', 'Task benchmark', 'Box', 'Choose one task and a difficulty.'],
    ['full', 'Complete benchmark', 'LayoutGrid', 'All 120 prompts across ten tasks.'],
    ['custom', 'Custom prompts', 'NotebookPen', 'Write, copy or import your own prompts.']
  ] as const
  let model = $derived(byTag(lab.model))
  let canChoose = $derived(ui.inventory.some((m) => !m.problem && m.digest))
  let test = $derived(workload())
  let count = $derived(test?.prompts.length ?? lab.custom.length)
  let counts = $state<Counts>()
  let countError = $state('')

  $effect(() => {
    const prompts = count
    const { repeats, cold_start } = lab.params
    counts = undefined
    countError = ''
    if (!prompts || !Number.isInteger(repeats) || repeats < 1 || repeats > 20 || ui.route !== 'lab') return
    let current = true
    const timer = setTimeout(() => {
      void call('estimate', { prompts, repeats, cold_start }).then(
        (result) => {
          if (current) counts = result
        },
        (e) => {
          if (current) countError = message(e)
        }
      )
    }, 120)
    return () => {
      current = false
      clearTimeout(timer)
    }
  })
  let prompts = $state<HTMLDetailsElement>()
  let settings = $state<HTMLDetailsElement>()
  function select(tag: string) {
    lab.autoSelect = false
    lab.model = tag
    lab.digest = byTag(tag)?.digest || ''
    lab.info = ''
    lab.error = ''
  }
  async function show(block?: HTMLDetailsElement) {
    if (!block) return
    block.open = true
    await tick()
    block.scrollIntoView({ block: 'nearest' })
    block.querySelector('summary')?.focus({ preventScroll: true })
  }
  function mode(id: Mode) {
    selectMode(id)
    if (id === 'custom') void show(prompts)
  }
</script>

{#if ui.route === 'work'}<Activity />
{:else}
  <div class="stack bench">
    <div class="grid studio">
      <div class="stack">
        <section class="card group">
          <div class="split">
            <h2>Choose a model</h2>
            <button class="link" onclick={() => browse()}>Model Library<ArrowUpRight size={17} /></button>
          </div>
          <div class="row picker">
            {#if model}<Origami art={model.art} size={55} />{/if}
            <select
              aria-label="Model"
              disabled={!ui.online || ui.checkingModels || !canChoose}
              value={lab.model}
              onchange={(e) => select(e.currentTarget.value)}
            >
              <option value="">
                {ui.online ? 'Select an installed model…' : 'Connect to see installed models'}
              </option>
              {#each ui.inventory as m}<option value={m.tag} disabled={!!m.problem}>
                  {m.name}{prefs.defaultModel === m.tag && prefs.defaultDigest === m.digest
                    ? ' · Preferred'
                    : ''}{m.name === m.tag ? '' : ' · ' + m.tag}
                </option>{/each}
            </select>
          </div>
          <InventoryStatus />
          {#if !ui.online && !ui.fault}<p class="caption">
              Prepare a test here. Connect Ollama when you’re ready to select your local model.
            </p>
          {:else if ui.online && !ui.checkingModels}
            {#if lab.info && canChoose && (!ui.readingsStale || !lab.autoSelect)}<p class="caption">
                {lab.info}
              </p>{/if}
            {#if !ui.readingsStale && !ui.inventory.length}<p class="caption">
                No local models found. Open the Model Library to find one.
              </p>
            {:else if !ui.readingsStale && !canChoose}
              <p class="caption">
                No installed model is available for testing. Check each model in the Model Library.
              </p>
            {/if}
          {/if}
          {#if model?.local}<div class="wrap">
              <span class={['pill', { good: !ui.readingsStale }]}>
                {ui.readingsStale ? 'Previously listed' : 'Installed'}
              </span>{#if model.quant}<span class="pill">
                  {model.quant}
                </span>{/if}{#if model.external}<span class="pill warn">Verify source</span>{/if}
              <button class="link" onclick={() => openDialog('fit', model!.tag)}>Check fit</button>
            </div>{/if}
        </section>
        <section class="card stack">
          <h2>Choose a test</h2>
          <div role="group" aria-label="Workload" class="modes">
            {#each modes as [id, name, glyph, desc]}
              <button class="row" aria-pressed={lab.mode === id} onclick={() => mode(id)}>
                <span class="badge"><Icon name={glyph} /></span><span class="fill">
                  {name}<small>{desc}</small>
                </span>
                <i>
                  {#if lab.mode === id}<Check size={14} strokeWidth={3} />{/if}
                </i>
              </button>
            {/each}
          </div>
          {#if lab.mode === 'task'}<div class="form-grid">
              <label>
                Task<select
                  aria-label="Task"
                  bind:value={lab.task}
                  onchange={(e) => {
                    lab.task = +e.currentTarget.value
                    selectMode('task')
                  }}
                >
                  {#each tasks as t, i}<option value={i}>{t}</option>{/each}
                </select>
              </label>
              <label>
                Difficulty<select
                  aria-label="Difficulty"
                  bind:value={lab.level}
                  onchange={(e) => {
                    lab.level = +e.currentTarget.value
                    selectMode('task')
                  }}
                >
                  {#each levels as l, i}<option value={i}>{l}</option>{/each}
                </select>
              </label>
            </div>{/if}
        </section>
        <section class="card">
          <details bind:this={prompts} open={lab.mode === 'custom'}>
            <summary>
              <span class="row">
                <ListChecks size={21} />{lab.mode === 'custom' ? 'Private prompts' : 'Review prompts'}<span
                  class="pill"
                >
                  {count}
                </span>
              </span>
            </summary>
            <Prompts />
          </details>
        </section>
        <section class="card">
          <details bind:this={settings} bind:open={lab.advanced}>
            <summary><span class="row"><SlidersHorizontal size={21} />Advanced settings</span></summary>
            <Parameters bind:p={lab.params} />
          </details>
        </section>
        <div class="split clearfix">
          <p class="small">Changes apply to this test only.</p>
          <button
            class="link"
            onclick={() => {
              lab.params = { ...prefs.config }
              lab.changed = false
              selectMode(lab.mode)
            }}
          >
            Reset test settings
          </button>
        </div>
      </div>
      <aside class="card stack plan" aria-label="Test plan">
        <div class="row">
          <span class="badge"><FlaskConical size={23} /></span>
          <div class="group tight">
            <h2>Test plan</h2>
            <span class="caption">{test?.label || 'Custom prompts'}</span>
          </div>
        </div>
        <div class="totals">
          <div><strong>{count}</strong><small>Prompts</small></div>
          <div><strong>{lab.params.repeats ?? '—'}</strong><small>Repeats</small></div>
          <div><strong>{lab.params.output_tokens ?? '—'}</strong><small>Token limit</small></div>
        </div>
        <dl>
          <dt>Context</dt>
          <dd>{number(lab.params.context_length)} tokens</dd>
          {#if counts}
            <dt>Planned trials</dt>
            <dd data-testid="trial-plan">
              {number(counts.total)} total · {number(counts.measured)} measured
            </dd>
            <dt>Warm-ups</dt>
            <dd>{number(counts.warmups)}</dd>
            {#if counts.unloaded}<dt>Unloaded trials</dt>
              <dd>{number(counts.unloaded)}</dd>{/if}
          {/if}
          <dt>Thinking</dt>
          <dd>{lab.params.think === null ? 'Model default' : lab.params.think ? 'On' : 'Off'}</dd>
        </dl>
        {#if countError}<p class="callout warn" role="status">{countError}</p>{/if}
        <div class="wrap">
          <button class="link" onclick={() => show(prompts)}>
            {lab.mode === 'custom' ? 'Open editor' : 'Inspect prompts'}<ArrowRight size={16} />
          </button>
          <button class="link" onclick={() => show(settings)}>Adjust settings</button>
        </div>
        <p class="small">
          {test?.keyed
            ? 'Only complete, visible answers with a normal stop count towards accuracy.'
            : 'This test measures execution and timing. Answers are ungraded.'}
          {#if lab.mode === 'strict'}
            Case, punctuation and internal spaces must match. This checks the requested text only.
          {/if}
          {lab.mode === 'full' ? 'Allow extra time for the complete collection.' : ''}
        </p>
        {#if lab.params.repeats < 3}<p class="callout warn">
            Paired timing comparisons need at least three measured repeats.
          </p>{/if}
        {#if !valid(lab.params)}<p class="callout warn">Check your advanced settings before review.</p>{/if}
        {#if lab.mode === 'custom' && lab.draft.trim()}<p class="callout warn">
            Add the unfinished prompt to the list or clear its text to continue.
          </p>{/if}
        {#if lab.mode === 'custom' && (lab.reading || lab.preview.length)}
          <p class="callout warn">
            {lab.reading ? 'Reading your prompt list…' : 'Add or discard the import preview before review.'}
          </p>
        {/if}
        {#if lab.error}<p class="callout error" role="alert">{lab.error}</p>{/if}
        <div class="group buttons">
          {#if ui.jobs}<button class="primary" onclick={() => go('work', true)}>
              View progress<ArrowRight size={18} />
            </button>
          {:else if !ui.online}<button class="primary" onclick={() => openDialog('setup')}>
              Connect Ollama<ArrowRight size={18} />
            </button>
          {:else if ui.checkingModels || ui.checkingActivity}<button class="primary" disabled>
              Checking models…
            </button>
          {:else if !canChoose}<button class="primary" onclick={() => browse()}>
              Find a model<ArrowRight size={18} />
            </button>
          {:else}
            <button
              class="primary"
              onclick={review}
              disabled={!lab.digest ||
                !!model?.problem ||
                !count ||
                ui.working ||
                !valid(lab.params) ||
                pendingPrompts()}
            >
              {#if ui.working}<LoaderCircle class="spin" size={17} />Checking…{:else}Review benchmark<ArrowRight
                  size={18}
                />{/if}
            </button>
          {/if}
        </div>
      </aside>
    </div>
  </div>
{/if}

<style>
  .bench {
    container: bench / inline-size;
  }
  .studio {
    grid-template-columns: 1.55fr 1fr;
  }
  .plan {
    position: sticky;
    top: 20px;
    gap: 21px;
    background: radial-gradient(ellipse at 98% -19%, var(--tint), transparent 48%), var(--paper);
  }
  .plan dl {
    gap: 10px 12px;
    grid-template-columns: 1fr 1.4fr;
  }
  .modes {
    display: grid;
    gap: 9px;
  }
  .modes button {
    text-align: left;
    padding: 13px 15px;
    justify-content: flex-start;
    border-radius: 19px;
    border: 1px solid var(--border);
    font-size: 16px;
    gap: 14px;
  }
  .modes button:hover {
    background: var(--well);
  }
  .modes button[aria-pressed='true'] {
    border-color: var(--accent);
    box-shadow: 0 0 0 0.5px var(--accent);
    background: color-mix(in srgb, var(--tint), transparent 37%);
  }
  .modes .badge {
    color: var(--muted);
    background: var(--well);
  }
  .modes button[aria-pressed='true'] .badge {
    background: var(--paper);
    color: var(--violet);
  }
  .modes small {
    font-weight: 418;
    display: block;
    margin-top: 3px;
  }
  .modes i {
    width: 20px;
    height: 20px;
    border: 1.5px solid var(--outline);
    border-radius: 50%;
    display: grid;
    place-items: center;
    flex-shrink: 0;
  }
  .modes button[aria-pressed='true'] i {
    border-color: transparent;
    background: var(--fill);
    color: var(--on);
  }
  .plan .badge {
    width: 49px;
    height: 49px;
    border-radius: 17px;
  }
  .totals {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    border-radius: 19px;
    padding: 17px 4px;
    background: var(--well);
  }
  .totals > div {
    display: grid;
    gap: 4px;
    text-align: center;
    align-content: center;
  }
  .totals > div + div {
    border-left: 1px solid var(--edge);
  }
  .totals strong {
    font-size: clamp(23px, 2.55cqw, 35px);
    font-weight: 578;
    letter-spacing: -0.043em;
    font-variant-numeric: tabular-nums;
  }
  .totals small {
    font-size: 13px;
  }
  .plan .buttons {
    gap: 11px;
  }
  .clearfix {
    margin-top: -11px;
    padding-inline: 5px;
  }
  section > details {
    margin-top: -7px;
  }
  section > details:not([open]) {
    margin-bottom: -7px;
  }
  @media (max-height: 780px) {
    .plan {
      position: static;
    }
  }
  @container bench (max-width:980px) {
    .studio {
      grid-template-columns: minmax(0, 1.4fr) minmax(330px, 1fr);
    }
    .plan {
      padding: 21px;
      gap: 16px;
    }
    .modes .badge {
      width: 39px;
      height: 39px;
    }
  }
  @container bench (max-width:815px) {
    .studio {
      grid-template-columns: 1fr;
    }
    .plan {
      position: static;
    }
    .modes {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
  @container bench (max-width:644px) {
    .modes {
      grid-template-columns: 1fr;
    }
    .modes button {
      padding: 12px;
      gap: 11px;
    }
    .modes small {
      font-size: 13px;
    }
  }
  @container bench (max-width:390px) {
    .modes .badge {
      display: none;
    }
    .picker :global(svg) {
      display: none;
    }
    .totals small {
      font-size: 12px;
    }
  }
</style>
