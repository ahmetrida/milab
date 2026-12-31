<script lang="ts">
  import { LoaderCircle, CircleCheck, CircleAlert, Square, ArrowRight } from '@lucide/svelte'
  import { ui, byTag, openDialog, go, bytes, number } from './store.svelte'
  import { showLatest } from './runtime'
  import Origami from './Origami.svelte'
  import TransferStatus from './TransferStatus.svelte'
  let run = $derived(ui.lastKind === 'run' && ui.activity.run?.id === ui.lastJob ? ui.activity.run : null)
  let download = $derived(
    ui.lastKind === 'download' && ui.activity.download?.id === ui.lastJob ? ui.activity.download : null
  )
  let active = $derived(!!ui.jobs)
  let storagePending = $derived(run?.storage_pending)
  let status = $derived(run?.status || download?.state)
  let stopping = $derived(run?.cancel_requested || download?.cancel_requested)
  let quiet = $derived(run?.awaiting_update || download?.awaiting_update)
  let problem = $derived(run?.error || download?.error)
  let model = $derived(byTag(download?.model || run?.model || ui.lastModel))
</script>

{#if !status && !ui.checkingActivity}
  <section class="card group activity">
    <h2>Check the saved outcome</h2>
    <p>
      Meridian has no current progress for this operation. It may have finished while the window was
      disconnected. Nothing has been restarted.
    </p>
    <div>
      <button class="secondary" onclick={() => go(ui.lastKind === 'run' ? 'results' : 'library')}>
        {ui.lastKind === 'run' ? 'Benchmark Results' : 'Model Library'}
      </button>
    </div>
  </section>
{:else}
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
          {#if storagePending}<CircleAlert size={21} />{:else if active || !status}<LoaderCircle
              class="spin"
              size={21}
            />{:else if status === 'complete'}<CircleCheck class="good" size={21} />{:else}<CircleAlert
              size={21}
            />{/if}
          <strong>
            {storagePending
              ? 'Benchmark stopped · status not saved'
              : active
                ? quiet
                  ? 'Waiting for an update'
                  : stopping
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
            {bytes(download.completed)} observed · {bytes(download.total)} reviewed
          </span>{/if}
      </div>
      {#if run}<progress aria-label="Saved trials" max={run.total} value={run.saved}></progress>
      {:else if download}<progress
          aria-label="Observed layer bytes"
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
          The progress bar includes warm-ups and unloaded trials. The counts below it cover measured
          requests only. Thinking can reach the limit without producing an answer. Final scores depend on
          the completed run and its answer key.
        </p>
      {:else if download}
        {#if active && !stopping && !quiet && download.stage === 'Downloading Layers'}
          {#if download.completed >= download.total}
            <p class="copy">
              All reviewed bytes reported. Waiting for Ollama and the installed model check.
            </p>
          {:else if download.pace}
            <p class="copy">
              {bytes(download.pace.bytes_per_second)}/s of layer progress · about
              {download.pace.seconds_left < 60
                ? Math.ceil(download.pace.seconds_left / 5) * 5 + ' seconds'
                : Math.ceil(download.pace.seconds_left / 60) + ' min'} left before verification
            </p>
          {:else}
            <p class="small">Waiting for steady progress before estimating time.</p>
          {/if}
        {/if}
        <p class="small">
          Ollama can reuse stored layers. Reported progress may exceed the network transfer rate.
          Installation requires a matching model digest.
        </p>
        <details>
          <summary>Transfer details</summary>
          <dl>
            <dt>Model</dt>
            <dd>{download.model}</dd>
            <dt>Registry</dt>
            <dd>registry.ollama.ai</dd>
            <dt>Reported layer bytes</dt>
            <dd>{number(download.completed)} / {number(download.total)}</dd>
          </dl>
          <p class="small">
            Estimates exclude the final registry and installation checks. Stopping can leave layers in
            Ollama’s storage.
          </p>
        </details>
      {/if}
    </div>
    {#if problem && !storagePending}<p class="callout warn" role="alert">{problem}</p>{/if}
    {#if download && !active && status !== 'complete'}
      <TransferStatus transfer={download} />
    {/if}
    {#if active}
      {#if storagePending}
        <p>
          These counts include only the trials already saved. Check progress to retry saving the status.
        </p>
      {:else if quiet}
        <p class="callout warn">
          The last session has stopped reporting progress. Meridian checks for updates for up to 45 seconds
          after its last signal. {download
            ? 'Ollama may still be transferring layers.'
            : 'Saved trials are kept.'} Nothing will restart automatically.
        </p>
      {:else}<p>
          {ui.jobs?.owned
            ? 'You can keep using Meridian while this runs. Progress stays available at the top of each screen.'
            : 'This operation started in another session. Only that session can stop it. Meridian will check for updates here.'}
        </p>{/if}
      <div class="actions">
        <button class="secondary" onclick={() => go('home')}>Overview</button>
        {#if ui.jobs?.owned}<button
            class="danger"
            disabled={!!stopping || ui.working}
            onclick={() => openDialog('cancel')}
          >
            <Square size={15} />{download ? 'Stop waiting' : 'Stop benchmark'}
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
{/if}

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
