<script lang="ts">
  import { Minus, Plus, ChevronRight, RotateCcw } from '@lucide/svelte'
  import { ui, prefs, lesson } from './store.svelte'
  import { defaults, valid } from './preferences'
  import { increment } from './prompts'
  import type { Settings } from './contracts'
  let { p = $bindable(), forSettings = false }: { p: Settings; forSettings?: boolean } = $props()
  const fields = [
    {
      key: 'context_length',
      name: 'Context window',
      min: 256,
      max: 32768,
      step: 256,
      note: 'Tokens shared by instructions, input and answer. More context uses more memory.'
    },
    {
      key: 'output_tokens',
      name: 'Output limit',
      min: 1,
      max: 2048,
      step: 1,
      note: 'Maximum tokens per request, including any thinking. A short limit can cut answers off.'
    },
    {
      key: 'repeats',
      name: 'Measured repeats',
      min: 1,
      max: 20,
      step: 1,
      note: 'Three per prompt by default. Fewer repeats limit comparisons.'
    },
    {
      key: 'temperature',
      name: 'Temperature',
      min: 0,
      max: 2,
      step: 0.1,
      note: 'Lower values reduce variety. A value of 0 cannot guarantee the same answer.'
    },
    {
      key: 'seed',
      name: 'Seed',
      min: -1,
      max: 2147483647,
      step: 1,
      note: 'The requested starting value for sampling. −1 lets Ollama choose.'
    },
    {
      key: 'request_timeout',
      name: 'Request time limit',
      min: 1,
      max: 600,
      step: 10,
      note: 'Seconds before one request times out, including model loading.'
    },
    {
      key: 'run_timeout',
      name: 'Run time limit',
      min: 1,
      max: 7200,
      step: 60,
      note: 'Maximum seconds for the full run. Saved trials survive timeouts.'
    }
  ] as const
  function step(k: (typeof fields)[number]['key'], n: number, a: number, b: number) {
    const value = p[k] ?? defaults[k]
    if (!forSettings && k === 'output_tokens') ui.lab.changed = true
    p[k] = increment(value, n, a, b)
  }
  let problem = $derived(
    !valid(p) ? 'Check the allowed ranges. The output limit must be smaller than the context.' : ''
  )
</script>

<div class="params group">
  {#each fields as f}
    <div class="split control">
      <label for={'lab-' + f.key}>{f.name}<small>{f.note}</small></label>
      <div class="number-control">
        <button
          class="icon"
          aria-label={'Decrease ' + f.name}
          disabled={p[f.key] <= f.min}
          onclick={() => step(f.key, -f.step, f.min, f.max)}
        >
          <Minus size={16} />
        </button>
        <input
          id={'lab-' + f.key}
          type="number"
          step={f.key === 'temperature' ? 0.1 : 1}
          inputmode={f.key === 'temperature' ? 'decimal' : 'numeric'}
          min={f.min}
          max={f.max}
          oninput={() => {
            if (!forSettings && f.key === 'output_tokens') ui.lab.changed = true
          }}
          bind:value={p[f.key]}
        />
        <button
          class="icon"
          aria-label={'Increase ' + f.name}
          disabled={p[f.key] >= f.max}
          onclick={() => step(f.key, f.step, f.min, f.max)}
        >
          <Plus size={16} />
        </button>
      </div>
    </div>
  {/each}
  <div class="split control">
    <label for="reasoning">
      Thinking mode<small>
        Explicit controls apply only to compatible models. Meridian discards private reasoning.
      </small>
    </label>
    <select id="reasoning" bind:value={p.think}>
      <option value={null}>Model default</option>
      <option value={true}>On</option><option value={false}>Off</option>
    </select>
  </div>
  <hr />
  <label class="check">
    <input type="checkbox" bind:checked={p.observe_runtime} /><span>
      Record a runtime snapshot<small>
        Ask Ollama about context and memory after the trials. This helps check comparisons and cannot show
        peak usage.
      </small>
    </span>
  </label>
  <label class="check">
    <input type="checkbox" bind:checked={p.cold_start} /><span>
      Include a cold start<small>
        Unload the model before a separate trial for each prompt. Other apps using it may be interrupted.
      </small>
    </span>
  </label>
  {#if problem}<p class="callout warn" role="status">{problem}</p>{/if}
  <div class="split">
    <button
      class="link"
      onclick={() => {
        Object.assign(p, forSettings ? defaults : prefs.config)
        if (!forSettings) ui.lab.changed = prefs.config.output_tokens !== defaults.output_tokens
      }}
    >
      <RotateCcw size={16} />{forSettings ? 'Use original values' : 'Reset to my defaults'}
    </button>
    <button class="link" data-focus="learn-ctx" onclick={() => lesson(4)}>
      About context <ChevronRight size={16} />
    </button>
  </div>
</div>

<style>
  .params {
    container: options / inline-size;
    gap: 21px;
  }
  .params .control {
    gap: 20px;
    align-items: flex-start;
  }
  .control label {
    flex: 1;
    min-width: 170px;
    font-size: 16px;
    gap: 5px;
  }
  .control select,
  .number-control {
    width: 181px;
  }
  .number-control {
    display: flex;
    align-items: center;
    gap: 2px;
    background: var(--well);
    border-radius: 15px;
    border: 1px solid var(--border);
    padding: 3px;
  }
  .number-control .icon {
    width: 32px;
    height: 36px;
    border-radius: 11px;
  }
  .params .number-control input {
    width: 100%;
    text-align: center;
    appearance: textfield;
    min-height: 37px;
    padding: 4px 0;
    letter-spacing: -0.02em;
    border-radius: 11px;
    border-color: transparent;
    font-size: 15px;
    font-variant-numeric: tabular-nums;
  }
  input::-webkit-inner-spin-button,
  input::-webkit-outer-spin-button {
    appearance: none;
    margin: 0;
  }
  .check span {
    font-weight: 550;
  }
  .check small {
    font-weight: 425;
    display: block;
    margin-top: 4px;
  }
  @container options (max-width:435px) {
    .params .control {
      flex-direction: column;
      gap: 10px;
    }
    .number-control,
    .params select {
      width: 100%;
    }
    .control label {
      flex-basis: auto;
    }
    .number-control .icon {
      width: 41px;
    }
  }
</style>
