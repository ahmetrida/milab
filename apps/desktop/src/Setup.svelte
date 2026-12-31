<script lang="ts">
  import { ArrowRight, Check, LoaderCircle, Plug, Power, ArrowUpRight } from '@lucide/svelte'
  import { ui, prefs, guide, readDoc, closeDialog, object } from './store.svelte'
  import { agreementVersion } from './preferences'
  import { connect, refresh, power, external } from './runtime'
  let accepted = $derived(prefs.accepted === agreementVersion)
</script>

{#if ui.modal === 'runtime'}
  <div class="row">
    <img width="78" src={object(11)} alt="" />
    <div class="group tight">
      <h3>Ollama {ui.version}</h3>
      <p>{ui.inventory.length} installed locally</p>
      <code>127.0.0.1:11434</code>
    </div>
  </div>
  <p class="copy">
    Stop disconnects Meridian from this service. Ollama stays available for other applications.
  </p>
  <div class="actions">
    <button class="secondary" onclick={refresh} disabled={ui.working || ui.checkingModels || !!ui.jobs}>
      Refresh inventory
    </button>
    <button class="primary" onclick={power} disabled={ui.working}><Power size={17} />Stop Meridian</button>
  </div>
{:else}
  <div class="row start">
    <img width="78" height="78" src={object(11)} alt="" />
    <div class="group tight">
      <h3>Use Ollama on this device</h3>
      <p class="copy">
        Start Ollama, then connect to find your installed models. Nothing is downloaded during this step.
      </p>
    </div>
  </div>
  {#if ui.fault}<div role="alert" class="callout error">{ui.fault}</div>{/if}
  {#if !accepted}
    <fieldset class="group checks" disabled={ui.connecting}>
      <legend class="sr">Review both documents before connecting</legend>
      <div>
        <input
          id="terms"
          type="checkbox"
          bind:checked={ui.setupTerms}
          aria-label="I agree to the General Terms and Conditions"
        />
        <span>
          <label for="terms">I agree to the </label><button class="link" onclick={() => readDoc('terms')}>
            General Terms and Conditions
          </button>.
        </span>
      </div>
      <div>
        <input
          id="usage"
          type="checkbox"
          bind:checked={ui.setupUse}
          aria-label="I agree to the Usage Conditions"
        />
        <span>
          <label for="usage">I agree to the </label><button class="link" onclick={() => readDoc('usage')}>
            Usage Conditions
          </button>.
        </span>
      </div>
    </fieldset>
  {/if}
  <div class="actions">
    <button class="quiet" disabled={ui.connecting} onclick={() => closeDialog(true)}>Not now</button>
    <button
      class="primary"
      disabled={ui.connecting || (!accepted && !(ui.setupTerms && ui.setupUse))}
      onclick={connect}
    >
      {#if ui.connecting}<LoaderCircle size={18} class="spin" />Connecting…
      {:else}<Plug size={18} />{ui.fault ? 'Retry connection' : 'Connect Ollama'}<ArrowRight
          size={17}
        />{/if}
    </button>
  </div>
  <div class="group topline">
    <div class="split">
      <button class="link" data-focus="setup-guide" disabled={ui.connecting} onclick={() => guide(0)}>
        Ollama setup guide
      </button>
      <button class="link" onclick={() => external({ site: 'ollama' })}>
        Official download<ArrowUpRight size={17} />
      </button>
    </div>
    <div class="wrap small">
      <button class="link" onclick={() => readDoc('privacy')}>Privacy</button><button
        class="link"
        onclick={() => readDoc('security')}
      >
        Safety
      </button><button class="link" onclick={() => readDoc('third')}>Licences</button><button
        class="link"
        onclick={() => readDoc('help')}
      >
        Support
      </button>
    </div>
  </div>
{/if}

<style>
  .checks {
    border: 0;
    padding: 0;
    margin: 0;
  }
  .checks div {
    display: flex;
    align-items: baseline;
    gap: 3px;
  }
  .checks label {
    display: inline;
    font-size: inherit;
    color: var(--copy);
    cursor: pointer;
  }
  .checks button {
    display: inline;
    text-align: left;
    font-size: inherit;
  }
</style>
