<script lang="ts">
  import { onMount } from 'svelte'
  import { RefreshCw } from '@lucide/svelte'
  import { ui, when } from './store.svelte'
  import { checkInventory, refresh } from './runtime'

  onMount(checkInventory)
</script>

<svelte:window onfocus={checkInventory} />

{#if ui.online}
  <div class="split">
    <small role="status">
      {#if ui.checkingModels}
        Checking installed models…
      {:else if ui.device}
        <span>Models checked {when(ui.device.observed_at)}</span>
        {#if ui.readingsStale}<strong>Refresh to check model availability and fit.</strong>{/if}
        {#if ui.modelChanges}<strong>{ui.modelChanges}</strong>{/if}
      {/if}
    </small>
    <button
      class="link"
      aria-label="Refresh inventory"
      disabled={ui.checkingModels || ui.working || !!ui.jobs}
      onclick={refresh}
    >
      <RefreshCw size={16} class={ui.checkingModels ? 'spin' : ''} />Refresh
    </button>
  </div>
{:else if ui.fault}
  <p class="callout warn" role="status">
    Meridian couldn’t verify the installed models. Reconnect to check again.
  </p>
{/if}

<style>
  small {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 14px;
  }
</style>
