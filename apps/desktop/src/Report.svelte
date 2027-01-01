<script lang="ts">
  import { Check, FileCode2, FileDown, FileText, LoaderCircle, ShieldCheck, Table2 } from '@lucide/svelte'
  import type { Format, Preview, ReportSource } from './contracts'
  import { message, previewReport, saveReport } from './bridge'
  import { ui, bytes, toast, lesson } from './store.svelte'

  let { source }: { source: ReportSource } = $props()
  let preview = $state.raw<Preview | null>(null)
  let error = $state('')
  let revision = $state(0)
  let saving = $state(false)
  let raw = $state(false)
  let format = $derived(ui.reportMode)
  let comparison = $derived(source.kind === 'comparison')
  const formats = [
    { key: 'html', label: 'HTML', icon: FileText, hint: 'Offline reading and printing' },
    { key: 'json', label: 'JSON', icon: FileCode2, hint: 'Structured evidence' },
    { key: 'csv', label: 'CSV', icon: Table2, hint: 'Spreadsheet analysis' }
  ] as const

  $effect(() => {
    const selection = $state.snapshot(source)
    const type: Format = format
    // A failed save can be retried with a fresh preview of the same selection.
    void revision
    let current = true
    preview = null
    error = ''
    raw = false
    previewReport(selection, type).then(
      (document) => {
        if (current) preview = document
      },
      (e) => {
        if (current) error = message(e)
      }
    )
    return () => {
      current = false
    }
  })

  async function save() {
    if (!preview || saving) return
    saving = true
    error = ''
    try {
      const written = await saveReport($state.snapshot(source), format, preview.digest)
      toast(written ? 'Redacted report saved.' : 'Save cancelled. No file was written.')
    } catch (e) {
      error = message(e)
    } finally {
      saving = false
    }
  }
</script>

<section class="card stack export">
  <div class="row">
    <span class="badge"><ShieldCheck size={23} /></span>
    <div class="group tight">
      <h2>
        {source.kind === 'comparison'
          ? 'Share a comparison of ' + source.ids.length + ' runs'
          : 'Share a benchmark run'}
      </h2>
      <p class="copy">
        {#if comparison}The first run is the reference. This copy uses numbered slots and hides all model
          names.
        {:else}Only reviewed public models with a matching digest may be named.{/if}
        Local titles, run IDs, device identifiers, prompts and answers stay private.
      </p>
    </div>
  </div>
  <div class="split">
    <p class="small">
      Check the preview before sharing. Timing and settings can still identify a distinctive run.
    </p>
    <button class="link" disabled={saving} onclick={() => lesson(11, 'format-' + format)}>
      Privacy and sharing
    </button>
  </div>
  <div class="formats" role="group" aria-label="Report format">
    {#each formats as option}
      <button
        class="row"
        data-format={option.key}
        data-focus={'format-' + option.key}
        aria-pressed={format === option.key}
        disabled={saving}
        onclick={() => (ui.reportMode = option.key)}
      >
        <option.icon size={22} />
        <span class="group tight"><strong>{option.label}</strong><small>{option.hint}</small></span>
        {#if format === option.key}<Check size={18} />{/if}
      </button>
    {/each}
  </div>
  <div class="group">
    <div class="split">
      <div class="wrap">
        <h3>File preview</h3>
        {#if preview}<small>{bytes(new TextEncoder().encode(preview.content).length)}</small>{/if}
        {#if format === 'html' && preview}
          <button class="link" onclick={() => (raw = !raw)}>{raw ? 'Show document' : 'View source'}</button>
        {/if}
      </div>
      <button class="primary" disabled={!preview || saving} onclick={save}>
        {#if saving}<LoaderCircle class="spin" size={17} />{:else}<FileDown size={17} />{/if}
        Save {format.toUpperCase()}
      </button>
    </div>
    {#if error}
      <div class="callout error" role="alert">
        {error} <button class="link" onclick={() => revision++}>Refresh preview</button>
      </div>
    {/if}
    {#if preview}
      {#if format === 'html' && !raw}
        <iframe title="HTML report preview" sandbox="" referrerpolicy="no-referrer" srcdoc={preview.content}
        ></iframe>
      {:else}
        <!-- svelte-ignore a11y_no_noninteractive_tabindex (Scrollable evidence needs keyboard access.) -->
        <pre
          class="report-text"
          role="region"
          aria-label={format.toUpperCase() + ' file contents'}
          tabindex="0">{preview.content}</pre>
      {/if}
    {:else if !error}
      <p class="row" role="status">
        <LoaderCircle class="spin" size={18} />Preparing the redacted preview…
      </p>
    {/if}
    <p class="small">
      {#if format === 'html'}Open the saved HTML in a browser to print or choose Save as PDF.
      {:else if format === 'csv'}{comparison
          ? 'Each row describes a comparison with the first run.'
          : 'Each saved trial has one row. A run without trials has only column headings.'}
      {:else}This redacted document is for analysis. It cannot restore local history.{/if}
      Choose a new filename. Existing files are kept.
    </p>
  </div>
</section>

<style>
  .export {
    background: radial-gradient(ellipse at 98% -26%, var(--tint), transparent 60%), var(--paper);
  }
  .formats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(204px, 100%), 1fr));
    gap: 12px;
  }
  .formats button {
    background: var(--paper);
    text-align: left;
    padding: 16px;
    border-radius: 18px;
    border: 1px solid var(--edge);
  }
  .formats button:hover {
    border-color: var(--outline);
  }
  .formats button[aria-pressed='true'] {
    background: var(--tint);
    color: var(--violet);
    border-color: var(--violet);
    box-shadow: inset 0 0 0 1px var(--violet);
  }
  .formats span {
    flex: 1;
  }
  iframe,
  pre {
    width: 100%;
    min-width: 0;
    height: clamp(320px, 58vh, 760px);
    border-radius: 16px;
    border: 1px solid var(--edge);
  }
  iframe:focus-visible {
    outline: 3px solid var(--focus);
    outline-offset: 3px;
  }
  pre {
    white-space: pre;
  }
  @media (max-width: 620px) {
    .formats {
      grid-template-columns: repeat(3, 1fr);
      gap: 6px;
    }
    .formats button {
      flex-direction: column;
      padding: 10px 4px;
      gap: 6px;
    }
    .formats button small,
    .formats button :global(svg:last-child) {
      display: none;
    }
  }
</style>
