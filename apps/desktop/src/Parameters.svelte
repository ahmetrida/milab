<script lang="ts">
  import { Minus, Plus, BookOpen, RotateCcw } from '@lucide/svelte'
  import { ui, prefs, lesson } from './store.svelte'
  import { defaults } from './preferences'
  import { increment } from './prompts'
  import type { Settings } from './contracts'
  let { p = $bindable(), forSettings = false }: { p: Settings; forSettings?: boolean } = $props()
  const fields = [
    {
      key: 'context_length',
      lesson: 4,
      name: 'Context window',
      min: 256,
      max: 32768,
      step: 256,
      note: 'Tokens shared by instructions, input and answer. More context uses more memory.'
    },
    {
      key: 'output_tokens',
      lesson: 8,
      name: 'Output limit',
      min: 1,
      max: 2048,
      step: 1,
      note: 'Maximum tokens per request, including any thinking. A short limit can cut answers off.'
    },
    {
      key: 'repeats',
      lesson: 6,
      name: 'Measured repeats',
      min: 1,
      max: 20,
      step: 1,
      note: 'Three per prompt by default. Fewer repeats limit comparisons.'
    },
    {
      key: 'temperature',
      lesson: 5,
      name: 'Temperature',
      min: 0,
      max: 2,
      step: 0.1,
      note: 'Lower values reduce variety. A value of 0 cannot guarantee the same answer.'
    },
    {
      key: 'seed',
      lesson: 7,
      name: 'Seed',
      min: -1,
      max: 2147483647,
      step: 1,
      note: 'The requested starting value for sampling. −1 lets Ollama choose.'
    },
    {
      key: 'request_timeout',
      lesson: 10,
      name: 'Request time limit',
      min: 1,
      max: 600,
      step: 10,
      note: 'Seconds before one request times out, including model loading.'
    },
    {
      key: 'run_timeout',
      lesson: 6,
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
  function problem(f: (typeof fields)[number]) {
    const value = p[f.key]
    if (
      !Number.isFinite(value) ||
      value < f.min ||
      value > f.max ||
      (f.key !== 'temperature' && !Number.isInteger(value))
    )
      return (
        'Enter a ' +
        (f.key === 'temperature' ? 'number' : 'whole number') +
        ' from ' +
        f.min +
        ' to ' +
        f.max +
        '.'
      )
    return f.key === 'output_tokens' && value >= p.context_length
      ? 'Use fewer tokens than the context window or increase the context.'
      : ''
  }
</script>

{#snippet learn(name: string, id: string, index: number)}
  <button
    class="link hint"
    aria-label={'Lesson for ' + name}
    title={'Lesson for ' + name}
    onclick={() => lesson(index, id)}
  >
    <BookOpen size={16} />
  </button>
{/snippet}

<div class="params group">
  {#each fields as f}
    {const id = $derived('lab-' + f.key)}
    {const error = $derived(problem(f))}
    <div class="split control">
      <div class="field">
        <div class="row"><label for={id}>{f.name}</label>{@render learn(f.name, id, f.lesson)}</div>
        <small id={id + '-note'}>{f.note}</small>
        {#if error}<small class="invalid" role="status" id={id + '-error'}>{error}</small>{/if}
      </div>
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
          {id}
          data-focus={id}
          aria-describedby={id + '-note' + (error ? ' ' + id + '-error' : '')}
          aria-invalid={!!error}
          type="number"
          step={f.key === 'temperature' ? 'any' : 1}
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
    <div class="field">
      <div class="row">
        <label for="reasoning">Thinking mode</label>{@render learn('Thinking mode', 'reasoning', 8)}
      </div>
      <small id="reasoning-note">
        Thinking can leave fewer tokens for the visible answer. Use the model default when unsure.
      </small>
    </div>
    <select id="reasoning" data-focus="reasoning" aria-describedby="reasoning-note" bind:value={p.think}>
      <option value={null}>Model default</option>
      <option value={true}>On</option><option value={false}>Off</option>
    </select>
  </div>
  <hr />
  <div class="split control">
    <label class="check">
      <input type="checkbox" data-focus="snapshot" bind:checked={p.observe_runtime} /><span>
        Record a runtime snapshot<small>
          Sample system CPU and RAM around measured calls and ask Ollama about context and memory after
          testing. This helps check comparisons.
        </small>
      </span>
    </label>{@render learn('Record a runtime snapshot', 'snapshot', 2)}
  </div>
  <div class="split control">
    <label class="check">
      <input type="checkbox" data-focus="cold" bind:checked={p.cold_start} /><span>
        Include a cold start<small>
          Unload the model before a separate trial for each prompt. Other apps using it may be interrupted.
        </small>
      </span>
    </label>{@render learn('Include a cold start', 'cold', 6)}
  </div>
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
  .field,
  .control .check {
    flex: 1;
    min-width: 170px;
    font-size: 16px;
    gap: 5px;
  }
  .field .row {
    gap: 5px;
  }
  .hint {
    width: 30px;
    height: 30px;
    justify-content: center;
  }
  .field small {
    display: block;
  }
  .invalid {
    color: var(--risk);
    margin-top: 5px;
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
    .field,
    .control .check {
      flex-basis: auto;
    }
    .control:has(.check) {
      flex-direction: row;
    }
    .number-control .icon {
      width: 41px;
    }
  }
</style>
