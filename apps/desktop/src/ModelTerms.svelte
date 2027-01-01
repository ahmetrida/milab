<script lang="ts">
  import { modelTerms } from './modelTerms'
  import type { Model } from './contracts'
  let { model }: { model: Model } = $props()
  const terms = $derived(modelTerms(model))
</script>

{#if terms}
  <details>
    <summary>{terms.title} · Read offline</summary>
    <div class="group">
      <small>
        The licence file for {model.tag} comes from the listed Ollama manifest. Check any linked policies and
        later changes at the source before deciding.
      </small>
      <small>Licence file SHA-256</small><code>{terms.digest}</code>
      <!-- svelte-ignore a11y_no_noninteractive_tabindex (Allow keyboard scrolling of the licence.) -->
      <pre tabindex="0" role="region" aria-label={terms.title}>{terms.text}</pre>
    </div>
  </details>
{/if}

<style>
  details {
    min-width: 0;
  }
  pre {
    max-height: 16rem;
    max-width: 100%;
    white-space: pre-wrap;
    overflow: auto;
    overflow-wrap: anywhere;
    padding: 14px;
    line-height: 1.6;
    font-size: 13px;
    border-radius: 14px;
    background: var(--well);
  }
</style>
