<script lang="ts">
  import { untrack } from 'svelte'
  import { Trash2, FileDown, Bookmark, Check } from '@lucide/svelte'
  import { ui, report } from './store.svelte'
  import { confirmDelete, dismissEdit, saveName } from './history'

  let title = $state(untrack(() => (ui.modal === 'rename' ? ui.edit?.title || '' : '')))
  let includeLinked = $state(false)
  let saving = $derived(ui.modal === 'saveComparison')
  let pending = $derived(ui.deletion)
</script>

{#if pending && ui.modal === 'delete'}
  <div class="pad group tight">
    <strong>{pending.title}</strong>
    <small>{pending.kind === 'run' ? 'Run' : 'Comparison'} · {pending.id.slice(0, 8)}</small>
  </div>
  {#if pending.kind === 'run'}
    <p>
      This permanently removes the run and its saved measurements from this device. Existing exports and
      independent backups may still contain this information.
    </p>
    <button
      class="link"
      disabled={ui.working}
      onclick={() => {
        if (!pending) return
        const id = pending.id
        dismissEdit()
        report({ kind: 'run', id })
      }}
    >
      <FileDown size={17} />Export this run first
    </button>
    {#if pending.linked.length}
      <div class="callout warn group">
        <strong>These comparisons will also be deleted</strong>
        <ul>
          {#each pending.linked as item}
            <li>
              {item.title} <small>· {item.id.slice(0, 8)}</small>
              {#if item.problem}
                <p>{item.problem}</p>
              {:else}
                <button
                  class="link"
                  aria-label={'Export ' + item.title}
                  disabled={ui.working}
                  onclick={() => {
                    dismissEdit()
                    report({ kind: 'comparison', ids: [...item.ids], method: item.method })
                  }}
                >
                  <FileDown size={16} />Export
                </button>
              {/if}
            </li>
          {/each}
        </ul>
        <label class="check">
          <input type="checkbox" bind:checked={includeLinked} disabled={ui.working} />
          <span>
            Also delete the {pending.linked.length === 1
              ? 'linked comparison'
              : pending.linked.length + ' linked comparisons'}. Keep all other runs.
          </span>
        </label>
      </div>
    {/if}
  {:else}
    <p>
      Only this named comparison will be deleted. All {pending.ids.length} source runs and any separate exports
      will remain available.
    </p>
  {/if}
  <div class="actions">
    <button class="secondary" disabled={ui.working} onclick={dismissEdit}>Cancel</button>
    <button
      class="danger"
      disabled={ui.working || (!!pending.linked.length && !includeLinked)}
      onclick={() => confirmDelete(includeLinked)}
    >
      <Trash2 size={17} />{pending.linked.length
        ? 'Delete run and comparisons'
        : pending.kind === 'run'
          ? 'Delete run'
          : 'Delete comparison'}
    </button>
  </div>
{:else}
  <form
    class="stack"
    onsubmit={(e) => {
      e.preventDefault()
      if (title.trim()) void saveName(title.trim())
    }}
  >
    <label>
      {saving || ui.edit?.kind === 'comparison' ? 'Comparison name' : 'Run name'}
      <input
        data-initial
        type="text"
        bind:value={title}
        autocomplete="off"
        disabled={ui.working}
        maxlength="80"
        required
      />
    </label>
    {#if saving && ui.comparison}
      <p>
        Keep these {ui.comparison.runs.length} runs in the current order with the first as the reference. Meridian
        will remember the comparison method.
      </p>
    {/if}
    <p class="small">
      Choose a name you will recognise later. It stays in local history and is excluded from redacted
      reports.
    </p>
    <div class="actions">
      <button type="button" class="secondary" disabled={ui.working} onclick={dismissEdit}>Cancel</button>
      <button type="submit" class="primary" disabled={ui.working || !title.trim()}>
        {#if saving}<Bookmark size={17} />Save comparison{:else}<Check size={17} />Save name{/if}
      </button>
    </div>
  </form>
{/if}

<style>
  .callout.warn {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .callout.warn label {
    padding-top: 10px;
    border-top: 1px solid var(--border);
  }
  .callout.warn li small {
    color: inherit;
  }
  strong,
  li {
    overflow-wrap: anywhere;
  }
  ul {
    padding-inline-start: 20px;
    margin: 0;
  }
  li + li {
    margin-top: 8px;
  }
  .actions {
    flex-wrap: wrap;
  }
</style>
