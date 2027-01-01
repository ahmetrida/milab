<script lang="ts">
  import { tick } from 'svelte'
  import {
    ArrowRight,
    ArrowUpRight,
    Check,
    ChevronRight,
    LayoutGrid,
    List,
    Pin,
    PinOff,
    X
  } from '@lucide/svelte'
  import {
    ui,
    prefs,
    tasks,
    byTag,
    preferenceFeedback,
    openDialog,
    lesson,
    guide,
    motionOff,
    type DisplayModel
  } from './store.svelte'
  import { external } from './runtime'
  import InventoryStatus from './InventoryStatus.svelte'
  import ModelTerms from './ModelTerms.svelte'
  import TransferStatus from './TransferStatus.svelte'
  import { modelSize, fits, labFor } from './models'
  import Origami from './Origami.svelte'
  import Finder from './Finder.svelte'
  import Pager from './Pager.svelte'

  let expanded = $derived(byTag(ui.expanded))
  const size = 9
  let filtered = $derived.by(() => {
    const q = ui.libQuery.trim().toLowerCase()
    return ui.models
      .filter(
        (m) =>
          (ui.libTask < 0 || m.tasks.includes(tasks[ui.libTask])) &&
          (ui.filter === 'All' ||
            (ui.filter === 'Installed' && m.local) ||
            (ui.filter === 'Downloadable' && m.downloadable) ||
            (ui.filter === 'External' && m.external)) &&
          [m.name, m.tag, m.quant, m.note, ...m.tasks].join(' ').toLowerCase().includes(q)
      )
      .sort((a, b) => Number(b.local) - Number(a.local))
  })
  let page = $derived(Math.min(ui.libPage, Math.max(0, Math.ceil(filtered.length / size) - 1)))
  let choices = $derived(
    filtered
      .slice(0, 6)
      .map((m) => ({ label: m.name, detail: m.tag, icon: 'Layers', pick: () => expand(m.tag) }))
  )
  function changed() {
    ui.libPage = 0
    ui.expanded = ''
  }
  async function expand(tag: string) {
    ui.expanded = tag
    await tick()
    const article = document.querySelector<HTMLElement>('.model-panel')
    article?.focus({ preventScroll: true })
    article?.scrollIntoView({ block: 'nearest', behavior: motionOff() ? 'instant' : 'smooth' })
  }
  function collapse() {
    const id = ui.expanded
    ui.expanded = ''
    tick().then(() => document.querySelector<HTMLElement>('[data-model="' + CSS.escape(id) + '"]')?.focus())
  }
  function pin(m: DisplayModel) {
    const choose = prefs.defaultModel !== m.tag || prefs.defaultDigest !== m.digest
    prefs.defaultModel = choose ? m.tag : ''
    prefs.defaultDigest = choose ? m.digest || '' : ''
    void preferenceFeedback(
      choose ? 'Preferred model saved for your next session.' : 'Automatic model selection restored.'
    )
  }
  function reset() {
    ui.libQuery = ''
    ui.libTask = -1
    ui.filter = 'All'
    changed()
  }
</script>

{#snippet availability(m: DisplayModel)}
  {#if m.local && ui.readingsStale}<span class="pill">Previously listed</span>
  {:else if m.local}<span class="pill good"><Check size={14} />Installed</span>
  {:else if m.downloadable}<span class="pill lilac">Direct download</span>
  {:else}<span class="pill">External source</span>{/if}
{/snippet}
<div class="stack library">
  <div class="card group shelf-tools">
    <div class="row find">
      <div class="fill">
        <Finder
          title="Search models, tasks or quantisation"
          bind:value={ui.libQuery}
          {choices}
          change={changed}
        />
      </div>
      <select class="task-filter" aria-label="Filter by task" bind:value={ui.libTask} onchange={changed}>
        <option value={-1}>All tasks</option>
        {#each tasks as task, i}<option value={i}>{task}</option>{/each}
      </select>
    </div>
    <div class="split">
      <div class="segment" role="group" aria-label="Availability">
        {#each ['All', 'Installed', 'Downloadable', 'External'] as value}
          <button
            aria-pressed={ui.filter === value}
            onclick={() => {
              ui.filter = value
              changed()
            }}
          >
            {value}
          </button>
        {/each}
      </div>
      <div class="row tight">
        <span class="small">{filtered.length} {filtered.length === 1 ? 'model' : 'models'}</span>
        <div class="row views">
          <button
            class="icon"
            aria-label="Grid view"
            aria-pressed={!ui.list}
            onclick={() => (ui.list = false)}
          >
            <LayoutGrid size={18} />
          </button>
          <button
            class="icon"
            aria-label="List view"
            aria-pressed={ui.list}
            onclick={() => (ui.list = true)}
          >
            <List size={18} />
          </button>
        </div>
      </div>
    </div>
    <InventoryStatus />
  </div>
  {#if !ui.online}<div class="split hint">
      <span class="small">Browse offline. Connect to check what’s installed on this device.</span>
      <button class="link" onclick={() => openDialog('setup')}>
        Connect Ollama <ArrowRight size={16} />
      </button>
    </div>{/if}
  {#if expanded}
    {const m = $derived(expanded)}
    {const fit = $derived(fits(m))}
    {#key m.tag}
      <article class="card model-panel stack" tabindex="-1" aria-labelledby="model-title">
        <div class="split start hero-line">
          <div class="row modelhead">
            <Origami art={m.art} size={86} />
            <div class="group tight">
              <div class="wrap">
                {@render availability(m)}{#if m.external}<span class="pill">
                    External installation
                  </span>{/if}
              </div>
              <h2 id="model-title">{m.name}</h2>
              {#if m.name !== m.tag}<code class="small">{m.tag}</code>{/if}
            </div>
          </div>
          <div class="row tight pin-tools">
            {#if m.local && m.digest && !m.problem}
              <button
                class="icon"
                aria-label="Pin as preferred model"
                title="Pin as preferred model"
                disabled={ui.checkingModels}
                aria-pressed={prefs.defaultModel === m.tag && prefs.defaultDigest === m.digest}
                onclick={() => pin(m)}
              >
                {#if prefs.defaultModel === m.tag && prefs.defaultDigest === m.digest}<PinOff
                    size={19}
                  />{:else}<Pin size={19} />{/if}
              </button>
            {/if}
            <button class="icon" aria-label="Close model" onclick={collapse}><X size={21} /></button>
          </div>
        </div>
        <div class="grid">
          <div class="group">
            <h3>What it’s for</h3>
            <p class="copy">{m.note}</p>
            <div class="wrap tight">
              {#each m.tasks as t}<button
                  class="pill lilac"
                  onclick={() => {
                    ui.libTask = tasks.indexOf(t)
                    ui.libQuery = ''
                    ui.libPage = 0
                  }}
                >
                  {t}
                </button>{/each}
            </div>
            <div class="wrap">
              <strong>{modelSize(m)}</strong><button
                class="link"
                data-focus="model-format"
                onclick={() => lesson(3)}
              >
                {m.quant || 'Quantisation unknown'}
              </button>
            </div>
          </div>
          <div class="pad group">
            <div class="split">
              <h3>On your device</h3>
              <button
                class={'pill ' + fit.tone}
                aria-label={'Check hardware fit · ' + fit.label}
                onclick={() => openDialog('fit', m.tag)}
              >
                {fit.label}
              </button>
            </div>
            <p>{fit.hint}</p>
            <button class="link left" onclick={() => openDialog('device')}>
              Device details <ChevronRight size={16} />
            </button>
          </div>
        </div>
        {#if m.problem}<p class="callout warn">{m.problem}</p>{/if}
        {#if ui.activity.download?.model === m.tag && ['stopped', 'interrupted', 'failed'].includes(ui.activity.download.state)}
          <div class="group tight pad">
            <h3>Last transfer · {ui.activity.download.stage}</h3>
            <TransferStatus transfer={ui.activity.download} />
            {#if ui.activity.download.state === 'failed' && ui.activity.download.error}
              <p class="small">{ui.activity.download.error}</p>
            {/if}
          </div>
        {/if}
        <ModelTerms model={m} />
        <details>
          <summary>Identity and source</summary>
          <div class="group tight">
            <span class="small">
              {!m.local
                ? 'Listed SHA-256'
                : ui.readingsStale
                  ? 'Last observed SHA-256'
                  : 'Installed SHA-256'}
            </span><code>
              {m.local ? m.digest || 'Unavailable' : m.manifest}
            </code>
            {#if m.changed}<p>Listed digest</p>
              <code>{m.manifest}</code>{/if}
            {#if m.source}<button class="link left" onclick={() => external({ site: 'model', tag: m.tag })}>
                Source and model licence<ArrowUpRight size={16} />
              </button>{/if}
          </div>
        </details>
        <div class="actions">
          {#if m.local && !m.problem}<button
              class="primary"
              disabled={ui.checkingModels}
              onclick={() => labFor(m.tag, ui.libTask)}
            >
              Use in Lab<ArrowRight size={17} />
            </button>
          {:else if m.local}<button class="secondary" onclick={() => guide(2)}>Check installation</button>
          {:else if m.downloadable && ui.online}<button
              class="primary"
              disabled={!!ui.jobs || ui.checkingModels || ui.checkingActivity}
              onclick={() => openDialog('download', m.tag)}
            >
              Review download<ArrowRight size={17} />
            </button>
          {:else if m.downloadable}<button class="primary" onclick={() => openDialog('setup')}>
              Connect Ollama
            </button>
          {:else}<button
              class="secondary"
              onclick={() => {
                ui.guideModel = m.tag
                guide(1)
              }}
            >
              Installation guide
            </button><button class="primary" onclick={() => external({ site: 'model', tag: m.tag })}>
              Model source<ArrowUpRight size={17} />
            </button>{/if}
        </div>
      </article>
    {/key}
  {/if}
  <div class={['entries', { list: ui.list }]}>
    {#each filtered.slice(page * size, (page + 1) * size) as m (m.tag)}
      <button
        class="card entry"
        data-model={m.tag}
        data-focus={'model-' + m.tag}
        aria-expanded={m.tag === ui.expanded}
        onclick={() => (m.tag === ui.expanded ? collapse() : expand(m.tag))}
      >
        <div class="row cap"><Origami art={m.art} size={64} />{@render availability(m)}</div>
        <div class="group tight">
          <h3>{m.name}</h3>
          <span class="small">{modelSize(m)} · {m.quant || 'Unknown format'}</span>
        </div>
        <p>{m.note}</p>
        <div class="row bottom">
          <span class={'pill ' + fits(m).tone}>{fits(m).label}</span><span class="arrow">
            <ChevronRight size={18} />
          </span>
        </div>
      </button>
    {/each}
  </div>
  {#if !ui.checkingModels && !filtered.length}<section class="card empty">
      <h2>
        {!ui.online && ['Installed', 'External'].includes(ui.filter)
          ? 'Connect to check installed models'
          : 'No matching models'}
      </h2>
      <p>Try a different name or clear the filters.</p>
      <button class="secondary" onclick={reset}>Clear filters</button>
    </section>{/if}
  <Pager
    {page}
    count={Math.ceil(filtered.length / size)}
    change={(p) => {
      ui.libPage = p
      ui.expanded = ''
      window.scrollTo(0, 0)
    }}
  />
</div>

<style>
  .library {
    container: library / inline-size;
  }
  .shelf-tools {
    padding: clamp(16px, 2.1cqw, 26px);
    gap: 17px;
  }
  .find select {
    width: 205px;
  }
  .views {
    background: var(--well);
    border-radius: 14px;
    padding: 3px;
    gap: 1px;
    margin-left: 10px;
  }
  .views .icon {
    width: 37px;
    height: 36px;
    border-radius: 12px;
  }
  .views .icon[aria-pressed='true'] {
    background: var(--paper);
    color: var(--violet);
    box-shadow: 0 1px 5px #1a162112;
  }
  .hint {
    gap: 7px;
    margin-block: -5px;
    padding-inline: 5px;
  }
  .entries {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: var(--gap);
  }
  .entry {
    display: flex;
    flex-direction: column;
    justify-content: flex-start;
    align-items: stretch;
    text-align: left;
    gap: 15px;
    position: relative;
    padding: clamp(18px, 2.32cqw, 33px);
    overflow: hidden;
  }
  .entry:before {
    content: '';
    position: absolute;
    inset: 0;
    background: radial-gradient(
      ellipse at 2% 2%,
      color-mix(in srgb, var(--tint), transparent 30%),
      transparent 52%
    );
    pointer-events: none;
  }
  .entry > * {
    position: relative;
  }
  .entry:hover,
  .entry[aria-expanded='true'] {
    transform: translateY(-3px);
    border-color: color-mix(in srgb, var(--accent), var(--edge) 32%);
    box-shadow: var(--shadowUp);
  }
  .entry .cap {
    justify-content: space-between;
    gap: 8px;
    margin: -5px 0 2px -3px;
  }
  .entry p {
    font-size: 15px;
    line-height: 1.43;
    font-weight: 419;
    color: var(--copy);
    margin-bottom: 3px;
  }
  .bottom .small {
    font-size: 14px;
    font-weight: 455;
  }
  .entry h3 {
    letter-spacing: -0.03em;
    font-size: clamp(19px, 1.94cqw, 25px);
  }
  .entry .bottom {
    margin-top: auto;
    border-top: 1px solid var(--border);
    padding-top: 13px;
    font-weight: 455;
  }
  .arrow {
    border-radius: 50%;
    background: var(--well);
    color: var(--copy);
    width: 32px;
    height: 32px;
    display: grid;
    place-items: center;
    transition: background 0.22s;
  }
  .entry:hover .arrow {
    color: var(--violet);
    background: var(--tint);
  }
  .list {
    grid-template-columns: 1fr;
    gap: 11px;
  }
  .list .entry {
    display: grid;
    grid-template-columns: 50px 1.3fr 1.55fr auto;
    align-items: center;
    padding: 17px 20px;
    gap: 20px;
    border-radius: 20px;
  }
  .list .entry .cap {
    display: contents;
  }
  .list .cap :global(svg:first-child) {
    width: 50px;
    height: 52px;
  }
  .list .cap :global(.pill) {
    grid-area: 1/3;
    justify-self: start;
  }
  .list .entry p {
    display: none;
  }
  .list .entry h3 {
    font-size: 17px;
  }
  .list .bottom {
    margin: auto 0;
    padding: 0;
    border: 0;
    gap: 16px;
    justify-content: flex-end;
  }
  .list .bottom .small {
    font-size: 13px;
  }
  .model-panel {
    outline: none;
    animation: appear 0.38s var(--ease);
    background:
      radial-gradient(ellipse at 12% 0%, color-mix(in srgb, var(--tint), transparent 25%), transparent 42%),
      var(--paper);
  }
  .model-panel .pad {
    align-self: stretch;
  }
  .model-panel .pad .pill {
    background: var(--paper);
  }
  .model-panel .pill {
    padding-block: 7px;
  }
  .model-panel button.pill:hover {
    box-shadow: inset 0 0 0 1px var(--accent);
  }
  .modelhead {
    gap: 22px;
    flex: 1;
  }
  .hero-line {
    flex-wrap: nowrap;
  }
  .modelhead h2 {
    font-size: clamp(23px, 2.56cqw, 32px);
  }
  .pin-tools .icon {
    background: var(--well);
  }
  .pin-tools .icon:hover,
  .pin-tools .icon[aria-pressed='true'] {
    color: var(--violet);
    background: var(--tint);
  }
  @container library (max-width:895px) {
    .entries:not(.list) {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }
  @container library (max-width:690px) {
    .find {
      display: grid;
      grid-template-columns: 1fr auto;
    }
    .find :global(.finder) {
      grid-column: 1/-1;
    }
    .find select {
      width: 100%;
    }
    .library .model-panel > .grid {
      grid-template-columns: 1fr;
    }
    .modelhead {
      gap: 15px;
    }
    .modelhead :global(svg:first-child) {
      width: 60px;
      height: 60px;
    }
    .list .entry {
      grid-template-columns: 50px minmax(0, 1fr) auto;
      gap: 4px 11px;
      padding: 14px;
    }
    .list .cap :global(.pill) {
      grid-area: 2/2;
      justify-self: start;
      font-size: 12px;
      padding-inline: 0;
      background: transparent;
    }
    .list .cap :global(svg:first-child) {
      grid-row: span 2;
    }
    .list .bottom {
      grid-row: span 2;
    }
    .list .bottom .small {
      display: none;
    }
  }
  @container library (max-width:510px) {
    .library .entries:not(.list) {
      grid-template-columns: minmax(0, 1fr);
    }
    .entries:not(.list) .entry {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 12px 9px;
    }
    .entry > .cap,
    .entry > p {
      grid-column: 1/-1;
    }
    .entry > .bottom {
      grid-area: 2/2;
      border: none;
      padding: 0;
      align-self: center;
      margin: 0;
    }
    .entry > .bottom .small {
      display: none;
    }
    .entry .cap :global(svg:first-child) {
      width: 52px;
      height: 52px;
    }
    .shelf-tools > .split {
      gap: 6px;
    }
    .shelf-tools .segment {
      width: 100%;
    }
    .shelf-tools .segment button {
      font-size: 13.5px;
      padding-inline: 6px;
    }
    .shelf-tools > .split > .row {
      width: 100%;
      justify-content: space-between;
    }
    .modelhead :global(svg:first-child) {
      display: none;
    }
    .pin-tools {
      gap: 4px;
      flex-direction: column;
    }
    .model-panel .icon {
      width: 37px;
      height: 37px;
    }
  }
</style>
