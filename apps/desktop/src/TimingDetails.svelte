<script lang="ts">
  import { phaseSummary } from './phaseSummary'
  import type { Result } from './contracts'
  import { elapsed } from './format'
  import { number } from './store.svelte'
  let { result }: { result: Result } = $props()
  let phases = $derived(phaseSummary(result.samples))
</script>

{#if result.model_identity !== 'changed' && phases.length}
  <details>
    <summary>Where the time went</summary>
    <div class="group">
      <p class="small">
        Each median uses the available timings from completed calls in that group. Coverage shows how many
        saved attempts supplied a usable timing. A dash means none did.
      </p>
      <table>
        <thead><tr><th>Group and measurement</th><th>Median</th><th>Coverage</th></tr></thead>
        <tbody>
          {#each phases as row}
            <tr>
              <th scope="row">{row.name}</th><td>{elapsed(row.median)}</td><td>
                {row.count} / {row.attempts}
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
      <p class="small">
        Loading, input and generation come from Ollama. The first output and first visible answer are timed
        here from the start of each request. These clocks overlap. Adding them would double count time.
      </p>
      {#if result.elapsed_iqr_seconds != null}
        <p class="small">
          The middle half of measured elapsed times spans {number(result.elapsed_iqr_seconds * 1000, 2)} ms. This
          spread needs at least five timings.
        </p>
      {/if}
    </div>
  </details>
{/if}

<style>
  table {
    width: 100%;
    table-layout: fixed;
  }
  th,
  td {
    min-width: 0;
    white-space: normal;
    overflow-wrap: anywhere;
    padding: 9px 5px;
    vertical-align: top;
    font-variant-numeric: tabular-nums;
  }
  th:first-child {
    width: 49%;
  }
  th:nth-child(2),
  th:nth-child(3),
  td {
    text-align: right;
  }
</style>
