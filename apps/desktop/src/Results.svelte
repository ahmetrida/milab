<script lang="ts">
  import { ArrowLeftRight, FileDown, FlaskConical, ChevronRight, Pencil, Trash2 } from '@lucide/svelte'
  import { ui, report, byTag, number, when, lesson } from './store.svelte'
  import { elapsed, seconds, words } from './format'
  import { labFor } from './models'
  import { startCompare, rename, reviewDelete } from './history'
  import type { Result } from './contracts'
  import { trialCounts } from './trialCounts'
  import Pager from './Pager.svelte'
  import Retry from './Retry.svelte'
  import TimingDetails from './TimingDetails.svelte'
  import RunMemory from './RunMemory.svelte'
  import Origami from './Origami.svelte'
  let { result: r }: { result: Result } = $props()
  let n = $derived(r.samples.length)
  let counts = $derived(trialCounts(r))
  const size = 15
  let page = $derived(Math.min(ui.trialPage, Math.max(0, Math.ceil(n / size) - 1)))
  function compare() {
    startCompare(r)
  }
</script>

<div class="stack">
  <section class="card stack lead">
    <div class="split">
      <div class="row">
        <Origami art={byTag(r.model)?.art || 0} size={66} />
        <div class="group tight">
          <div class="wrap">
            <h2>{r.title || r.model}</h2>
            <span class={['pill', { good: r.status === 'complete', warn: r.status !== 'complete' }]}>
              {words(r.status)}
            </span>
          </div>
          <small>{r.title ? r.model + ' · ' : ''}{r.label} · {when(r.created_at)}</small>
        </div>
      </div>
      <div class="wrap">
        <button
          class="icon"
          title="Rename run"
          aria-label="Rename run"
          disabled={ui.working || !!ui.jobs}
          onclick={() => rename(r)}
        >
          <Pencil size={17} />
        </button>
        <button
          class="icon"
          title="Delete run"
          aria-label="Delete run"
          disabled={ui.working || !!ui.jobs}
          onclick={() => reviewDelete('run', r.run_id)}
        >
          <Trash2 size={17} />
        </button>
        <button class="secondary" onclick={compare}><ArrowLeftRight size={17} />Compare</button>
        <button
          class="primary"
          data-focus="export-run"
          onclick={() => report({ kind: 'run', id: r.run_id })}
        >
          <FileDown size={17} />Export
        </button>
      </div>
    </div>
    {#if r.error}<p class="callout warn">{r.error}</p>{/if}
    <div class="group tight">
      <h3>{r.findings.completion}</h3>
      <p>{r.findings.score}</p>
      <p class="copy">{r.findings.limits}</p>
      {#if r.status !== 'complete'}
        <p class="small">{counts.summary}</p>
        {#if counts.notes}<p class="small">{counts.notes}</p>{/if}
        {#if r.execution.unrecorded || r.status === 'interrupted'}
          <p class="small">
            {#if r.execution.unrecorded}
              {number(r.execution.unrecorded)} planned measured {r.execution.unrecorded === 1
                ? 'request has'
                : 'requests have'} no saved attempt.
            {/if}
            {#if r.status === 'interrupted'}An interrupted request may have started before it could be
              saved.{/if}
          </p>
        {/if}
      {/if}
    </div>
    <div class="stats">
      <div>
        <small>Completed requests</small><strong class="label-value">
          {r.execution.completed} / {r.execution.planned ?? '—'}
        </strong>
      </div>
      <div><small>Complete answers</small><strong class="label-value">{r.answers.complete}</strong></div>
      <div>
        <small>Reached output limit</small><strong class="label-value">{r.answers.truncated}</strong>
      </div>
      {#if r.evaluation_summary}<div>
          <small>Eligible answers</small><strong class="label-value">
            {r.evaluation_summary.scored} / {r.evaluation_summary.planned}
          </strong>
        </div>{/if}
    </div>
    {#if r.evaluation_summary}
      {const score = $derived(r.evaluation_summary)}
      <details>
        <summary>How the score was counted</summary>
        <dl>
          <dt>Correct among eligible answers</dt>
          <dd>{score.scored ? score.correct + ' / ' + score.scored : 'Inconclusive'}</dd>
          <dt>Eligible across the plan</dt>
          <dd>{score.scored} / {score.planned}</dd>
          <dt>Confirmed correct across the plan</dt>
          <dd>{score.scored ? score.correct + ' / ' + score.planned : 'Inconclusive'}</dd>
        </dl>
        <p class="small">
          {score.planned - score.scored} planned attempts had no grade. Excluded answers and missing requests
          do not count as wrong. Repeats use the same prompts.
        </p>
        <p class="small">
          {r.preset === 'strict-check-v1'
            ? 'Strict Check V1 trims outer whitespace. Capitalisation, punctuation and internal spaces must match.'
            : 'Exact Check V1 ignores case and normalises spaces around commas. Extra words can change the result.'}
        </p>
      </details>
    {/if}
    <div class="wrap">
      <button class="link" data-focus="result-grading" onclick={() => lesson(8)}>
        How grading works<ChevronRight size={16} />
      </button>
      {#if r.status === 'complete' && byTag(r.model)?.local && byTag(r.model)?.digest === r.model_digest}<button
          class="link"
          onclick={() => labFor(r.model)}
        >
          <FlaskConical size={16} />New test with this model
        </button>{/if}
    </div>
    {#key r.run_id}<Retry result={r} />{/key}
  </section>
  <section class="card stack">
    <div class="split">
      <h2>Response time</h2>
      <button class="link" data-focus="result-speed" onclick={() => lesson(10)}>
        About speed<ChevronRight size={17} />
      </button>
    </div>
    <div class="stats">
      <div>
        <small>Median elapsed</small><strong class="label-value">
          {seconds(r.median_elapsed_seconds)}
        </strong>
      </div>
      <div>
        <small>Observed range</small><strong class="label-value">
          {r.elapsed_range_seconds?.map((x) => seconds(x)).join(' – ') || 'Unavailable'}
        </strong>
      </div>
      <div>
        <small>Timed measurements</small><strong class="label-value">{r.timed_measured_trials}</strong>
      </div>
    </div>
    <p class="copy">
      Elapsed time includes the local request through its final stream frame. Warm-ups and unloaded trials
      are separate. A completed request can still lack a full answer.
    </p>
    <TimingDetails result={r} />
    <RunMemory memory={r.memory} load={r.host_load} completed={r.execution.completed} />
    <details>
      <summary>Run settings and device evidence</summary>
      <dl>
        <dt>Run ID</dt>
        <dd><code>{r.run_id}</code></dd>
        <dt>Ollama</dt>
        <dd>{r.engine_version || 'Unavailable'}</dd>
        <dt>Variant</dt>
        <dd>{r.quantization || 'Unavailable'}</dd>
        <dt>Identity</dt>
        <dd>{words(r.model_identity)}</dd>
        <dt>Digest</dt>
        <dd><code>{r.model_digest || 'Unavailable'}</code></dd>
        <dt>Processor</dt>
        <dd>{r.hardware?.processor || 'Unavailable'}</dd>
        <dt>Context requested</dt>
        <dd>{number(r.generation_options?.num_ctx)}</dd>
        <dt>Context reported</dt>
        <dd>{number(r.runtime_observation?.context_length)}</dd>
        <dt>VRAM allocation reported</dt>
        <dd>
          {r.runtime_observation?.vram_reported == null
            ? 'Unverified'
            : r.runtime_observation.vram_reported
              ? 'Yes'
              : 'No'}
        </dd>
        <dt>Output limit</dt>
        <dd>{r.output_token_limit ?? 'Unavailable'}</dd>
        <dt>Temperature</dt>
        <dd>{r.generation_options?.temperature ?? 'Unavailable'}</dd>
        <dt>Seed</dt>
        <dd>{r.generation_options?.seed ?? 'Unavailable'}</dd>
        <dt>Thinking</dt>
        <dd>
          {r.generation_options?.think == null
            ? 'Model default'
            : r.generation_options.think
              ? 'On'
              : 'Off'}
        </dd>
        <dt>Load policy</dt>
        <dd>{words(r.load_policy)}</dd>
        <dt>Total run time</dt>
        <dd>{seconds(r.run_elapsed_seconds)}</dd>
      </dl>
    </details>
  </section>
  {#if r.prompt_metrics.length}
    <section class="card stack">
      <h2>By prompt</h2>
      <!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard users must be able to scroll wide evidence tables.) -->
      <div class="tablebox" role="region" aria-label="Prompt evidence" tabindex="0">
        <table>
          <thead>
            <tr>
              <th>Prompt</th><th>Completed</th><th>Median elapsed</th><th>Fastest</th><th>
                Slowest
              </th>{#if r.evaluation_summary}<th>Correct / eligible</th>{/if}
            </tr>
          </thead>
          <tbody>
            {#each r.prompt_metrics as p}<tr>
                <th>{p.label}</th><td>{p.completed} / {p.attempted} attempted</td><td>
                  {seconds(p.median)}
                </td><td>{seconds(p.min)}</td><td>{seconds(p.max)}</td>{#if r.evaluation_summary}<td>
                    {p.eligible ? p.correct + ' / ' + p.eligible : 'No eligible answers'}
                  </td>{/if}
              </tr>{/each}
          </tbody>
        </table>
      </div>
    </section>
  {/if}
  <section class="card stack">
    <div class="split">
      <h2>Trial evidence</h2>
      <span class="small">{n} saved</span>
    </div>
    {#if n}
      <p class="small">
        First output may include thinking. First answer requires visible text. These are stream
        observations, and frames can contain several tokens. A dash means the measurement is unavailable.
      </p>
      {#if r.generation_rate_note}<p class="small">{r.generation_rate_note}</p>{/if}
      <!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard users must be able to scroll wide evidence tables.) -->
      <div class="tablebox" role="region" aria-label="Trial evidence" tabindex="0">
        <table>
          <thead>
            <tr>
              <th>Prompt</th><th>Trial</th><th>Request</th><th>Answer</th><th>Grade</th><th>Stop</th><th>
                Elapsed
              </th><th>First output</th><th>First answer</th><th>Generated tokens</th><th>
                Generation tokens/s
              </th>
            </tr>
          </thead>
          <tbody>
            {#each r.samples.slice(page * size, (page + 1) * size) as s}
              <tr>
                <th>{s.prompt_index + 1}</th><td>
                  {s.cold_start ? 'Unloaded' : s.warmup ? 'Warm-up' : s.repeat}
                </td>
                <td>{words(s.status)}</td><td>{words(s.answer_state)}</td><td>
                  {words(s.grade || s.grade_reason)}
                </td><td>{s.done_reason || '—'}</td>
                <td>{elapsed(s.elapsed_ns)}</td><td>{elapsed(s.first_output_ns)}</td><td>
                  {elapsed(s.first_answer_ns)}
                </td><td>{s.output_tokens ?? '—'}</td><td>
                  {s.generation_tokens_per_second == null ? '—' : number(s.generation_tokens_per_second, 2)}
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      <Pager {page} count={Math.ceil(n / size)} change={(p) => (ui.trialPage = p)} />
    {:else}<p>No trial was saved for this run.</p>{/if}
    <details>
      <summary>Method and limitations</summary>
      <div class="group">
        <code>{r.interpretation_version}</code>{#each r.limits || [] as limit}<p>{limit}</p>{/each}
      </div>
    </details>
  </section>
</div>

<style>
  .lead h2,
  .lead small {
    overflow-wrap: anywhere;
  }
  .lead {
    background: radial-gradient(ellipse at 96% -20%, var(--tint), transparent 55%), var(--paper);
  }
  h2,
  dd {
    overflow-wrap: anywhere;
  }
  td,
  th {
    white-space: nowrap;
  }
</style>
