<script lang="ts">
  import { bytes, number, when } from './store.svelte'
  import type { Review } from './contracts'
  let { review }: { review: Review } = $props()
</script>

<details>
  <summary>Variant and memory history</summary>
  <div class="group">
    <dl class="facts">
      <dt>Ollama weight format</dt>
      <dd>{review.quant || 'Unconfirmed'}</dd>
      <dt>Reported context limit</dt>
      <dd>
        {review.capabilities.max_context
          ? number(review.capabilities.max_context) + ' tokens'
          : 'Unavailable'}
      </dd>
      <dt>Available RAM at review</dt>
      <dd>{bytes(review.available_ram)}</dd>
    </dl>
    {#if review.allocations.length}
      <h3>Earlier runs on this profile</h3>
      <p class="small">
        Up to three nearby context sizes from the last 100 completed runs. Each shows the latest matching
        snapshot for the same tag, digest, format and Ollama version. Requested and reported context had to
        agree.
      </p>
      {#each review.allocations as reading}
        <div class="pad group tight">
          <strong>
            {number(reading.context)} tokens{reading.context === review.settings.context_length
              ? ' · Same context'
              : ''}
          </strong>
          <p>{bytes(reading.resident)} in memory · {bytes(reading.graphics)} reported VRAM</p>
          <small>{when(reading.observed_at)}</small>
        </div>
      {/each}
      <p class="small">
        VRAM can be included in the total. Device load and placement can change. These readings cannot
        predict peak usage or guarantee a fit.
      </p>
    {:else}
      <p class="small">
        {review.quant
          ? 'No matching snapshot among the last 100 completed runs.'
          : 'Ollama did not confirm the format, so previous readings are withheld.'} Recording a runtime snapshot
        on a completed run can help check future plans.
      </p>
    {/if}
  </div>
</details>
