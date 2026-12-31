<script lang="ts">
  import { byTag, ui } from './store.svelte'
  import { transferEvidence } from './inventory'
  import type { Transfer } from './contracts'

  let { transfer }: { transfer: Transfer } = $props()
  let evidence = $derived(
    ui.online && ui.readingsStale
      ? { label: 'Installation needs a fresh check.', detail: 'Refresh the Model Library before retrying.' }
      : transferEvidence(byTag(transfer.model), ui.online, ui.checkingModels || ui.checkingActivity)
  )
</script>

<p class="copy" role="status">
  <strong>{evidence.label}</strong>
  {evidence.detail}
</p>
