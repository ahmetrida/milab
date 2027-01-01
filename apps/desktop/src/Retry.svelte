<script lang="ts">
  import { ArrowRight } from '@lucide/svelte'
  import type { Result } from './contracts'
  import { ui, tasks, levels, byTag, go, number } from './store.svelte'
  import { retryPlan } from './retry'
  import { selectMode } from './models'

  let { result }: { result: Result } = $props()
  let plan = $derived(retryPlan(result, tasks, levels))
  let local = $derived(byTag(result.model))
  let sameModel = $derived(
    !!plan?.digest && (!ui.online || (local?.local && !local.problem && local.digest === plan.digest))
  )
  let raiseLimit = $state(false)

  function prepare() {
    if (!plan || ui.jobs || ui.working) return
    const { workload, settings, digest, larger } = plan
    const lab = ui.lab
    lab.params = { ...settings, output_tokens: raiseLimit && larger ? larger : settings.output_tokens }
    lab.changed = true
    if (workload.mode === 'task') {
      lab.task = workload.task
      lab.level = workload.level
    }
    selectMode(workload.mode)
    lab.advanced = true
    lab.requireSelection = !sameModel
    lab.model = sameModel ? result.model : ''
    lab.digest = sameModel ? digest : ''
    lab.info = sameModel
      ? 'Check these settings before starting a separate run.'
      : 'Choose a local model. The previous variant could not be verified.'
    go('lab')
  }
</script>

<details class="retry">
  <summary>Prepare another run</summary>
  <div class="group">
    {#if plan}
      <p>
        Copy {result.label} into Benchmark Lab with {plan.settings.repeats} measured {plan.settings
          .repeats === 1
          ? 'repeat'
          : 'repeats'} per prompt and a {number(plan.settings.output_tokens)}-token limit. This replaces Lab
        settings and keeps your custom drafts. The saved run stays unchanged.
      </p>
      {#if result.answers.truncated}
        {#if plan.larger}
          <label class="check">
            <input type="checkbox" bind:checked={raiseLimit} />
            <span class="group tight">
              Try a {number(plan.larger)}-token limit
              <small>
                A longer answer or more thinking may take extra time and memory. A higher limit cannot
                guarantee a final answer.
              </small>
            </span>
          </label>
        {:else}
          <p>
            There is no room to raise the limit with this context and the app’s current maximum. Consider a
            shorter test or a model with a confirmed thinking control.
          </p>
        {/if}
      {/if}
      {#if result.load_policy === 'unloaded_then_warmup'}
        <p>Cold start is off in the new draft. Enable it again only if you intend to unload the model.</p>
      {/if}
      {#if result.observe_runtime == null}
        <p>The original snapshot setting is unknown. The new draft leaves it off.</p>
      {/if}
      {#if !sameModel}
        <p>The earlier model identity could not be verified. Select an installed variant in Lab.</p>
      {:else if !ui.online}
        <p>After you connect, Meridian will check the saved model against your installed variants.</p>
      {/if}
      <p class="small">
        Changed settings can prevent timing comparisons. Review and start the new benchmark separately.
      </p>
      <div>
        <button
          class="secondary"
          data-focus="prepare-retry"
          disabled={ui.working || !!ui.jobs}
          onclick={prepare}
        >
          Use settings in Lab<ArrowRight size={17} />
        </button>
      </div>
    {:else}
      <p>
        {result.preset
          ? 'These saved settings or the original test version cannot be verified. Choose a new test in Benchmark Lab.'
          : 'Custom text is kept out of history. Open Custom prompts in Benchmark Lab and check your draft or import the original file again.'}
      </p>
      <div>
        <button class="secondary" onclick={() => go('lab')}>
          Open Benchmark Lab<ArrowRight size={17} />
        </button>
      </div>
    {/if}
  </div>
</details>
