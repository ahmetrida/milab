<script lang="ts">
  import { ui, readDoc, primaryOS } from './store.svelte'
  import { call } from './bridge'
  import { preferenceKey } from './preferences'

  type Check = 'unavailable' | 'ready' | 'checking' | 'idle'
  let runs = $state<Check>('idle')
  let comparisons = $state<Check>('idle')
  let settings = $state<Check>('idle')
  let pending = $state(false)
  const status = { idle: 'Unchecked', ready: 'Readable', unavailable: 'Unavailable', checking: 'Checking…' }

  async function check() {
    if (pending || ui.jobs || !ui.ready) return
    pending = true
    runs = comparisons = 'checking'
    try {
      const saved = JSON.parse(localStorage.getItem(preferenceKey) ?? 'null')
      settings = saved && typeof saved === 'object' && !Array.isArray(saved) ? 'ready' : 'unavailable'
    } catch {
      settings = 'unavailable'
    }
    try {
      await call('history', { query: '', offset: 0 })
      runs = 'ready'
    } catch {
      runs = 'unavailable'
    }
    try {
      if (!ui.ready || ui.jobs) comparisons = 'idle'
      else {
        await call('comparisons', { query: '', offset: 0, order: 'newest' })
        comparisons = 'ready'
      }
    } catch {
      comparisons = 'unavailable'
    } finally {
      pending = false
    }
  }
</script>

<section class="card stack">
  <h2>Recovery and diagnostics</h2>
  <div class="group">
    <strong>Desktop 0.1.0 · {primaryOS()}</strong>
    <p>
      {!ui.ready
        ? 'Local worker unavailable. Reopen local history before checking saved records.'
        : ui.windowsValidation
          ? 'Windows test profile'
          : 'Local profile'}
    </p>
    {#if ui.ready}
      <p>
        Check that Meridian can read preferences and open the first page of each list. Opening history can
        mark expired runs as interrupted. This check cannot validate every trial or backup. Nothing is sent
        to Ollama or uploaded.
      </p>
      <dl class="facts" aria-live="polite">
        <dt>Preferences</dt>
        <dd>{ui.prefWriteFailed ? 'Changes unsaved' : status[settings]}</dd>
        <dt>Benchmark history</dt>
        <dd>{status[runs]}</dd>
        <dt>Saved comparisons</dt>
        <dd>{status[comparisons]}</dd>
      </dl>
      {#if [runs, comparisons, settings].includes('unavailable')}
        <p class="callout warn">
          A local check failed. Close other sessions and check storage access. Keep the original profile
          intact. Retry once access is restored.
        </p>
      {/if}
      {#if ui.jobs}<p>Wait for the active operation to finish before checking the profile.</p>{/if}
      <div>
        <button class="secondary" disabled={pending || !!ui.jobs} onclick={check}>
          Check local profile
        </button>
      </div>
    {/if}
  </div>
  <details>
    <summary>Recover interrupted work</summary>
    <p>
      Allow 45 seconds after the last worker update. Open Benchmark Results and check saved trials before
      starting another run. For a stopped download, refresh Model Library first. Ollama may still be
      finishing the transfer.
    </p>
  </details>
  <details>
    <summary>Back up before switching builds</summary>
    <p>
      Locate the data folder in Privacy and data. Close Meridian and other sessions, then copy the entire
      folder to protected storage. Include the database, companion files and saved comparisons. Reports
      cannot restore history. Webview preferences and Ollama models are stored separately.
    </p>
    <p>
      Keep the original and the backup separate. Check compatibility before opening older data. After
      switching, verify the saved runs and comparisons offline. If records are missing, close the app and
      keep both copies for recovery.
    </p>
  </details>
  <div><button class="link" onclick={() => readDoc('help')}>Help &amp; Support</button></div>
</section>
