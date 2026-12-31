<script lang="ts">
  import { ui, toast } from './store.svelte'
  import { message } from './bridge'
  import { readPrompts, validatePrompts } from './prompts'
  import { selectMode, workload } from './models'
  import { Plus, Trash2 } from '@lucide/svelte'
  import Pager from './Pager.svelte'
  const lab = ui.lab
  let prompts = $derived(lab.mode === 'custom' ? lab.custom : workload()?.prompts || [])
  const pageSize = 6
  let page = $derived(Math.min(lab.promptPage, Math.max(0, Math.ceil(prompts.length / pageSize) - 1)))
  function append(rows: string[], source: 'copied' | 'import' | 'typed' = 'typed') {
    try {
      const combined = [...lab.custom, ...rows]
      validatePrompts(combined)
      lab.custom = combined
      lab.originals.push(...rows.map((text) => (source === 'copied' ? text : null)))
      lab.promptIssue = ''
      if (source === 'import') lab.preview = []
      selectMode('custom')
      lab.promptPage = Math.floor((combined.length - 1) / pageSize)
      toast(rows.length === 1 ? 'Prompt added.' : 'Prompts added to your custom test.')
      return true
    } catch (e) {
      lab.promptIssue = message(e)
      return false
    }
  }
  async function choose(file?: File) {
    if (!file || lab.reading || lab.preview.length) return
    lab.promptIssue = ''
    lab.reading = true
    try {
      lab.preview = await readPrompts(file)
    } catch (e) {
      lab.promptIssue = message(e)
    } finally {
      lab.reading = false
    }
  }
  function remove(index: number) {
    const [text] = lab.custom.splice(index, 1)
    const [original] = lab.originals.splice(index, 1)
    lab.removed = { index, text, original }
    lab.promptPage = Math.min(page, Math.max(0, Math.ceil(lab.custom.length / pageSize) - 1))
    lab.promptIssue = ''
  }
  function undo() {
    const item = lab.removed
    if (!item || lab.custom.length >= 100) return
    lab.custom.splice(item.index, 0, item.text)
    lab.originals.splice(item.index, 0, item.original)
    lab.promptPage = Math.floor(item.index / pageSize)
    lab.removed = null
    lab.promptIssue = ''
  }
</script>

<div class="group">
  {#if lab.mode === 'custom'}
    <p class="small">
      Custom text stays in this draft until you run it. Only add text you can share with your local runtime.
    </p>
    <label>
      New prompt<textarea
        spellcheck="false"
        rows="4"
        bind:value={lab.draft}
        placeholder="Write one prompt here…"></textarea>
    </label>
    <div class="split">
      <span class="small">{lab.custom.length} of 100 prompts</span><button
        class="secondary"
        disabled={!lab.draft.trim() || lab.custom.length >= 100}
        onclick={() => {
          if (append([lab.draft])) lab.draft = ''
        }}
      >
        <Plus size={16} />Add prompt
      </button>
    </div>
    <label>
      Import prompt list<input
        type="file"
        accept=".json,application/json"
        disabled={lab.reading || lab.preview.length > 0}
        onchange={(e) => {
          void choose(e.currentTarget.files?.[0])
          e.currentTarget.value = ''
        }}
      /><small>UTF-8 JSON array of strings, up to 1 MiB. Review before adding.</small>
    </label>
    {#if lab.reading}<p role="status">Reading prompt list…</p>{/if}
    {#if lab.preview.length}
      <div class="pad group">
        <strong>Review {lab.preview.length} imported prompts</strong>
        <ol>
          {#each lab.preview as row}<li>{row}</li>{/each}
        </ol>
        <div class="actions">
          <button
            class="quiet"
            onclick={() => {
              lab.preview = []
              lab.promptIssue = ''
            }}
          >
            Discard
          </button><button class="secondary" onclick={() => append(lab.preview, 'import')}>
            Add to draft
          </button>
        </div>
      </div>
    {/if}
    {#if lab.removed}
      <div class="split pad">
        <span role="status">Removed prompt {lab.removed.index + 1}.</span>
        <button class="link" disabled={lab.custom.length >= 100} onclick={undo}>Undo removal</button>
        <button class="link" onclick={() => (lab.removed = null)}>Forget removed text</button>
      </div>
    {/if}
  {/if}
  {#if lab.promptIssue}<p role="alert" class="callout error">{lab.promptIssue}</p>{/if}
  {#each prompts.slice(page * pageSize, (page + 1) * pageSize) as text, i}
    {const n = $derived(page * pageSize + i)}
    <div class="pad group">
      <div class="split">
        <strong>Prompt {n + 1}</strong>
        {#if lab.mode === 'custom'}<button
            class="icon"
            aria-label={'Remove prompt ' + (n + 1)}
            onclick={() => remove(n)}
          >
            <Trash2 size={17} />
          </button>
        {:else}<button class="link" onclick={() => append([text], 'copied')}>Copy to custom</button>{/if}
      </div>
      {#if lab.mode === 'custom'}<textarea
          rows="3"
          spellcheck="false"
          aria-label={'Prompt ' + (n + 1)}
          bind:value={lab.custom[n]}></textarea>
        {#if lab.originals[n] != null && lab.originals[n] !== text}
          <details>
            <summary>Original prompt {n + 1}</summary>
            <p>{lab.originals[n]}</p>
            <button class="link" onclick={() => (lab.custom[n] = lab.originals[n]!)}>
              Restore original
            </button>
          </details>
        {/if}
      {:else}<p>{text}</p>{/if}
    </div>
  {/each}
  <Pager {page} count={Math.ceil(prompts.length / pageSize)} change={(p) => (lab.promptPage = p)} />
</div>

<style>
  ol {
    max-height: 215px;
    overflow: auto;
  }
  p,
  li {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
</style>
