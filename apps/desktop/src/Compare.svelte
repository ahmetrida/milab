<script lang="ts">
  import { ArrowLeftRight, ArrowUp, LoaderCircle, Bookmark, FileDown, X } from '@lucide/svelte'
  import { ui, when, detail, lesson, openDialog, report } from './store.svelte'
  import { clearComparison } from './history'
  import SavedComparisons from './SavedComparisons.svelte'
  import { metricName, metricHint, measurement, words } from './format'
  import { changedSettings, conditionValue, limitsDiffer, outputLimit } from './conditions'
  import { call, message } from './bridge'
  let busy = $state(false),
    error = $state('')
  let comparison = $derived(ui.comparison)
  let rateNote = $derived(comparison?.runs.find((run) => run.generation_rate_note)?.generation_rate_note)
  function remove(i: number) {
    ui.selected.splice(i, 1)
    clearComparison()
    error = ''
  }
  function first(i: number) {
    const next = ui.selected.splice(i, 1)
    ui.selected.unshift(...next)
    clearComparison()
    error = ''
  }
  async function compare() {
    busy = true
    error = ''
    const ids = ui.selected.map((row) => row.run_id)
    const nav = ui.navigation
    const savedId = ui.group?.id
    try {
      const compared = await call('compare', { ids })
      if (
        nav !== ui.navigation ||
        ui.group?.id !== savedId ||
        ui.selected.map((row) => row.run_id).join() !== ids.join()
      )
        return
      if (ui.group && ui.group.method !== compared.pairs[0].method_version) ui.group = null
      ui.comparison = compared
    } catch (e) {
      error = message(e)
    } finally {
      busy = false
    }
  }
</script>

<section class="card stack compare">
  <div class="split">
    <div class="group tight">
      <h2 id="comparison-title" tabindex="-1">{ui.group?.title || 'Compare runs'}</h2>
      <p class="copy">
        Choose two to five saved runs. The first is your reference. You can repeat a model with different
        settings.
      </p>
    </div>
    {#if ui.selected.length}<button
        class="link"
        onclick={() => {
          ui.selected = []
          clearComparison()
          error = ''
        }}
      >
        Clear selection
      </button>{/if}
  </div>
  <div class="slots">
    {#each ui.selected as row, i (row.run_id)}
      <div class="pad group tight">
        <div class="split">
          <small>{i === 0 ? 'Reference' : 'Run ' + (i + 1)}</small>
          <div class="row tight">
            {#if i > 0}<button
                class="icon"
                title="Use as reference"
                aria-label={'Use slot ' + (i + 1) + ' as reference'}
                onclick={() => first(i)}
              >
                <ArrowUp size={17} />
              </button>{/if}
            <button class="icon" aria-label={'Remove slot ' + (i + 1)} onclick={() => remove(i)}>
              <X size={16} />
            </button>
          </div>
        </div>
        <button class="link left" data-focus={'slot-' + row.run_id} onclick={() => detail(row.run_id)}>
          {row.title || row.model}
        </button>
        <small>{row.title ? row.model + ' · ' : ''}{row.label}</small>
        <small>{outputLimit(row)}</small>
        <small>
          {when(row.created_at)} · {row.run_id.slice(0, 8)}
        </small>
      </div>
    {/each}
    {#if ui.selected.length < 2}
      {#each Array(2 - ui.selected.length) as _, i}
        <div class="choose">
          <ArrowLeftRight size={23} /><strong>
            {!ui.selected.length && i === 0 ? 'Reference run' : 'Comparison run'}
          </strong><small>Choose from history below</small>
        </div>
      {/each}
    {/if}
  </div>
  {#if comparison?.legacy_notice}
    <p class="callout warn" role="status">
      {comparison.legacy_notice} Your saved comparison stays unchanged.
    </p>
  {/if}
  <div class="split">
    <button class="link" data-focus="compare-repeats" onclick={() => lesson(6)}>Why repeats matter</button>
    <button class="primary" disabled={ui.selected.length < 2 || busy} onclick={compare}>
      {#if busy}<LoaderCircle class="spin" size={17} />{:else}<ArrowLeftRight size={17} />{/if}
      {comparison?.legacy_notice ? 'Compare with current method' : 'Compare selected'}
    </button>
  </div>
  {#if error}<p class="callout error" role="alert">{error}</p>{/if}
</section>
{#if comparison}
  <section class="card stack">
    <div class="split">
      <h2>What the runs show</h2>
      <div class="wrap">
        {#if ui.group}
          <span class="pill good"><Bookmark size={15} />Saved</span>
        {:else}
          <button
            class="secondary"
            disabled={!!ui.jobs || ui.working}
            onclick={() => openDialog('saveComparison')}
          >
            <Bookmark size={17} />Save comparison
          </button>
        {/if}
        <button
          class="primary"
          data-focus="export-comparison"
          disabled={ui.working}
          onclick={() =>
            comparison &&
            report({
              kind: 'comparison',
              ids: comparison.runs.map((r) => r.run_id),
              method: comparison.pairs[0].method_version
            })}
        >
          <FileDown size={17} />Export comparison
        </button>
      </div>
    </div>
    {#each comparison.runs as run, i}
      <div class="group tight">
        <h3>{i === 0 ? 'Reference' : 'Run ' + (i + 1)} · {run.title || run.model}</h3>
        <div class="wrap">
          <span class={['pill', { good: run.status === 'complete', warn: run.status !== 'complete' }]}>
            {words(run.status)}
          </span><small>{run.title ? run.model + ' · ' : ''}{run.label}</small>
        </div>
        <p>{run.findings.completion} {run.findings.score}</p>
        <p class="small">{run.findings.limits}</p>
      </div>
    {/each}
    <label>
      Measurement<select
        data-focus="measurement"
        aria-describedby="metric-hint"
        bind:value={ui.compareMetric}
      >
        {#each Object.entries(metricName) as [field, label]}<option value={field}>{label}</option>{/each}
      </select>
    </label>
    <p class="small" id="metric-hint">{metricHint[ui.compareMetric]}</p>
    <button class="link left" onclick={() => lesson(10, 'measurement')}>Explore response speed</button>
    {#if ui.compareMetric === 'generation_tokens_per_second' && !comparison.legacy_notice && rateNote}
      <p class="small" role="status">{rateNote} A dash means the speed is unavailable.</p>
    {/if}
    <p class="small">
      Each difference is the median of matched repeats, comparison minus reference. Observed medians can
      include other repeats. A negative time difference means a shorter wait.
    </p>
  </section>
  {#each comparison.pairs as pair, i}
    {const settingsDiffer = $derived(
      pair.condition_differences.some((d) => d.field === 'generation_options')
    )}
    {const changes = $derived(
      settingsDiffer ? changedSettings(comparison.runs[0], comparison.runs[i + 1]) : []
    )}
    {const details = $derived(pair.condition_differences.filter((d) => d.field !== 'generation_options'))}
    <section class="card stack">
      <h2>Run {i + 2} · {comparison.runs[i + 1].title || comparison.runs[i + 1].model}</h2>
      {#if pair.delta_blockers.length}
        <div class="pad group tight" id={'blockers-' + i}>
          <strong>Differences withheld</strong>
          {#each pair.delta_blockers as reason}<span>{reason}</span>{/each}
        </div>
      {:else if !pair.prompts.some((p) => p.metrics[ui.compareMetric].median_paired_delta_right_minus_left !== null)}
        <p class="callout warn">
          No prompt has enough compatible observations for this measurement. The reason appears alongside
          each prompt.
        </p>
      {/if}
      {#if changes.length}
        <div class="group tight">
          <table class="settings" aria-label={'Changed settings for Run ' + (i + 2)}>
            <thead>
              <tr>
                <th scope="col">Setting</th><th scope="col">Reference</th><th scope="col">Run {i + 2}</th>
              </tr>
            </thead>
            <tbody>
              {#each changes as setting}
                <tr>
                  <th scope="row">{setting.label}</th>
                  <td>{setting.reference}</td>
                  <td>{setting.candidate}</td>
                </tr>
              {/each}
            </tbody>
          </table>
          {#if limitsDiffer(comparison.runs[0], comparison.runs[i + 1])}
            <p class="small">
              A lower output limit can end a request sooner by cutting off the answer. Use the same limit
              and generation settings for a timing comparison.
            </p>
          {/if}
        </div>
      {:else if settingsDiffer}
        <p class="small">The saved generation settings differ. The exact change is unavailable.</p>
      {/if}
      {#if pair.prompts.length}
        <!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard users must be able to scroll wide evidence tables.) -->
        <div class="tablebox" role="region" aria-label="Paired results" tabindex="0">
          <table>
            <thead>
              <tr>
                <th>Prompt</th><th>Reference</th><th>Run {i + 2}</th><th>Pairs</th><th>
                  Paired difference
                </th>
              </tr>
            </thead>
            <tbody>
              {#each pair.prompts as p}
                {const m = $derived(p.metrics[ui.compareMetric])}
                <tr>
                  <th>{p.prompt_index + 1}</th><td>{measurement(m.left.median, m.unit)}</td><td>
                    {measurement(m.right.median, m.unit)}
                  </td>
                  <td>{m.paired_measurements}</td><td>
                    {#if m.delta_unavailable_reason && pair.delta_blockers.includes(m.delta_unavailable_reason)}
                      <span aria-describedby={'blockers-' + i}>Withheld</span>
                    {:else}
                      {m.delta_unavailable_reason ||
                        measurement(m.median_paired_delta_right_minus_left, m.unit)}
                    {/if}
                    {#if Object.keys(m.excluded_pairs).length}<details>
                        <summary>
                          Exclusions
                        </summary>{#each Object.entries(m.excluded_pairs) as [why, count]}<p>
                            {count} · {why}
                          </p>{/each}
                      </details>{/if}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
      <details>
        <summary>Condition differences and method</summary>
        <div class="group">
          {#each details as d}<div class="pad group tight">
              <strong>{words(d.field)}</strong>
              <dl>
                <dt>Reference</dt>
                <dd>{conditionValue(d.field, d.left)}</dd>
                <dt>Run {i + 2}</dt>
                <dd>{conditionValue(d.field, d.right)}</dd>
              </dl>
            </div>
          {/each}
          {#if !pair.condition_differences.length}
            <p>No differences were found in the available conditions.</p>
          {/if}
          <code>{pair.method_version}</code>{#each pair.limits as note}<small>{note}</small>{/each}
        </div>
      </details>
    </section>
  {/each}
{/if}
<SavedComparisons />

<style>
  h2,
  h3,
  small {
    overflow-wrap: anywhere;
  }
  .compare {
    background: radial-gradient(ellipse at 98% -26%, var(--tint), transparent 60%), var(--paper);
  }
  .slots {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(235px, 100%), 1fr));
    gap: 14px;
  }
  .choose {
    display: grid;
    justify-items: center;
    align-content: center;
    gap: 10px;
    border-radius: 19px;
    border: 1px dashed var(--outline);
    min-height: 148px;
    padding: 12px;
    color: var(--copy);
  }
  .choose :global(svg) {
    color: var(--violet);
  }
  .slots .icon {
    width: 33px;
    height: 33px;
  }
  .slots .link {
    overflow-wrap: anywhere;
    text-align: left;
  }
  select {
    max-width: 340px;
  }
  .tablebox td {
    min-width: 112px;
  }
  .tablebox td:last-child {
    min-width: 190px;
    white-space: normal;
  }
  .settings {
    table-layout: fixed;
    background: var(--paper);
    border: 1px solid var(--border);
    border-radius: 16px;
    overflow: hidden;
  }
  .settings :is(td, th) {
    min-width: 0;
    padding: 11px clamp(6px, 1.4vw, 15px);
    overflow-wrap: anywhere;
  }
  .settings tbody th {
    background: transparent;
  }
  .settings tbody tr:last-child th {
    border-bottom: none;
  }
</style>
