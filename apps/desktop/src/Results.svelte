<script lang="ts">
  import {
    ArrowLeftRight,
    FileDown,
    FlaskConical,
    ShieldCheck,
    ChevronRight,
    Pencil,
    Trash2
  } from '@lucide/svelte'
  import { ui, go, byTag, number, when, lesson } from './store.svelte'
  import { elapsed, seconds, words } from './format'
  import { labFor } from './models'
  import { exportReport } from './runtime'
  import { startCompare, rename, reviewDelete } from './history'
  import type { Result, Format } from './contracts'
  import Pager from './Pager.svelte'
  import Origami from './Origami.svelte'
  let { result: r }: { result: Result } = $props()
  let page = $state(0)
  let n = $derived(r.samples.length)
  const size = 15
  const options: [Format, string, string][] = [
    ['html', 'HTML', 'A styled, self-contained report you can open offline and print.'],
    ['json', 'JSON', 'Structured evidence with methods, settings and trial observations.'],
    ['csv', 'CSV', 'Individual trial rows for a spreadsheet or your own analysis.']
  ]
  function compare() {
    startCompare(r)
  }
</script>

{#if ui.route === 'report'}
  <section class="card stack">
    <div class="row">
      <span class="badge"><ShieldCheck /></span>
      <div class="group tight">
        <h2>Save a redacted copy</h2>
        <p class="small">{r.model} · {r.label} · {when(r.created_at)}</p>
      </div>
    </div>
    <p>
      Reports include timings, trial status, test settings and available grades. A verified public model can
      be named. Private tags, detailed hardware, custom prompt fingerprints, answer text and reasoning are
      excluded.
    </p>
    <div class="formats" role="group" aria-label="Report format">
      {#each options as [format, label, info]}
        <button
          class="pad group"
          aria-pressed={ui.reportMode === format}
          onclick={() => (ui.reportMode = format)}
        >
          <strong>{label}</strong><small>{info}</small>
        </button>
      {/each}
    </div>
    <div class="pad group">
      <h3>Evidence summary</h3>
      <p>{r.findings.completion} {r.findings.score}</p>
      <p>{r.findings.limits}</p>
      <small>{n} trial rows · {r.interpretation_version}</small>
    </div>
    <p class="small">
      Choose a new filename. Existing files are preserved. Review the exported file before sharing it.
    </p>
    <div class="actions">
      <button class="primary" disabled={ui.working} onclick={exportReport}>
        <FileDown size={17} />Save {ui.reportMode.toUpperCase()}
      </button>
    </div>
  </section>
{:else}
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
          <button class="primary" onclick={() => go('report', true)}><FileDown size={17} />Export</button>
        </div>
      </div>
      {#if r.error}<p class="callout warn">{r.error}</p>{/if}
      <div class="group tight">
        <h3>{r.findings.completion}</h3>
        <p>{r.findings.score}</p>
        <p class="copy">{r.findings.limits}</p>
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
      <div class="wrap">
        <button class="link" onclick={() => lesson(8)}>How grading works<ChevronRight size={16} /></button>
        {#if byTag(r.model)?.local && byTag(r.model)?.digest === r.model_digest}<button
            class="link"
            onclick={() => labFor(r.model)}
          >
            <FlaskConical size={16} />New test with this model
          </button>{/if}
      </div>
    </section>
    <section class="card stack">
      <div class="split">
        <h2>Response time</h2>
        <button class="link" onclick={() => lesson(10)}>About speed<ChevronRight size={17} /></button>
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
                      {p.correct} / {p.eligible}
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
                    {s.generation_tokens_per_second == null
                      ? '—'
                      : number(s.generation_tokens_per_second, 2)}
                  </td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <Pager {page} count={Math.ceil(n / size)} change={(p) => (page = p)} />
      {:else}<p>No trial was saved for this run.</p>{/if}
      <details>
        <summary>Method and limitations</summary>
        <div class="group">
          <code>{r.interpretation_version}</code>{#each r.limits || [] as limit}<p>{limit}</p>{/each}
        </div>
      </details>
    </section>
  </div>
{/if}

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
  .formats {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(180px, 100%), 1fr));
    gap: 14px;
  }
  .formats button {
    text-align: left;
    border: 1.5px solid transparent;
  }
  .formats button[aria-pressed='true'] {
    border-color: var(--accent);
    background: var(--tint);
  }
  td,
  th {
    white-space: nowrap;
  }
</style>
