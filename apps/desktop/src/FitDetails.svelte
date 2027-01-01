<script lang="ts">
  import { bytes, number, tasks, ui, lesson } from './store.svelte'
  import { graphicsNote } from './readings'
  import { lighterOptions } from './inventory'
  import type { DisplayModel } from './store.svelte'

  let { model }: { model: DisplayModel } = $props()
  const task = $derived(
    ui.route === 'library'
      ? tasks[ui.libTask]
      : ui.route === 'lab' && ui.lab.mode === 'task'
        ? tasks[ui.lab.task]
        : undefined
  )
  const alternatives = $derived(ui.readingsStale ? [] : lighterOptions(ui.models, model, task))
  const gpuRoom = $derived(ui.device?.gpus.length ? Math.max(...ui.device.gpus.map((d) => d.free)) : null)
  function room(available: number | null | undefined, budget: number) {
    if (available == null || ui.readingsStale) return 'Free memory unknown'
    if (available === budget) return 'At the estimate'
    return bytes(Math.abs(available - budget)) + (available > budget ? ' above' : ' short')
  }
</script>

<div class="group">
  <dl class="facts">
    <dt>Exact tag</dt>
    <dd>{model.tag}</dd>
    <dt>{model.local ? 'Reported format' : 'Listed format'}</dt>
    <dd>
      <button
        class="link"
        aria-label="How weight formats differ"
        title="How weight formats differ"
        onclick={() => lesson(3)}
      >
        {model.quant || 'Unconfirmed'} · Learn
      </button>
    </dd>
    {#if model.local && model.listed_quant && model.listed_quant !== model.quant}
      <dt>Listed format</dt>
      <dd>{model.listed_quant}</dd>
    {/if}
    <dt>Model weights</dt>
    <dd>{bytes(model.weights)}</dd>
  </dl>
  {#if model.estimate && model.host_budget && model.gpu_budget}
    <div class="pad group tight">
      <h3>Short-context estimates</h3>
      <dl class="facts">
        <dt>Host RAM</dt>
        <dd>{bytes(model.host_budget)} · {room(ui.device?.ram_available, model.host_budget)}</dd>
        <dt>One graphics device</dt>
        <dd>{bytes(model.gpu_budget)} · {room(gpuRoom, model.gpu_budget)}</dd>
      </dl>
      <details>
        <summary>How these estimates work</summary>
        <div class="group tight">
          <p class="small">
            Each estimate includes the weights and 384 MiB for the runtime. The separate safety allowances
            are 768 MiB on the host and 512 MiB on a graphics device. Never add these budgets together.
          </p>
          {#if ui.device && !ui.readingsStale}
            {#if ui.device.group_memory}
              <p class="small">
                Meridian’s Linux group has {bytes(
                  Math.max(0, ui.device.group_memory.limit - ui.device.group_memory.usage)
                )} left under its limit. Ollama can use a different group.
              </p>
            {/if}
            {#if ui.device.gpu_status !== 'reported'}<p class="small">
                {graphicsNote(ui.device.gpu_status)}
              </p>{/if}
          {/if}
        </div>
      </details>
    </div>
    {#if ui.route === 'lab' && ui.lab.params.context_length > 4096}
      <p class="callout warn">
        Your {number(ui.lab.params.context_length)}-token plan exceeds the 4,096-token screening context.
        Check earlier readings at review or shorten the context if your prompts fit.
      </p>
    {/if}
  {:else}
    <p class="small">
      A download size alone cannot establish how much memory this variant needs. Check the digest, weight
      format and the context limit reported during review.
    </p>
  {/if}
  {#if alternatives.length}
    <div class="group tight">
      <h3>Smaller options{task ? ' for ' + task.toLowerCase() : ' for related tasks'}</h3>
      {#each alternatives as other}
        <div>
          <strong>{other.tag} · {other.quant}</strong>
          <p class="small">
            {bytes(other.weights)} of weights · {other.fit} · {other.local
              ? 'Installed'
              : 'Download available'}
          </p>
        </div>
      {/each}
      <p class="small">
        Find these tags in Model Library. Changing variants can change answer quality and speed.
      </p>
    </div>
  {:else if !ui.readingsStale && model.fit !== 'Recommended'}
    <p class="small">
      No smaller checked option is available for this selection. Save your work, close unused apps and
      refresh the readings before trying a short test.
    </p>
  {/if}
</div>
