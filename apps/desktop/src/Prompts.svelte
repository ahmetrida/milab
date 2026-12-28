<script lang="ts">
  import { ui, toast } from './store.svelte'
  import { message } from './bridge'
  import { readPrompts, validatePrompts } from './prompts'
  import { selectMode, workload } from './models'
  import { Plus, Trash2 } from '@lucide/svelte'
  import Pager from './Pager.svelte'
  const lab = ui.lab
  let prompts = $derived(lab.mode === 'custom' ? lab.custom : workload()?.prompts || [])
  let issue = $state('')
  let preview = $state<string[]>([])
  const pageSize = 6
  let page = $derived(Math.min(lab.promptPage, Math.max(0, Math.ceil(prompts.length / pageSize) - 1)))
  function append(rows: string[]) {
    try {
      const combined = [...lab.custom, ...rows]
      validatePrompts(combined)
      lab.custom = combined
      issue = ''
      preview = []
      selectMode('custom')
      lab.promptPage = Math.floor((combined.length - 1) / pageSize)
      toast(rows.length === 1 ? 'Prompt added.' : 'Prompts added to your custom test.')
      return true
    } catch (e) {
      issue = message(e)
      return false
    }
  }
  async function choose(file?: File) {
    if (!file) return
    issue = ''
    preview = []
    try {
      preview = await readPrompts(file)
    } catch (e) {
      issue = message(e)
    }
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
        onchange={(e) => {
          void choose(e.currentTarget.files?.[0])
          e.currentTarget.value = ''
        }}
      /><small>UTF-8 JSON array of strings, up to 1 MiB. Review before adding.</small>
    </label>
    {#if preview.length}
      <div class="pad group">
        <strong>Review {preview.length} imported prompts</strong>
        <ol>
          {#each preview as row}<li>{row}</li>{/each}
        </ol>
        <div class="actions">
          <button class="quiet" onclick={() => (preview = [])}>Discard</button><button
            class="secondary"
            onclick={() => append(preview)}
          >
            Add to draft
          </button>
        </div>
      </div>
    {/if}
  {/if}
  {#if issue}<p role="alert" class="callout error">{issue}</p>{/if}
  {#each prompts.slice(page * pageSize, (page + 1) * pageSize) as text, i}
    {const n = $derived(page * pageSize + i)}
    <div class="pad group">
      <div class="split">
        <strong>Prompt {n + 1}</strong>
        {#if lab.mode === 'custom'}<button
            class="icon"
            aria-label={'Remove prompt ' + (n + 1)}
            onclick={() => lab.custom.splice(n, 1)}
          >
            <Trash2 size={17} />
          </button>
        {:else}<button class="link" onclick={() => append([text])}>Copy to custom</button>{/if}
      </div>
      {#if lab.mode === 'custom'}<textarea
          rows="3"
          spellcheck="false"
          aria-label={'Prompt ' + (n + 1)}
          bind:value={lab.custom[n]}></textarea>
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
