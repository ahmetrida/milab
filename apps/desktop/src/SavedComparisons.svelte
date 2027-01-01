<script lang="ts">
  import { Bookmark, Pencil, Trash2, RefreshCw, ChevronRight } from '@lucide/svelte'
  import { ui, when } from './store.svelte'
  import { openSaved, rename, reviewDelete } from './history'
  import { call, message } from './bridge'
  import type { Page, SavedComparison } from './contracts'
  import Pager from './Pager.svelte'

  let page = $state<Page<SavedComparison>>()
  let error = $state('')
  let busy = $state(false)
  let revision = $state(0)

  $effect(() => {
    const query = ui.savedQuery.trim()
    const offset = ui.savedOffset
    const order = ui.savedOrder
    const refresh = ui.historyRevision + revision
    let current = true
    busy = true
    const timer = setTimeout(
      async () => {
        try {
          const value = await call('comparisons', { query, offset, order })
          if (!current) return
          if (offset > 0 && offset >= value.total) ui.savedOffset = 0
          page = value
          error = ''
        } catch (e) {
          if (current) error = message(e)
        } finally {
          if (current) busy = false
        }
      },
      query ? 200 : 0
    )
    return () => {
      current = false
      clearTimeout(timer)
    }
  })
</script>

<section class="card group saved" aria-labelledby="saved-title">
  <div class="split">
    <h2 tabindex="-1" id="saved-title">Saved comparisons</h2>
    <div class="row">
      {#if page}<span class="pill">{page.total}</span>{/if}
      <button
        class="icon"
        aria-label="Refresh saved comparisons"
        disabled={busy}
        onclick={() => revision++}
      >
        <RefreshCw size={17} class={busy ? 'spin' : ''} />
      </button>
    </div>
  </div>
  {#if error}
    <p class="callout warn" role="alert">{error}</p>
  {:else if page}
    {#if page.total > 3 || ui.savedQuery || ui.savedOrder === 'oldest'}
      <div class="split">
        <input
          aria-label="Search comparison names"
          class="fill"
          type="search"
          placeholder="Search comparison names"
          maxlength="128"
          bind:value={ui.savedQuery}
          oninput={() => (ui.savedOffset = 0)}
        />
        <select
          aria-label="Sort comparisons"
          bind:value={ui.savedOrder}
          onchange={() => (ui.savedOffset = 0)}
        >
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest first</option>
        </select>
      </div>
    {/if}
    {#each page.items as item (item.id)}
      <div class="saved-item">
        <button
          class="row pick"
          aria-label={'Open ' + item.title}
          aria-pressed={ui.group?.id === item.id}
          disabled={ui.working || !!item.problem || busy}
          onclick={() => openSaved(item)}
        >
          <span class="badge"><Bookmark size={20} /></span>
          <span class="group tight fill">
            <strong>{item.title}</strong>
            <small>{item.ids.length} runs · {when(item.created_at)}</small>
            <small>Reference {item.ids[0].slice(0, 8)} · {item.method}</small>
          </span>
          <ChevronRight size={17} />
        </button>
        <div class="row tight actions">
          <button
            class="icon"
            title="Rename"
            aria-label={'Rename ' + item.title}
            disabled={ui.working || !!ui.jobs || busy}
            onclick={() => rename(item)}
          >
            <Pencil size={17} />
          </button>
          <button
            class="icon"
            title="Delete comparison"
            aria-label={'Delete ' + item.title}
            disabled={ui.working || !!ui.jobs || busy}
            onclick={() => reviewDelete('comparison', item.id)}
          >
            <Trash2 size={17} />
          </button>
        </div>
      </div>
      {#if item.problem}<p class="callout warn">{item.problem}</p>{/if}
    {:else}
      <p class="copy">
        {ui.savedQuery
          ? 'No names match this search.'
          : 'Save a selection to reopen it here with the same reference and order.'}
      </p>
    {/each}
    <Pager
      page={page.offset / page.limit}
      count={Math.ceil(page.total / page.limit)}
      change={(p) => (ui.savedOffset = p * (page?.limit || 30))}
    />
  {/if}
</section>

<style>
  .saved-item {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    border-top: 1px solid var(--border);
    padding-block: 10px 0;
  }
  .pick {
    flex: 1 1 270px;
    border-radius: 17px;
    text-align: left;
    padding: 13px;
    background: transparent;
    overflow-wrap: anywhere;
  }
  .pick:hover,
  .pick[aria-pressed='true'] {
    background: var(--tint);
  }
  .pick strong {
    font-size: 18px;
  }
  .pick small {
    line-height: 1.45;
  }
  .actions {
    margin-left: auto;
  }
  select {
    width: auto;
    max-width: 100%;
  }
  @media (max-width: 540px) {
    .pick .badge {
      display: none;
    }
    .pick {
      padding-inline: 6px;
    }
  }
</style>
