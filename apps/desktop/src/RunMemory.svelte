<script lang="ts">
  import { bytes, number } from './store.svelte'
  import type { Result } from './contracts'

  let {
    memory,
    load,
    completed
  }: { memory: Result['memory']; load: Result['host_load']; completed: number } = $props()
  const notices = {
    off: 'Runtime recording was off. To check a new run, enable Record a runtime snapshot in Advanced settings.',
    unavailable: 'Ollama could not return a snapshot. Check the local service before a new run.',
    unmatched: 'Ollama did not return one matching model and digest. The model may already have unloaded.',
    not_recorded: 'This run has no saved runtime snapshot. A stopped run can end before the check.',
    unverified:
      'The source or model identity could not be verified. No memory amounts are attributed to this model.',
    incomplete: 'Some amounts were missing or inconsistent. Unavailable values are unknown.',
    recorded: ''
  }
  const timestamp = (value: string | null) =>
    value && Number.isFinite(Date.parse(value))
      ? new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'medium' })
      : 'Time unavailable'
  let hasSnapshot = $derived(memory.state === 'recorded' || memory.state === 'incomplete')
</script>

<details>
  <summary>Memory readings for this run</summary>
  <div class="group">
    <div class="readings">
      <div class="pad group tight">
        <h3>Before testing</h3>
        <small>System memory · {timestamp(memory.preflight_at)}</small>
        <dl>
          <dt>Available RAM</dt>
          <dd>{bytes(memory.available_bytes)}</dd>
        </dl>
        <p class="small">
          {memory.available_bytes == null
            ? 'The saved run has no reliable reading of available system memory.'
            : 'This is the memory available to the whole system at the start.'}
        </p>
      </div>
      <div class="pad group tight">
        <h3>After the trials</h3>
        {#if hasSnapshot}
          <small>Ollama · {timestamp(memory.runtime_at)}</small>
          <dl>
            <dt>Model in memory</dt>
            <dd>{bytes(memory.resident_bytes)}</dd>
            <dt>Reported VRAM</dt>
            <dd>{bytes(memory.vram_bytes)}</dd>
          </dl>
        {/if}
        {#if notices[memory.state]}<p class="small">{notices[memory.state]}</p>{/if}
      </div>
    </div>
    {#if hasSnapshot}
      <p class="copy">
        Ollama reports one snapshot. VRAM can be part of the model total. Do not add these amounts. A
        snapshot cannot show peak usage, GPU activity during the trials or power consumption.
      </p>
    {/if}
    {#if load}
      <h3>System load during measured requests</h3>
      <dl>
        <dt>Median CPU use</dt>
        <dd>
          {load.median_busy == null ? 'Unavailable' : number(load.median_busy) + '%'} · {load.cpu_intervals} /
          {completed}
        </dd>
        <dt>Lowest available RAM observed</dt>
        <dd>{bytes(load.lowest_available)} · {load.ram_samples} / {completed}</dd>
      </dl>
      <p class="small">
        The counts show usable readings out of completed measured requests. Each CPU interval spans one
        call. Meridian checks available RAM just after the call. System counters include other apps and may
        miss short peaks. They cannot isolate Ollama or measure GPU activity.
      </p>
    {/if}
    <p class="small">Memory amounts and observation times stay out of shared reports.</p>
  </div>
</details>

<style>
  .readings {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(290px, 100%), 1fr));
    gap: 12px;
  }
  .readings > div {
    justify-content: flex-start;
  }
  dl {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 6px 12px;
    margin-block: 4px;
  }
  dd {
    color: var(--violet);
    font-weight: 600;
  }
</style>
