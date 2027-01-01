<script lang="ts">
  import { tick } from 'svelte'
  import {
    ArrowRight,
    ArrowLeft,
    Check,
    CircleCheck,
    ChevronRight,
    RotateCcw,
    BookOpen,
    ArrowUpRight,
    Copy
  } from '@lucide/svelte'
  import {
    ui,
    prefs,
    tasks,
    lessons,
    object,
    number,
    lesson,
    guide,
    openDialog,
    readDoc,
    go,
    back,
    browse,
    toast,
    primaryOS,
    motionOff
  } from './store.svelte'
  import { guides } from './guides'
  import { labFor, modelSize, selectMode } from './models'
  import { external as visit } from './runtime'
  import type { Destination } from './contracts'
  import Finder from './Finder.svelte'
  import Icon from './Icon.svelte'
  import LessonArt from './LessonArt.svelte'
  import ModelTerms from './ModelTerms.svelte'
  const art = [11, 2, 10, 7, 5, 0, 9, 4, 8, 6, 3, 1]
  const cats = ['All', 'Lessons', 'Guides']
  const options = ['Windows', 'macOS', 'Linux']
  const library = [
    ...lessons.map((l, i) => ({
      name: l.name,
      sub: l.question,
      i,
      cat: 'Lessons',
      icon: 'BookOpen',
      search: l.body + ' ' + l.label,
      open: () => lesson(i)
    })),
    ...guides.map((g, i) => ({
      name: g.name,
      sub: g.description,
      i,
      cat: 'Guides',
      icon: g.icon,
      search: g.steps.map((s) => s[0]).join(' '),
      open: () => guide(i)
    }))
  ]
  let filtered = $derived(
    library.filter(
      (e) =>
        (ui.studyTab === 'All' || e.cat === ui.studyTab) &&
        [e.name, e.sub, e.search].join(' ').toLowerCase().includes(ui.studyQuery.toLowerCase().trim())
    )
  )
  let choices = $derived(
    filtered.map((e) => ({ label: e.name, detail: e.sub, group: e.cat, icon: e.icon, pick: e.open }))
  )
  let idx = $derived(ui.lesson)
  let topic = $derived(lessons[idx])
  let val = $derived(ui.sliders[idx] ?? topic.initial)
  let picked = $derived(ui.answers[idx])
  let solved = $derived(picked === topic.correct)
  let done = $derived(prefs.completed.length)
  let manual = $derived(guides[ui.guide])
  let step = $derived(manual.steps[ui.step])
  let os = $derived(ui.guideOS || (options.includes(primaryOS()) ? primaryOS() : 'Windows'))
  let models = $derived(ui.models.filter((m) => m.source))
  let chosen = $derived(models.find((model) => model.tag === ui.guideModel))
  let ready = $derived(
    !!(
      ui.online &&
      chosen?.local &&
      chosen.digest &&
      !chosen.changed &&
      !chosen.problem &&
      !ui.readingsStale &&
      !ui.checkingModels
    )
  )
  let canCreate = $derived(
    ready &&
      !ui.models.some(
        (model) => model.local && ['my-local-variant', 'my-local-variant:latest'].includes(model.tag)
      )
  )
  let current = $state<HTMLElement>()
  function check(n: number) {
    ui.answers[idx] = n
    if (n === topic.correct && !prefs.completed.includes(idx)) prefs.completed.push(idx)
  }
  function next(i: number) {
    ui.lesson = i
    tick().then(() => {
      document.querySelector<HTMLElement>('#routeTitle')?.focus()
      window.scrollTo(0, 0)
    })
  }
  function jump(n: number) {
    ui.step = n
    tick().then(() => {
      current?.focus({ preventScroll: true })
      const y = current?.getBoundingClientRect()?.y
      if (y !== undefined && (y < 20 || y + 315 > innerHeight))
        current?.scrollIntoView({ block: 'start', behavior: motionOff() ? 'instant' : 'smooth' })
    })
  }
  function command(key: string) {
    if (key === 'checksum') {
      const file = os === 'Windows' && ui.guide === 5 ? 'Meridian-Windows-x64-test.zip' : 'file-to-check'
      if (os === 'Windows') return "Get-FileHash -LiteralPath '.\\" + file + "' -Algorithm SHA256"
      return (os === 'macOS' ? 'shasum -a 256' : 'sha256sum') + " -- './" + file + "'"
    }
    if (key === 'file' && chosen) return 'FROM ' + chosen.tag + '\nPARAMETER temperature 0.3'
    if (key === 'pull' && chosen) return 'ollama pull ' + chosen.tag
    return key
  }
  async function copy(code: string) {
    try {
      await navigator.clipboard.writeText(code)
      toast('Copied as plain text. Review before running.')
    } catch {
      toast('Clipboard access is unavailable. Select and copy the text manually.')
    }
  }
</script>

{#snippet external(resource: Destination, name: string)}
  <div>
    <button class="link" onclick={() => visit(resource)}>{name}<ArrowUpRight size={17} /></button>
  </div>
{/snippet}
{#if ui.route === 'learn'}
  <div class="stack learning">
    <section class="card hero">
      <div class="group">
        <h2>Local AI, explained.</h2>
        <p class="copy">Explore 12 interactive lessons and six practical guides.</p>
        <div class="row">
          <progress value={done} max="12" aria-label="Lessons completed"></progress><span class="small">
            {done} of 12 complete
          </span>
        </div>
      </div>
      <div class="float" aria-hidden="true">
        <i></i><i></i><img src={object(5)} alt="" class="book" /><img
          src={object(1)}
          alt=""
          class="pen"
        /><img src={object(4)} alt="" class="piece" />
      </div>
    </section>
    <div class="split course-tools">
      <div class="segment" role="group" aria-label="Learning material">
        {#each cats as cat}<button aria-pressed={cat === ui.studyTab} onclick={() => (ui.studyTab = cat)}>
            {cat}
          </button>{/each}
      </div>
      <Finder title="Search lessons and guides" bind:value={ui.studyQuery} {choices} />
    </div>
    {#each ['Lessons', 'Guides'] as cat}
      {const items = $derived(filtered.filter((x) => x.cat === cat))}
      {#if items.length}
        <div class="section-title split">
          <h2>{cat}</h2>
          <small>{items.length} {cat === 'Lessons' ? 'interactive lessons' : 'step-by-step guides'}</small>
        </div>
        <div class="course-list">
          {#each items as item}
            {const completed = $derived(item.cat === 'Lessons' && prefs.completed.includes(item.i))}
            <button class="card tile" onclick={item.open} data-focus={'course-' + cat + item.i}>
              <span class="tile-top">
                {#if cat === 'Lessons'}<img src={object(art[item.i])} alt="" width="58" />
                {:else}<span class="badge"><Icon name={item.icon} size={24} /></span>{/if}
                {#if completed}<span class="pill good"><Check size={14} />Complete</span>
                {:else}<span class="small">
                    {cat === 'Lessons'
                      ? 'Lesson ' + String(item.i + 1).padStart(2, '0')
                      : guides[item.i].steps.length + ' steps'}
                  </span>{/if}
              </span>
              <span class="group tight"><strong>{item.name}</strong><small>{item.sub}</small></span>
              <span class="course-arrow"><ArrowUpRight size={17} /></span>
            </button>
          {/each}
        </div>
      {/if}
    {/each}
    {#if !filtered.length}<div class="empty card">
        <img src={object(3)} alt="" />
        <h2>No matches</h2>
        <button
          class="secondary"
          onclick={() => {
            ui.studyQuery = ''
            ui.studyTab = 'All'
          }}
        >
          Reset search
        </button>
      </div>{/if}
  </div>
{:else if ui.route === 'lesson'}
  {#key idx}
    <div class="stack learning module">
      <section class="card stack">
        <div class="row heading">
          <img src={object(art[idx])} width="67" alt="" />
          <div class="group tight">
            <small>Lesson {idx + 1} of 12</small>
            <h2>{topic.name}</h2>
          </div>
        </div>
        <div class="grid lesson-body">
          <div class="stack explanation">
            <h3>{topic.question}</h3>
            <p class="copy">{topic.body}</p>
            <div class="group topline">
              <div class="split">
                <label for="slider">{topic.label}</label><span class="pill lilac">
                  {idx === 0 ? (val ? 'Cloud' : 'Local') : idx === 11 ? (val ? 'Yes' : 'No') : number(val)}
                </span>
              </div>
              <input
                id="slider"
                type="range"
                min={topic.min}
                max={topic.max}
                step={topic.step}
                value={val}
                oninput={(e) => (ui.sliders[idx] = Number(e.currentTarget.value))}
              />
              <div class="split">
                <span class="small">Concept illustration</span><button
                  class="link"
                  onclick={() => (ui.sliders[idx] = topic.initial)}
                >
                  <RotateCcw size={15} />Reset
                </button>
              </div>
            </div>
          </div>
          <div class="teaching"><LessonArt index={idx} value={val} /></div>
        </div>
      </section>
      <section class="card stack">
        <div class="split">
          <h3>{topic.quiz}</h3>
          {#if solved}<span class="pill good"><Check size={15} />Complete</span>{/if}
        </div>
        <div class="quiz">
          {#each topic.choices as answer, j}
            <button
              class={['secondary', { right: solved && picked === j, wrong: !solved && picked === j }]}
              aria-pressed={picked === j}
              onclick={() => check(j)}
            >
              <span>{String.fromCharCode(65 + j)}</span>{answer}
            </button>
          {/each}
        </div>
        {#if picked != null}<p class={['callout', { warn: !solved }]} role="status">
            {solved ? 'Correct. ' : 'Try again. '}{topic.reason}
          </p>{/if}
      </section>
      <div class="split">
        {#if idx > 0}<button class="secondary" onclick={() => next(idx - 1)}>
            <ArrowLeft size={17} />Previous
          </button>{:else}<span></span>{/if}
        {#if idx + 1 < lessons.length}<button class="primary" onclick={() => next(idx + 1)}>
            Next lesson <ArrowRight size={18} />
          </button>{:else}<button class="primary" onclick={() => go('learn')}>
            Learning Hub <ArrowRight size={18} />
          </button>{/if}
      </div>
    </div>
  {/key}
{:else}
  <div class="stack learning">
    <section class="card group">
      <div class="row heading">
        <span class="badge"><Icon name={manual.icon} size={25} /></span>
        <div class="group tight">
          <h2>{manual.name}</h2>
          <p class="copy">{manual.description}</p>
        </div>
      </div>
      {#if [0, 4, 5].includes(ui.guide)}
        <div class="wrap">
          <span class="small">Instructions for</span>
          <div class="segment" role="group" aria-label="Operating system">
            {#each options as key}<button aria-pressed={os === key} onclick={() => (ui.guideOS = key)}>
                {key}
              </button>{/each}
          </div>
        </div>
      {:else if [1, 3].includes(ui.guide)}
        <label class="picker">
          Model variant<select bind:value={ui.guideModel}>
            {#if !chosen}<option disabled value={ui.guideModel}>Choose an available variant</option>{/if}
            {#each models as m}<option value={m.tag}>{m.tag} · {modelSize(m)}</option>{/each}
          </select>
        </label>
      {/if}
    </section>
    <div class="manual grid">
      <nav class="card group sequence" aria-label="Guide steps">
        {#each manual.steps as s, i}
          <button class="row" aria-current={ui.step === i ? 'step' : undefined} onclick={() => jump(i)}>
            <span>{i + 1}</span>{s[0]}
          </button>
        {/each}
      </nav>
      <section class="card stack current-step" bind:this={current} tabindex="-1">
        {#key ui.step}
          <div class="stack content">
            <small>Step {ui.step + 1} of {manual.steps.length}</small>
            <h2>{step[0]}</h2>
            <p>{step[1]}</p>
            {#if [1, 3].includes(ui.guide) && !chosen}
              <p class="callout warn">
                This variant is no longer listed. Choose a variant above to continue.
              </p>
            {:else if step[2] === 'download'}
              {@render external({ site: 'ollama' }, 'Choose Ollama for ' + os)}{@render external(
                { site: 'ollama_license' },
                'Ollama licence'
              )}
            {:else if step[2] === 'platform'}
              <p class="pad">
                {os === 'Windows'
                  ? 'Ollama lists Windows 10 22H2 or newer. Check the publisher of OllamaSetup.exe in Windows. Open Ollama from Start. If you need to uninstall, use Installed apps in Settings.'
                  : os === 'macOS'
                    ? 'Ollama lists macOS Sonoma 14 or newer. Move the verified app to Applications and start it there. Review any system prompts. To remove it, quit Ollama and follow the publisher’s macOS uninstall steps.'
                    : 'Match the Linux package to your architecture and drivers. Read the official setup steps before granting administrator access. To undo a system installation, follow the matching service and package removal steps.'}
              </p>
              <p>Back up your model store first. Removing application data can erase local models.</p>
              {@render external({ site: 'ollama' }, 'Read official instructions')}
            {:else if step[2] === 'package'}
              <p class="pad">
                {os === 'Windows'
                  ? 'For a verified Windows test ZIP, use Extract All. Keep resources next to Meridian.exe. Check that the app says Windows test build before using it.'
                  : os === 'macOS'
                    ? 'Use a build for your processor. Check the developer identity and Gatekeeper results before opening the application bundle.'
                    : 'Match the build to your Linux distribution and architecture. Verify its origin before granting execute permission. Run the application as a normal user.'}
              </p>
            {:else if step[2] === 'model' && chosen}
              <p class="pad">{chosen.name} · {chosen.tag} · {chosen.quant} · {modelSize(chosen)}</p>
              {#if chosen.changed || chosen.problem}
                <p class="callout warn">
                  The local identity needs review. Confirm the publisher, digest and licence of your
                  installed model separately.
                </p>
              {:else}
                <ModelTerms model={chosen} />
              {/if}
              {@render external({ site: 'model', tag: chosen.tag }, 'Check current model terms')}
            {:else if step[2] === 'library'}
              <div>
                <button class="primary" onclick={() => browse(-1, ui.guide === 1 ? chosen?.tag : '')}>
                  View in Model Library <ArrowRight size={18} />
                </button>
              </div>
            {:else if step[2] === 'test' && chosen}
              {#if !ready}<p class="callout">
                  Connect and refresh Model Library to confirm this exact variant before testing.
                </p>{/if}
              <div>
                <button
                  class="primary"
                  disabled={!ready}
                  onclick={() => {
                    if (!chosen || !ready) return
                    selectMode('quick')
                    labFor(chosen.tag)
                  }}
                >
                  Set up Quick Check <ArrowRight size={18} />
                </button>
              </div>
            {:else if step[2] === 'connect'}
              <div>
                <button class="primary" onclick={() => openDialog(ui.online ? 'runtime' : 'setup')}>
                  {ui.online ? 'Connection details' : 'Connect Ollama'}
                </button>
              </div>
            {:else if step[2] === 'support'}
              <div>
                <button class="link" onclick={() => readDoc('help')}>
                  Help & support <ArrowRight size={17} />
                </button>
              </div>
            {:else if step[2] === 'import'}{@render external(
                { site: 'model_import' },
                'Supported import formats'
              )}
            {:else if step[2] === 'releases'}{@render external({ site: 'releases' }, 'Project releases')}
            {:else if step[2] === 'pull' && (chosen?.local || ui.jobs || ui.checkingModels || ui.readingsStale)}
              <p class="callout">
                {chosen?.local
                  ? 'This tag is already present. Verify its identity before deciding whether to replace it.'
                  : 'Wait for operations to finish and refresh the library before downloading.'}
              </p>
            {:else if ui.guide === 3 && step[2]?.startsWith('ollama create') && !canCreate}
              <p class="callout">
                Confirm the installed base and check that my-local-variant is unused. Connect and refresh
                Model Library before creating a new entry.
              </p>
            {:else if step[2]}
              {const sample = $derived(command(step[2]))}
              {#if step[2] === 'checksum'}
                <p>
                  Open {os === 'Windows' ? 'PowerShell' : 'a terminal'} in the file’s folder. Replace the name
                  inside the quotes with the actual file name. Compare all 64 characters of the SHA-256 hash with
                  a trusted value. This command only reads the file.
                </p>
              {/if}
              <div class="pad group">
                <code>{sample}</code>
                <div>
                  <button class="link" onclick={() => copy(sample)}><Copy size={16} />Copy text</button>
                </div>
              </div>
              {#if step[2] === 'file'}{@render external({ site: 'model_file' }, 'Modelfile reference')}{/if}
              {#if step[2] === 'pull' && chosen}<ModelTerms model={chosen} />{@render external(
                  { site: 'model', tag: chosen.tag },
                  'Check source and terms before downloading'
                )}{/if}
            {/if}
          </div>
        {/key}
        <div class="split topline">
          <button class="quiet" onclick={() => (ui.step ? jump(ui.step - 1) : back())}>
            <ArrowLeft size={17} />Back
          </button>
          {#if ui.step + 1 < manual.steps.length}<button class="primary" onclick={() => jump(ui.step + 1)}>
              Next step <ArrowRight size={17} />
            </button>
          {:else}<button class="primary" onclick={back}>Done <Check size={17} /></button>{/if}
        </div>
      </section>
    </div>
  </div>
{/if}

<style>
  .learning {
    container: learn / inline-size;
  }
  .hero {
    background: linear-gradient(112deg, var(--paper), var(--tint));
    position: relative;
    overflow: hidden;
    isolation: isolate;
    min-height: clamp(172px, 17cqw, 248px);
    display: flex;
    align-items: center;
    padding: clamp(23px, 3.3cqw, 53px);
    border-radius: 29px;
  }
  .hero .group {
    gap: 12px;
    max-width: 65%;
  }
  .hero h2 {
    font-size: clamp(31px, 3.82cqw, 59px);
    letter-spacing: -0.043em;
    font-weight: 588;
  }
  .hero p {
    font-size: clamp(16px, 1.79cqw, 23px);
  }
  .hero .row {
    margin-top: 7px;
    gap: 14px;
  }
  .hero .row progress {
    width: min(194px, 45%);
    background: var(--border);
  }
  .float {
    pointer-events: none;
    width: 36%;
    height: 100%;
    right: 3.3%;
    top: 0;
    position: absolute;
    z-index: -1;
  }
  .float img,
  .float i {
    position: absolute;
    filter: drop-shadow(0 13px 10px #7032be1f);
  }
  .float .book {
    width: 38%;
    top: 9%;
    left: 29%;
    animation: levitate 5s ease-in-out infinite;
  }
  .float .pen {
    width: 24%;
    top: 34%;
    left: 70%;
    animation: levitate 6s ease-in-out -2.7s infinite;
  }
  .float .piece {
    width: 18%;
    left: 6%;
    top: 28%;
    animation: levitate 7s ease-in-out -1.55s infinite;
  }
  .float i {
    width: 115%;
    height: 60%;
    left: -6%;
    top: 17%;
    border-radius: 50%;
    border: 1px solid #9959d83d;
    transform: rotate(-18deg);
  }
  .float i + i {
    height: 94%;
    top: 0;
    border-color: #a47cce2b;
    width: 137%;
    left: -17%;
  }
  @keyframes levitate {
    0%,
    100% {
      transform: translateY(3%) rotate(-5deg);
    }
    50% {
      transform: translateY(-3%) rotate(2deg);
    }
  }
  .course-tools :global(.finder) {
    max-width: 391px;
  }
  .course-tools .segment {
    background: var(--press);
  }
  .course-tools .segment button {
    min-width: 84px;
    min-height: 39px;
  }
  .section-title {
    margin-top: 5px;
  }
  .course-list {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: var(--gap);
  }
  .tile {
    display: grid;
    grid-template-columns: 1fr;
    gap: 22px;
    text-align: left;
    align-content: start;
    position: relative;
    min-height: 202px;
    padding: clamp(21px, 2.1cqw, 36px);
  }
  .tile-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .tile .badge {
    width: 52px;
    height: 52px;
    border-radius: 17px;
  }
  .tile img {
    filter: drop-shadow(0 5px 5px #64489121);
    transition: transform 0.47s var(--ease);
  }
  .tile:hover {
    border-color: var(--accent);
    box-shadow: var(--shadowUp);
    transform: translateY(-3px);
  }
  .tile:hover img {
    transform: rotate(-8deg) translateY(-2px);
  }
  .tile strong {
    font-size: clamp(18px, 1.75cqw, 24px);
    letter-spacing: -0.026em;
  }
  .tile small {
    font-weight: 418;
    font-size: 15px;
    max-width: 89%;
  }
  .tile .small {
    font-size: 14px;
    font-weight: 476;
  }
  .tile .group {
    padding-right: 7px;
  }
  .course-arrow {
    position: absolute;
    right: 17px;
    bottom: 15px;
    color: var(--muted);
  }
  .module,
  .content {
    animation: appear 0.38s var(--ease);
  }
  .module .heading img {
    filter: drop-shadow(0 7px 7px #54185c1c);
  }
  .heading {
    gap: 19px;
  }
  .heading h2,
  .explanation h3 {
    font-size: clamp(26px, 2.45cqw, 36px);
  }
  .explanation h3 {
    margin-top: 7px;
  }
  .explanation p,
  .content p {
    font-size: clamp(17px, 1.71cqw, 21px);
    line-height: 1.55;
  }
  .explanation,
  .teaching {
    padding: clamp(18px, 2.2cqw, 44px);
  }
  .explanation {
    padding-left: 0;
  }
  .teaching {
    background: radial-gradient(ellipse at 42% 0%, var(--tint), var(--well));
    border-radius: 22px;
    display: grid;
    place-items: center;
    min-height: 270px;
    align-self: stretch;
  }
  .quiz {
    display: flex;
    flex-wrap: wrap;
    gap: 11px;
  }
  .quiz button {
    justify-content: flex-start;
    flex: 1 1 173px;
    text-align: left;
    padding-inline: 14px;
    gap: 11px;
  }
  .quiz button span,
  .sequence span {
    background: var(--well);
    color: var(--copy);
    display: grid;
    place-items: center;
    flex-shrink: 0;
    border-radius: 11px;
    width: 33px;
    height: 33px;
  }
  .quiz .right,
  .quiz .right span {
    background: var(--ok-bg);
    border-color: var(--ok);
    color: var(--ok);
  }
  .quiz .wrong,
  .quiz .wrong span {
    background: var(--warn-bg);
    border-color: var(--warn);
    color: var(--warn);
  }
  .picker {
    max-width: 405px;
  }
  .manual {
    grid-template-columns: 1fr 2.2fr;
  }
  .sequence {
    gap: 7px;
    padding: 14px;
  }
  .sequence button {
    text-align: left;
    justify-content: flex-start;
    gap: 11px;
    font-size: 15px;
    line-height: 1.39;
    padding: 10px;
    font-weight: 479;
  }
  .sequence button:hover {
    background: var(--well);
  }
  .sequence button[aria-current] {
    background: var(--tint);
    color: var(--violet);
    font-weight: 564;
  }
  .sequence button[aria-current] span {
    background: var(--fill);
    color: var(--on);
  }
  .current-step {
    align-self: stretch;
    justify-content: space-between;
    outline: 0;
  }
  .content {
    gap: 17px;
  }
  @container learn (max-width:870px) {
    .course-list {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .manual {
      grid-template-columns: 1fr 1.75fr;
    }
    .hero .group {
      max-width: 64%;
    }
  }
  @container learn (max-width:723px) {
    .manual,
    .lesson-body {
      grid-template-columns: 1fr;
    }
    .sequence {
      grid-template-columns: 1fr 1fr;
    }
    .course-tools :global(.finder) {
      max-width: none;
      flex-basis: 100%;
    }
    .course-tools .segment {
      width: 100%;
    }
    .course-list .tile {
      min-height: 169px;
    }
    .explanation {
      padding: 0;
    }
    .hero .group {
      max-width: 72%;
    }
    .float {
      right: -2%;
      top: 16%;
      width: 32%;
    }
    .float i,
    .float .piece {
      display: none;
    }
    .float .book {
      width: 68%;
      left: 3%;
    }
  }
  @container learn (max-width:496px) {
    .course-list {
      grid-template-columns: minmax(0, 1fr);
      gap: 12px;
    }
    .course-list .tile {
      grid-template-columns: 53px 1fr;
      align-items: center;
      gap: 15px;
      min-height: 0;
      padding: 19px 16px;
    }
    .tile img {
      width: 51px;
    }
    .tile-top > .small {
      display: none;
    }
    .tile-top .pill {
      position: absolute;
      bottom: 7px;
      right: 7px;
      width: 24px;
      padding: 5px;
      font-size: 0;
      gap: 0;
      overflow: hidden;
    }
    .course-arrow {
      display: none;
    }
    .tile small {
      max-width: 100%;
      font-size: 14px;
    }
    .sequence {
      grid-template-columns: minmax(0, 1fr);
      gap: 2px;
    }
    .sequence button {
      padding: 6px 10px;
    }
    .heading {
      gap: 14px;
    }
    .heading img {
      width: 50px;
    }
    .hero .group {
      max-width: none;
    }
    .hero h2,
    .hero p {
      max-width: 75%;
    }
    .hero h2 {
      font-size: 29px;
    }
    .float .pen {
      display: none;
    }
    .hero .small {
      font-size: 13px;
    }
    .course-tools .segment button {
      min-width: 0;
    }
  }
</style>
