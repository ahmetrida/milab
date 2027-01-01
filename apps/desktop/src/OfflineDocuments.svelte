<script lang="ts">
  import { documents } from './documents'
  import { readDoc } from './store.svelte'
  let { agreementsShown = false }: { agreementsShown?: boolean } = $props()
</script>

<section class="offline-docs" aria-labelledby="offline-heading">
  <h3 id="offline-heading">Read {agreementsShown ? 'other ' : ''}documents offline</h3>
  <div class="links">
    {#each Object.entries(documents) as [key, doc]}
      {#if !agreementsShown || !['terms', 'usage'].includes(key)}
        <button class="link left" data-notice={key} onclick={() => readDoc(key)}>{doc.title}</button>
      {/if}
    {/each}
  </div>
</section>

<style>
  .offline-docs button {
    min-height: 44px;
    width: 100%;
    justify-content: flex-start;
    white-space: normal;
    line-height: 1.4;
    text-align: left;
  }
  .links {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 195px), 1fr));
    gap: 2px 16px;
    margin-top: 8px;
  }
</style>
