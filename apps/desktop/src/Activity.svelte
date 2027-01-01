<script lang="ts">
  import { LoaderCircle, CircleCheck, CircleAlert, Square, ArrowRight } from '@lucide/svelte'
  import { ui, byTag, openDialog, go, bytes, number } from './store.svelte'
  import { showLatest } from './runtime'
  import Origami from './Origami.svelte'
  let run = $derived(ui.lastKind === 'run' ? ui.activity.run : null)
  let download = $derived(ui.lastKind === 'download' ? ui.activity.download : null)
  let active = $derived(!!ui.jobs)
  let status = $derived(run?.status || download?.state)
  let stopping = $derived(run?.cancel_requested || download?.cancel_requested)
  let problem = $derived(run?.error || download?.error)
  let model = $derived(byTag(download?.model || run?.model || ui.lastModel))
</script>

<section class="card stack activity">
  <div class="split">
    <div class="row heading">
      <Origami art={model?.art || 0} size={78} />
      <div class="group tight">
        <span class="small">
          {model?.name || run?.model || download?.model || ui.lastModel || 'Local AI'}
        </span>
        <h2>{run ? run.label || 'Benchmark' : download ? 'Model download' : 'Checking progress'}</h2>
      </div>
    </div>
  </div>
  <div class="group progress">
    <div class="split">
      <div role="status" class="row">
        {#if active || !status}<LoaderCircle
            class="spin"
            size={21}
          />{:else if status === 'complete'}<CircleCheck class="good" size={21} />{:else}<CircleAlert
            size={21}
          />{/if}
        <strong>
          {active
            ? stopping
              ? 'Stopping…'
              : download?.stage || 'Benchmark running'
            : download?.stage ||
              (
                {
                  complete: 'Benchmark completed',
                  cancelled: 'Benchmark cancelled',
                  failed: 'Benchmark stopped',
                  interrupted: 'Benchmark interrupted'
                } as Record<string, string>
              )[status || ''] ||
              'Checking local history…'}
        </strong>
      </div>
      {#if run}<span class="small">{number(run.saved)} of {number(run.total)} trials saved</span>
      {:else if download}<span class="small">
          {bytes(download.completed)} of {bytes(download.total)}
        </span>{/if}
    </div>
    {#if run}<progress aria-label="Saved trials" max={run.total} value={run.saved}></progress>
    {:else if download}<progress
        aria-label="Transferred bytes"
        max={download.total}
        value={download.completed}
      ></progress>{/if}
    {#if run}
      <dl class="observations">
        <div>
          <dt>Measured requests completed</dt>
          <dd>{number(run.completed)} of {number(run.planned)}</dd>
        </div>
        <div>
          <dt>Answers with a normal stop</dt>
          <dd>{number(run.answers.complete)}</dd>
        </div>
        <div>
          <dt>Output limit reached</dt>
          <dd>{number(run.answers.truncated)}</dd>
        </div>
        <div>
          <dt>Thinking only</dt>
          <dd>{number(run.answers.thinking_only)}</dd>
        </div>
      </dl>
      <p class="small">
        The progress bar includes warm-ups and unloaded trials. The counts below it cover measured requests
        only. Thinking can reach the limit without producing an answer. Final scores depend on the completed
        run and its answer key.
      </p>
    {:else if download}<p class="small">
        Only observed transfer bytes are shown. Ollama may reuse existing layers. The final model digest
        must match the approved variant.
      </p>{/if}
  </div>
  {#if problem}<p class="callout warn" role="alert">{problem}</p>{/if}
  {#if active}
    <p>
      {ui.jobs?.owned
        ? 'You can keep using Meridian while this runs. Progress stays available at the top of each screen.'
        : 'Another session owns this operation. Use that session to stop it.'}
    </p>
    <div class="actions">
      <button class="secondary" onclick={() => go('home')}>Overview</button>
      {#if ui.jobs?.owned}<button
          class="danger"
          disabled={!!stopping || ui.working}
          onclick={() => openDialog('cancel')}
        >
          <Square size={15} />{download ? 'Stop download' : 'Stop benchmark'}
        </button>{/if}
    </div>
  {:else if status}
    <div class="actions">
      {#if run}<button class="secondary" onclick={() => go('lab', false, true)}>Back to Lab</button>{/if}
      <button class="primary" onclick={showLatest}>
        {run ? 'Open results' : 'Model Library'}<ArrowRight size={18} />
      </button>
    </div>
  {/if}
</section>

<style>
  .activity {
    max-width: 960px;
    margin-inline: auto;
    min-height: 330px;
  }
  .heading {
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .progress {
    padding: 22px;
    background: var(--well);
    border-radius: 20px;
  }
  progress {
    display: block;
    width: 100%;
    height: 13px;
  }
  .observations {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(150px, 100%), 1fr));
    gap: 16px;
    margin: 8px 0;
  }
  .observations div {
    display: flex;
    flex-direction: column-reverse;
    justify-content: flex-end;
    gap: 4px;
  }
  .observations dt {
    font-size: 0.92rem;
    color: var(--muted);
    line-height: 1.4;
  }
  .observations dd {
    text-align: left;
    margin: 0;
    font-size: 1.55rem;
    font-weight: 580;
    font-variant-numeric: tabular-nums;
  }
  .actions {
    margin-top: auto;
  }
</style>
