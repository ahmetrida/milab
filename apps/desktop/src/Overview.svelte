<script lang="ts">
  import { tick } from 'svelte'
  import {
    ArrowRight,
    ArrowUpRight,
    Check,
    ChevronDown,
    ChevronRight,
    ChevronUp,
    Monitor,
    Gpu,
    MemoryStick,
    Cpu,
    X
  } from '@lucide/svelte'
  import {
    ui,
    go,
    tasks,
    descriptions,
    chooseTask,
    primaryOS,
    object,
    openDialog,
    bytes,
    lesson,
    browse,
    detail,
    runLabel,
    when,
    motionOff,
    lessons
  } from './store.svelte'
  import { labFor, modelSize, optionsFor, fits } from './models'
  import Landscape from './Landscape.svelte'
  import Origami from './Origami.svelte'
  import TransferStatus from './TransferStatus.svelte'
  import { staleHint } from './readings'
  let hardware = $derived(ui.device)
  let graphics = $derived(
    !hardware?.gpus.length
      ? 'Unverified'
      : hardware.gpus.length === 1
        ? hardware.gpus[0].name
        : hardware.gpus.length + ' NVIDIA devices'
  )
  let previous = $derived(ui.activity.run)
  let transfer = $derived(ui.activity.download)
  let candidates = $derived(optionsFor(ui.task))
  let candidate = $derived(candidates[0])
  let usable = $derived(ui.inventory.filter((m) => m.digest && !m.problem).length)
  let canTest = $derived(usable > 0 && !ui.readingsStale)
  let panel: HTMLElement
  let os = $derived(primaryOS())
  const collection = [0, 2, 3]
  async function selectTask(i: number) {
    chooseTask(ui.task === i ? -1 : i)
    await tick()
    if (ui.task !== -1 && panel?.getBoundingClientRect().bottom > innerHeight - 20)
      panel.scrollIntoView({ behavior: motionOff() ? 'instant' : 'smooth', block: 'nearest' })
  }
</script>

<div class="stack overview">
  {#if !ui.jobs && previous && (previous.status === 'interrupted' || previous.status === 'cancelled') && previous.id === ui.records[0]?.run_id && ui.dismissedRun !== previous.id}
    <section class="card group recovery">
      <div class="split">
        <h2>
          {previous.status === 'interrupted'
            ? 'Your last benchmark was interrupted'
            : 'Your last benchmark was cancelled'}
        </h2>
        <button
          class="icon"
          aria-label="Dismiss benchmark notice"
          onclick={() => (ui.dismissedRun = previous!.id)}
        >
          <X size={18} />
        </button>
      </div>
      <p>
        {previous.label} · {previous.saved} of {previous.total} trials saved, including warm-ups. Nothing restarts
        automatically.
      </p>
      <div>
        <button class="secondary" data-focus="recover-run" onclick={() => detail(previous!.id)}>
          Review saved trials<ArrowRight size={17} />
        </button>
      </div>
    </section>
  {/if}
  {#if !ui.jobs && transfer && ['interrupted', 'stopped', 'failed'].includes(transfer.state) && ui.dismissedTransfer !== transfer.id}
    <section class="card group recovery">
      <div class="split">
        <h2>Check the last model transfer</h2>
        <button
          class="icon"
          aria-label="Dismiss transfer notice"
          onclick={() => (ui.dismissedTransfer = transfer!.id)}
        >
          <X size={18} />
        </button>
      </div>
      <p>{transfer.model} · {transfer.stage} · {bytes(transfer.completed)} observed</p>
      <TransferStatus {transfer} />
      <div>
        <button class="secondary" onclick={() => browse(-1, transfer!.model)}>
          Open Model Library<ArrowRight size={17} />
        </button>
      </div>
    </section>
  {/if}
  <Landscape />
  <div class="taskline" aria-label="Choose a task" role="group">
    {#each [0, 1, 2, 3, 4, 10, ...(ui.more ? [5, 6, 7, 8, 9] : [])] as i (i)}
      {#if i === 10}
        <button
          class="card task more"
          aria-expanded={ui.more}
          onclick={() => {
            ui.more = !ui.more
            if (!ui.more && ui.task >= 5) chooseTask(-1)
          }}
        >
          <img src={object(i)} alt="" />
          <span>
            {ui.more ? 'Fewer tasks' : 'More tasks'}{#if ui.more}<ChevronUp size={16} />{:else}<ChevronDown
                size={16}
              />{/if}
          </span>
        </button>
      {:else}
        <button
          class="card task"
          title={descriptions[i]}
          aria-label={tasks[i]}
          aria-describedby={'desc-' + i}
          aria-pressed={i === ui.task}
          onclick={() => selectTask(i)}
          style:--n={i}
        >
          {#if i === ui.task}<i><Check size={14} strokeWidth={3} /></i>{/if}
          <img src={object(i)} alt="" /><span>{tasks[i]}</span><span class="sr" id={'desc-' + i}>
            {descriptions[i]}
          </span>
        </button>
      {/if}
    {/each}
  </div>
  <div class="grid twin" bind:this={panel}>
    {#if ui.task === -1}
      <div class="card launch">
        <div class="orb" aria-hidden="true">
          <i></i><i></i>
          <svg viewBox="0 0 220 180" fill="currentColor">
            <path
              d="M37 24Q37 33 46 33Q37 33 37 42Q37 33 28 33Q37 33 37 24M185 117Q185 130 198 130Q185 130 185 143Q185 130 172 130Q185 130 185 117M159 12Q159 20 167 20Q159 20 159 28Q159 20 151 20Q159 20 159 12"
            />
          </svg>
          <img src={object(11)} alt="" />
        </div>
        <div>
          {#if ui.online}
            {#if canTest}
              <h2>Test a model</h2>
              <p>
                {usable} local {usable === 1 ? 'model is' : 'models are'} available. Start with a short benchmark.
              </p>
            {:else if ui.readingsStale}
              <h2>Check installed models</h2>
              <p>Open the Model Library to refresh model availability and hardware fit.</p>
            {:else if ui.inventory.length}
              <h2>Check installed models</h2>
              <p>None of the installed models can be selected. Check the details in Model Library.</p>
            {:else}
              <h2>Find your first model</h2>
              <p>Ollama is connected. Choose a model to start testing on this device.</p>
            {/if}
            <button class="primary" onclick={() => go(canTest ? 'lab' : 'library')}>
              {canTest ? 'Open Benchmark Lab' : 'Explore models'}<ArrowRight size={18} />
            </button>
          {:else}
            <h2>Set up local AI</h2>
            <p>Connect Ollama to run and test AI models privately on your device.</p>
            <button class="primary" onclick={() => openDialog('setup')}>
              Connect Ollama <ArrowRight size={18} />
            </button>
          {/if}
        </div>
      </div>
    {:else}
      {#key ui.task}
        <section class="card match group" aria-live="polite">
          <div class="split">
            <h2>For {tasks[ui.task].toLowerCase()}{ui.task === 0 ? ' tasks' : ''}</h2>
            <button class="icon" aria-label="Clear task" onclick={() => chooseTask(-1)}>
              <X size={20} />
            </button>
          </div>
          <p class="copy">{descriptions[ui.task]}</p>
          {#if candidate}
            {const fit = $derived(fits(candidate))}
            <div class="row">
              <Origami art={candidate.art} size={57} />
              <div class="group" style="gap:6px">
                <h3>{candidate.name}</h3>
                <div class="wrap">
                  <span class="small">{modelSize(candidate)}</span><span
                    class={['pill', { good: candidate.local }]}
                  >
                    {candidate.local ? 'Installed' : ui.online ? 'Not installed' : 'Installation unknown'}
                  </span><button
                    class={'pill ' + fit.tone}
                    onclick={() => openDialog('fit', candidate.tag)}
                  >
                    Fit · {fit.label}
                  </button>
                </div>
              </div>
            </div>
            <p class="copy">
              {candidate.local
                ? 'Already available on this device. '
                : candidates.length > 1
                  ? 'A starting point for this task. '
                  : ''}{candidate.note}
              {fit.hint}
            </p>
            <div class="wrap">
              <button
                class="primary"
                onclick={() =>
                  candidate.local ? labFor(candidate.tag, ui.task) : browse(ui.task, candidate.tag)}
              >
                {candidate.local ? 'Set up a test' : 'View model'}<ArrowRight size={18} />
              </button>{#if candidates.length > 1}<button class="link" onclick={() => browse(ui.task)}>
                  All {candidates.length} matches
                </button>{/if}
            </div>
          {:else if ui.readingsStale}
            <p>{staleHint}</p>
            <button class="link" onclick={() => openDialog('device')}>Check device</button>
          {:else}
            <p>
              No starting model has enough evidence for this task. Review the available variants in the
              library.
            </p>
            <button class="link" onclick={() => browse()}>View library <ArrowRight size={18} /></button>
          {/if}
        </section>
      {/key}
    {/if}
    <section class="card device">
      <div class="split">
        <h2>Your device</h2>
        <button
          class="icon"
          title="View device details"
          aria-label="View device details"
          onclick={() => openDialog('device')}
        >
          <ArrowUpRight size={22} />
        </button>
      </div>
      <div class="specs">
        <div><Monitor /><span>Platform</span><strong>{os}</strong></div>
        <div>
          <Cpu /><span>Processor</span><strong title={hardware?.cpu || 'Processor name unavailable'}>
            {hardware?.cpu || 'Unavailable'}
          </strong>
        </div>
        <div>
          <Gpu /><span>Graphics</span><strong title={graphics}>{graphics}</strong>
        </div>
        <div>
          <MemoryStick /><span>Memory</span><button class="link" onclick={() => openDialog('device')}>
            <span>
              {bytes(hardware?.ram_total)}
              {#if !ui.readingsStale && hardware?.ram_available != null}
                <small>{bytes(hardware.ram_available)} available</small>
              {/if}
            </span><ChevronRight size={15} />
          </button>
        </div>
      </div>
      {#if hardware}
        <small>{ui.readingsStale ? 'Readings out of date' : 'Checked ' + when(hardware.observed_at)}</small>
      {/if}
    </section>
  </div>
  {#if ui.records.length}
    <section class="group feature">
      <div class="split">
        <h2>Recent benchmarks</h2>
        <button class="link" onclick={() => go('results')}>All results <ArrowRight size={17} /></button>
      </div>
      {#each ui.records.slice(0, 3) as record}
        <button
          class="card recent split"
          data-focus={'result-' + record.run_id}
          onclick={() => detail(record.run_id)}
        >
          <strong>{runLabel(record)}</strong><span class="row small">
            {when(record.created_at)}<ChevronRight size={18} />
          </span>
        </button>
      {/each}
    </section>
  {/if}
  <section class="group feature">
    <div class="split">
      <h2>Explore models</h2>
      <button class="link" onclick={() => browse()}>View library <ArrowRight size={18} /></button>
    </div>
    <div class="shelf">
      {#each collection.map((i) => ui.models[i]).filter(Boolean) as m}
        <button class="card peek" onclick={() => browse(-1, m.tag)}>
          <Origami art={m.art} size={55} /><span class="fill">
            {m.name}<small>{modelSize(m)} · {m.quant}</small>
          </span><ChevronRight size={18} />
        </button>
      {/each}
    </div>
  </section>
  <section class="group feature">
    <div class="split">
      <h2>Learn the basics</h2>
      <button class="link" onclick={() => go('learn')}>Learning Hub <ArrowRight size={18} /></button>
    </div>
    <div class="shelf">
      {#each [0, 1, 4] as n, i}
        <button class="card peek" data-focus={'home-lesson-' + n} onclick={() => lesson(n)}>
          <img src={object([5, 2, 1][i])} width="50" alt="" />
          <span class="fill">{lessons[n].name}<small>Interactive lesson</small></span><ChevronRight
            size={18}
          />
        </button>
      {/each}
    </div>
  </section>
</div>

<style>
  .recovery {
    border-inline-start: 4px solid var(--accent);
    overflow-wrap: anywhere;
  }
  .overview {
    container: home / inline-size;
  }
  .taskline {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: clamp(11px, 1.52cqw, 26px);
  }
  .task {
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    position: relative;
    min-height: clamp(115px, 12.4cqw, 172px);
    padding: clamp(13px, 1.32cqw, 25px) 5px;
    gap: clamp(7px, 0.92cqw, 15px);
    border-radius: clamp(19px, 2.24cqw, 31px);
    color: var(--ink);
    font-weight: 550;
    font-size: clamp(14px, 1.55cqw, 20px);
    letter-spacing: -0.02em;
  }
  .task img {
    width: clamp(55px, 6.45cqw, 85px);
    user-select: none;
    filter: drop-shadow(0 6px 6px #37236317);
    transition: transform 0.56s var(--ease);
  }
  .task > span {
    display: flex;
    align-items: center;
    gap: 3px;
  }
  .task i {
    position: absolute;
    top: 10%;
    right: 9%;
    background: var(--fill);
    color: var(--on);
    width: 20px;
    height: 20px;
    display: grid;
    place-items: center;
    border-radius: 100%;
  }
  .task[aria-pressed='true'] {
    border-color: var(--accent);
    box-shadow: inset 0 0 0 1px var(--accent);
    background: color-mix(in srgb, var(--paper), var(--tint) 62%);
  }
  .more :global(svg) {
    color: var(--muted);
  }
  .more[aria-expanded='true'] img {
    transform: rotate(85deg);
  }
  @media (hover: hover) {
    .task:hover,
    .peek:hover,
    .recent:hover {
      transform: translateY(-4px);
      border-color: color-mix(in srgb, var(--accent), var(--edge) 60%);
      box-shadow: var(--shadowUp);
    }
    .task:hover img {
      transform: rotate(-7deg) translateY(-2px) scale(1.09);
    }
    .task:nth-child(even):hover img {
      transform: rotate(7deg) translateY(-2px) scale(1.09);
    }
  }
  .task:nth-child(n + 7) {
    animation: pop 0.45s calc((var(--n) - 5) * 35ms) var(--ease) backwards;
  }
  @keyframes pop {
    from {
      opacity: 0;
      transform: translateY(-7px) scale(0.93);
    }
  }
  .twin {
    grid-template-columns: 1.32fr 1fr;
    align-items: stretch;
    scroll-margin-block: 14px;
  }
  .launch,
  .match {
    background:
      radial-gradient(ellipse at 98% 90%, color-mix(in srgb, var(--tint), #c6a5ff 21%), transparent 65%),
      var(--paper);
  }
  .launch {
    position: relative;
    overflow: hidden;
    isolation: isolate;
    display: flex;
    align-items: center;
  }
  .launch > div:last-child {
    max-width: 62%;
  }
  .launch p {
    margin: 10px 0 22px;
    max-width: 34ch;
    line-height: 1.46;
    color: var(--copy);
    font-size: clamp(15px, 1.52cqw, 19px);
    text-wrap: pretty;
  }
  .orb {
    position: absolute;
    isolation: isolate;
    display: grid;
    place-items: center;
    width: 37%;
    right: 2.5%;
    top: 50%;
    transform: translateY(-50%);
    aspect-ratio: 1.1;
    z-index: -1;
  }
  .orb > * {
    position: absolute;
  }
  .orb img {
    width: 72%;
    transform: rotate(-7deg);
    filter: drop-shadow(0 19px 13px #693dbe38);
    animation: floatIn 7s ease-in-out infinite;
  }
  .orb svg {
    color: #ac85e7;
    animation: blink 4s ease-in-out infinite;
  }
  .orb i {
    border: 1px solid #a87de55c;
    border-radius: 50%;
    width: 115%;
    height: 44%;
    transform: rotate(-28deg);
    mask-image: linear-gradient(60deg, black, transparent 58%, black);
  }
  .orb i + i {
    height: 60%;
    width: 132%;
    opacity: 0.6;
  }
  @keyframes blink {
    50% {
      opacity: 0.52;
    }
  }
  @keyframes floatIn {
    50% {
      transform: translateY(-5%) rotate(-2deg);
    }
  }
  .match {
    animation: appear 0.32s var(--ease);
    align-self: start;
  }
  .device {
    display: flex;
    flex-direction: column;
    align-self: start;
    width: 100%;
    min-height: clamp(205px, 20.2cqw, 278px);
    gap: clamp(11px, 1.24cqw, 20px);
  }
  .twin:has(.launch) .device {
    align-self: stretch;
  }
  .device .icon,
  .match .icon {
    margin: -6px -9px -6px 0;
    color: var(--muted);
  }
  .specs {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    flex: 1;
    gap: 7px;
  }
  .specs > div {
    display: flex;
    align-items: center;
    gap: 11px;
    min-height: 33px;
    color: var(--muted);
    font-size: clamp(15px, 1.47cqw, 18px);
  }
  .specs :global(svg) {
    width: 20px;
  }
  .specs > div > span,
  .specs :global(svg) {
    flex-shrink: 0;
  }
  .specs strong,
  .specs .link {
    margin-left: auto;
    font-weight: 539;
    font-size: inherit;
    min-width: 0;
  }
  .specs strong {
    color: var(--ink);
    line-height: 1.4;
    text-align: right;
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    overflow: hidden;
  }
  .specs .link {
    gap: 2px;
    margin-right: -5px;
    text-align: right;
  }
  .specs .link small {
    display: block;
    color: var(--muted);
    font-weight: 450;
    line-height: 1.4;
  }
  .specs .link :global(svg) {
    width: 15px;
  }
  .feature {
    margin-top: clamp(6px, 1.1cqw, 20px);
    gap: clamp(12px, 1.7cqw, 24px);
  }
  .shelf {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: var(--gap);
  }
  .peek,
  .recent {
    text-align: left;
    padding: clamp(15px, 1.9cqw, 28px);
    gap: 13px;
    font-size: clamp(16px, 1.56cqw, 20px);
    border-radius: 22px;
  }
  .recent strong {
    overflow-wrap: anywhere;
    min-width: 0;
  }
  .peek small {
    display: block;
    font-weight: 430;
    margin-top: 5px;
    font-size: 14px;
  }
  .peek > :global(svg:last-child) {
    color: var(--muted);
  }
  @container home (max-width:900px) {
    .peek {
      gap: 9px;
      padding: 14px 12px;
    }
    .peek :global(svg:first-child),
    .peek img {
      width: 42px;
    }
    .peek > :global(svg:last-child) {
      display: none;
    }
    .task {
      font-size: 14px;
    }
    .taskline {
      gap: 10px;
    }
    .more :global(svg) {
      display: none;
    }
    .launch > div:last-child {
      max-width: 68%;
    }
    .orb {
      right: 1%;
    }
  }
  @container home (max-width:759px) {
    .twin {
      grid-template-columns: 1.16fr 1fr;
    }
    .launch > div:last-child {
      max-width: 74%;
    }
    .orb {
      width: 31%;
      right: 0;
    }
    .device,
    .launch {
      padding: 19px;
    }
    .task {
      font-size: 13px;
      min-height: 99px;
    }
    .task img {
      width: 48px;
    }
    .shelf {
      grid-template-columns: 1fr;
      gap: 11px;
    }
    .peek {
      padding: 14px 18px;
      gap: 16px;
    }
    .peek > :global(svg:last-child) {
      display: block;
    }
  }
  @container home (max-width:639px) {
    .taskline {
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: clamp(8px, 2.7cqw, 14px);
    }
    .task {
      padding: 14px 3px;
      font-size: clamp(13px, 3.8cqw, 16px);
      min-height: clamp(95px, 27cqw, 124px);
      border-radius: 21px;
    }
    .task img {
      width: clamp(45px, 13.7cqw, 65px);
    }
    .task i {
      top: 7px;
      right: 7px;
      width: 16px;
      height: 16px;
    }
    .twin {
      grid-template-columns: 1fr;
    }
    .device,
    .launch {
      padding: var(--inner);
    }
    .launch > div:last-child {
      max-width: 67%;
    }
    .orb {
      width: 36%;
      right: 2%;
    }
    .device {
      min-height: 191px;
    }
    .launch p {
      margin: 7px 0 17px;
    }
    .feature h2 {
      font-size: 21px;
    }
    .feature .link {
      font-size: 14px;
    }
  }
  @container home (max-width:340px) {
    .launch > div:last-child {
      max-width: 71%;
    }
    .orb {
      width: 32%;
      right: 1%;
    }
    .primary {
      padding: 10px 13px;
    }
    .launch p {
      font-size: 14px;
    }
    .feature .split {
      gap: 4px;
    }
    .task {
      font-size: 12px;
    }
    .task i {
      width: 14px;
      height: 14px;
      right: 3px;
    }
  }
</style>
