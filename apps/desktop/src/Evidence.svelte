<script lang="ts">
  import { onDestroy } from 'svelte'
  import { ArrowRight, ArrowLeftRight, ChevronRight, Plus, LoaderCircle, RefreshCw } from '@lucide/svelte'
  import { ui, go, byTag, when, detail, object } from './store.svelte'
  import { call, message } from './bridge'
  import { followRun } from './runtime'
  import type { Entry } from './contracts'
  import { clearComparison, startCompare } from './history'
  import { outputLimit } from './conditions'
  import Results from './Results.svelte'
  import Compare from './Compare.svelte'
  import Origami from './Origami.svelte'
  import Pager from './Pager.svelte'
  import Finder from './Finder.svelte'

  let waiting = $state(false),
    error = $state(''),
    revision = $state(0)
  let searchTimer: ReturnType<typeof setTimeout> | undefined
  let comparing = $derived(ui.route === 'compare')
  let page = $derived(ui.history)
  let activeJob = $derived(ui.jobs?.id)
  let term = $state(ui.resultQuery)
  let localHits = $derived(
    (page?.items || [])
      .filter((row) => row.status !== 'running')
      .slice(0, 6)
      .map((r) => ({
        label: r.title || r.model,
        detail: [r.title && r.model, r.label, outputLimit(r), when(r.created_at)]
          .filter(Boolean)
          .join(' · '),
        icon: 'FileText',
        pick: () => (comparing ? select(r) : detail(r.run_id))
      }))
  )
  function search(immediate = false) {
    clearTimeout(searchTimer)
    const apply = () => {
      searchTimer = undefined
      ui.resultQuery = term.trim().slice(0, 128)
      ui.resultOffset = 0
    }
    if (immediate) apply()
    else searchTimer = setTimeout(apply, 220)
  }
  onDestroy(() => {
    if (searchTimer !== undefined) search(true)
  })
  function select(r: Entry) {
    if (ui.selected.some((x) => x.run_id === r.run_id) || ui.selected.length >= 5) return
    ui.selected.push(r)
    clearComparison()
  }
  function show(r: Entry) {
    if (r.status === 'running') followRun(r)
    else if (comparing) select(r)
    else detail(r.run_id)
  }
  $effect(() => {
    const route = ui.route,
      query = ui.resultQuery,
      offset = ui.resultOffset,
      order = ui.resultOrder,
      status = ui.resultStatus,
      id = ui.activeId
    const refresh = revision + ui.historyRevision,
      active = activeJob
    let current = true
    error = ''
    if (route === 'details') {
      if (!id) return
      waiting = true
      call('detail', { id })
        .then((result) => {
          if (current) ui.result = result
        })
        .catch((e) => {
          if (current) error = message(e)
        })
        .finally(() => {
          if (current) waiting = false
        })
    } else {
      waiting = true
      call('history', { query, offset, order, status })
        .then((value) => {
          if (!current) return
          ui.history = value
          if (offset >= value.total && offset > 0) ui.resultOffset = 0
        })
        .catch((e) => {
          if (current) error = message(e)
        })
        .finally(() => {
          if (current) waiting = false
        })
    }
    return () => {
      current = false
    }
  })
</script>

{#if error}
  <section class="card group">
    <h2>Couldn’t open the saved evidence</h2>
    <p role="alert">{error}</p>
    <div><button class="secondary" onclick={() => revision++}>Try again</button></div>
  </section>
{:else if ui.route === 'details'}
  {#if ui.result?.run_id === ui.activeId && ui.result}<Results result={ui.result} />{:else}<p
      class="row"
      role="status"
    >
      <LoaderCircle class="spin" />Opening saved results…
    </p>{/if}
{:else}
  <div class="stack">
    {#if comparing}<Compare />{/if}
    <div class="split tools">
      <div class="fill">
        <Finder
          bind:value={term}
          choices={term.trim() === ui.resultQuery ? localHits : []}
          title="Search names, models, tests and run IDs"
          change={() => search()}
          submit={() => search(true)}
        />
      </div>
      <select
        aria-label="Filter run status"
        bind:value={ui.resultStatus}
        onchange={() => (ui.resultOffset = 0)}
      >
        <option value="all">All statuses</option>
        <option value="complete">Completed</option>
        <option value="running">Running</option>
        <option value="cancelled">Cancelled</option>
        <option value="failed">Failed</option>
        <option value="interrupted">Interrupted</option>
      </select>
      <select aria-label="Sort runs" bind:value={ui.resultOrder} onchange={() => (ui.resultOffset = 0)}>
        <option value="newest">Newest first</option>
        <option value="oldest">Oldest first</option>
      </select>
      <button
        class="icon"
        title="Refresh history"
        aria-label="Refresh history"
        disabled={waiting}
        onclick={() => revision++}
      >
        <RefreshCw size={18} class={waiting ? 'spin' : ''} />
      </button>
      {#if !comparing}<button class="primary" onclick={() => go('lab')}>
          <Plus size={17} />New benchmark
        </button>{/if}
    </div>
    {#if page?.notice}<p class="callout warn" role="status">{page.notice}</p>{/if}
    {#if ui.resultQuery || ui.resultStatus !== 'all'}
      <button
        class="link clear"
        onclick={() => {
          term = ''
          ui.resultStatus = 'all'
          search(true)
        }}
      >
        Clear filters
      </button>
    {/if}
    {#if page?.total}
      <div class="split">
        <h2>{comparing ? 'Choose saved runs' : 'Saved runs'}</h2>
        <span class="small">{page.total} {page.total === 1 ? 'result' : 'results'}</span>
      </div>
      <div class="group">
        {#each page.items as row (row.run_id)}
          {const index = $derived(ui.selected.findIndex((x) => x.run_id === row.run_id))}
          {const blocked = $derived(
            comparing && (index !== -1 || ui.selected.length >= 5 || row.status === 'running')
          )}
          <article class="card record">
            <button
              class="row main-record"
              disabled={blocked || (row.status === 'running' && !ui.jobs)}
              data-focus={'result-' + row.run_id}
              onclick={() => show(row)}
            >
              <Origami art={byTag(row.model)?.art ?? 0} size={56} />
              <span class="group tight fill">
                <strong>{row.title || row.model}</strong><span class="small">
                  {row.title ? row.model + ' · ' : ''}{row.label} · {when(row.created_at)}
                </span>
                <span class="small">
                  {outputLimit(row)} · <code class="small">{row.run_id.slice(0, 8)}</code>
                </span>
              </span>
              <span class={['pill', { good: row.status === 'complete', warn: row.status !== 'complete' }]}>
                {row.status}
              </span>
              {#if comparing}<span class="link">
                  {index >= 0 ? 'Slot ' + (index + 1) : 'Add'}
                </span>{:else}<ChevronRight size={19} />{/if}
            </button>
            {#if !comparing && row.status !== 'running'}
              <button
                class="icon"
                aria-label={'Compare ' + row.model + ' ' + row.run_id.slice(0, 8)}
                title="Compare this run"
                onclick={() => startCompare(row)}
              >
                <ArrowLeftRight size={19} />
              </button>
            {/if}
          </article>
        {/each}
      </div>
      <Pager
        page={page.offset / page.limit}
        count={Math.ceil(page.total / page.limit)}
        change={(p) => {
          ui.resultOffset = p * (ui.history?.limit || 30)
          window.scrollTo(0, 0)
        }}
      />
    {:else if waiting}<p class="row" role="status"><LoaderCircle class="spin" />Opening history…</p>
    {:else}
      <section class="card empty">
        <img src={object(comparing ? 8 : 10)} width="96" alt="" />
        <h2>
          {ui.resultQuery || ui.resultStatus !== 'all'
            ? 'No matching runs'
            : comparing
              ? 'Run two benchmarks to compare'
              : 'No benchmarks yet'}
        </h2>
        <p>
          {ui.resultQuery || ui.resultStatus !== 'all'
            ? 'Try a different name, model, status, test or ID.'
            : 'Test an installed model to see timing and answer coverage here.'}
        </p>
        {#if !ui.resultQuery && ui.resultStatus === 'all'}<button class="primary" onclick={() => go('lab')}>
            Open Benchmark Lab <ArrowRight size={17} />
          </button>{/if}
      </section>
    {/if}
  </div>
{/if}

<style>
  .tools select {
    width: auto;
    max-width: 100%;
  }
  .clear {
    justify-self: start;
    align-self: start;
  }
  .record .small {
    overflow-wrap: anywhere;
  }
  .tools .fill {
    min-width: min(220px, 100%);
  }
  .record {
    display: flex;
    padding: 0;
    align-items: center;
    gap: 8px;
  }
  .record:hover {
    box-shadow: var(--shadowUp);
    border-color: var(--edge);
  }
  .main-record {
    background: none;
    flex: 1;
    min-width: 0;
    text-align: left;
    border-radius: var(--rad);
    gap: 19px;
    padding: 20px;
  }
  .main-record strong {
    font-size: 19px;
    overflow-wrap: anywhere;
  }
  .record > .icon {
    margin-right: 15px;
  }
  code.small {
    font-size: 12px;
  }
  @media (max-width: 680px) {
    .main-record {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 6px;
      padding: 16px 8px 16px 16px;
    }
    .main-record :global(svg:first-child) {
      display: none;
    }
    .main-record .fill {
      grid-column: 1/-1;
    }
    .main-record .pill {
      justify-self: start;
    }
    .record > .icon {
      margin-right: 8px;
    }
  }
</style>
