<script lang="ts">
  import { onMount, tick } from 'svelte'
  import {
    Moon,
    Sun,
    PanelLeft,
    Menu,
    X,
    Search,
    CircleHelp,
    Plug,
    Power,
    LoaderCircle,
    CircleAlert,
    ChevronRight,
    ArrowLeft
  } from '@lucide/svelte'
  import {
    prefs,
    ui,
    icons,
    go,
    back,
    names,
    openDialog,
    osTheme,
    osMotion,
    dark,
    motionOff,
    persist,
    defaultsDirty,
    setTheme,
    readDoc
  } from './store.svelte'
  import Icon from './Icon.svelte'
  import Overview from './Overview.svelte'
  import Library from './Library.svelte'
  import Benchmark from './Benchmark.svelte'
  import Evidence from './Evidence.svelte'
  import Report from './Report.svelte'
  import Learning from './Learning.svelte'
  import Preferences from './Preferences.svelte'
  import Recovery from './Recovery.svelte'
  import Dialogs from './Dialogs.svelte'
  import { initialize, power, stopWatching, watch } from './runtime'
  import { protectDraft } from './bridge'
  import { readingLifetime } from './readings'
  import logo from '../assets/meridian.svg'
  let rail: HTMLElement, navToggle: HTMLButtonElement, timer: ReturnType<typeof setTimeout>
  let command = /Mac|iPhone|iPad/.test(navigator.platform) ? '⌘' : 'Ctrl'
  const future = [
    ['Cloud AI', 'Cloud'],
    ['AI Advisor', 'Sparkles'],
    ['Energy Insights', 'Leaf']
  ]
  function choose(t: string) {
    if (ui.section === t && ui.route === t) {
      ui.drawer = false
      window.scrollTo({ top: 0, behavior: motionOff() ? 'instant' : 'smooth' })
      tick().then(() => document.querySelector<HTMLElement>('#routeTitle')?.focus({ preventScroll: true }))
    } else go(t, false, true)
  }
  function side() {
    const el = document.documentElement
    clearTimeout(timer)
    el.classList.add('size-shift')
    prefs.compact = !prefs.compact
    timer = setTimeout(() => el.classList.remove('size-shift'), 360)
  }
  function drawer(show: boolean) {
    ui.drawer = show
    tick().then(() => {
      ;(show ? rail.querySelector<HTMLElement>('.close-menu') : navToggle)?.focus({ preventScroll: true })
    })
  }
  function keyboard(e: KeyboardEvent) {
    if (ui.modal) return
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault()
      ui.drawer = false
      openDialog('search')
    }
    if (!ui.drawer) return
    if (e.key === 'Escape') {
      e.preventDefault()
      drawer(false)
    }
    if (e.key === 'Tab') {
      const els = Array.from(rail.querySelectorAll<HTMLButtonElement>('button:not([disabled])')).filter(
        (el) => el.offsetWidth
      )
      if (e.shiftKey && document.activeElement === els[0]) {
        e.preventDefault()
        els.at(-1)?.focus()
      } else if (!e.shiftKey && document.activeElement === els.at(-1)) {
        e.preventDefault()
        els[0].focus()
      }
    }
  }

  onMount(() => {
    const narrow = matchMedia('(max-width:940px)')
    const update = () => {
      ui.theme = osTheme.matches
      ui.reduce = osMotion.matches
      ui.drawer = false
    }
    const list = [osTheme, osMotion, narrow]
    list.forEach((m) => m.addEventListener('change', update))
    initialize()
    return () => {
      stopWatching()
      list.forEach((m) => m.removeEventListener('change', update))
    }
  })
  $effect(() => {
    const root = document.documentElement
    root.classList.toggle('dark', dark())
    root.classList.toggle('still', motionOff())
    root.classList.toggle('compact', prefs.compact)
    root.classList.toggle('drawer-open', ui.drawer)
  })
  $effect(() => persist())
  $effect(() => {
    const observed = ui.device?.observed_at
    const remaining = readingLifetime(observed)
    if (!remaining) {
      ui.readingsStale = true
      return
    }
    // A resumed window may have missed its timer. Neither focus nor a clock
    // correction can extend the original deadline or revive an old reading.
    const timer = setTimeout(() => {
      ui.readingsStale = true
    }, remaining)
    const check = () => {
      if (!readingLifetime(observed)) ui.readingsStale = true
    }
    window.addEventListener('focus', check)
    document.addEventListener('visibilitychange', check)
    return () => {
      clearTimeout(timer)
      window.removeEventListener('focus', check)
      document.removeEventListener('visibilitychange', check)
    }
  })
  let hasDraft = $derived(
    defaultsDirty() ||
      !!ui.lab.draft ||
      ui.lab.custom.length > 0 ||
      ui.lab.preview.length > 0 ||
      ui.lab.reading ||
      ui.modal === 'rename' ||
      ui.modal === 'saveComparison'
  )
  $effect(() => {
    let active = true
    protectDraft(hasDraft).then(
      () => {
        if (active) ui.draftWarning = false
      },
      () => {
        if (active) ui.draftWarning = true
      }
    )
    return () => {
      active = false
    }
  })
  $effect(() => {
    if (ui.bootError) tick().then(() => document.getElementById('worker-retry')?.focus())
  })
  let toggle = $derived(dark() ? 'Use light theme' : 'Use dark theme')
  let action = $derived(
    ui.jobs?.owned
      ? 'Stop active operation and disconnect'
      : ui.online
        ? 'Stop Meridian'
        : ui.stopped
          ? 'Start Meridian'
          : ui.fault
            ? 'Retry connection'
            : 'Connect Ollama'
  )
</script>

<svelte:window onkeydown={keyboard} />
<svelte:head>
  <title
    >{names[ui.route]} · Meridian Inference Lab{ui.windowsValidation ? ' - Windows test build' : ''}</title
  >
</svelte:head>
{#snippet item(key: string)}
  <button
    class="rail-action"
    data-focus={'nav-' + key}
    aria-current={ui.section === key ? 'page' : undefined}
    aria-label={names[key]}
    title={prefs.compact ? names[key] : undefined}
    onclick={() => choose(key)}
  >
    <Icon name={icons[key]} stroke={ui.section === key ? 2.16 : 1.75} size={21} /><span>{names[key]}</span>
  </button>
{/snippet}
<a href="#main" class="skip" inert={ui.drawer}>Skip to content</a>
{#if ui.drawer}<button
    tabindex="-1"
    aria-label="Dismiss navigation"
    class="scrim"
    onclick={() => drawer(false)}
  ></button>{/if}
<aside id="rail" bind:this={rail} aria-label="Workspace navigation">
  <div class="brand-row">
    <button
      class="brand"
      title="Meridian overview"
      aria-label={prefs.compact ? 'Meridian overview' : undefined}
      onclick={() => choose('home')}
    >
      <img src={logo} alt="" /><span>Meridian <small>INFERENCE LAB</small></span><span class="sr">
        overview
      </span>
    </button><button
      class="icon close-menu mobile"
      aria-label="Close navigation"
      onclick={() => drawer(false)}
    >
      <X />
    </button>
  </div>
  <div class="group-label">Local AI</div>
  <nav aria-label="Local AI">
    {#each ['home', 'library', 'lab', 'results', 'compare'] as key}
      {@render item(key)}
    {/each}
  </nav>
  <div class="next-features">
    {#each future as [label, glyph]}
      <div class="rail-action soon" title={label + ' · Coming soon'}>
        <Icon name={glyph} /><span>{label}</span><small>Soon</small>
      </div>
    {/each}
  </div>
  <div class="utility">
    {@render item('learn')}
    {@render item('settings')}
  </div>
  <div class="runtime">
    <button
      class="run-state"
      disabled={!ui.ready}
      title={ui.online ? 'Connection details' : 'Set up local AI'}
      onclick={() => (ui.jobs ? go('work', true) : openDialog(ui.online ? 'runtime' : 'setup'))}
    >
      <span class={['dot', { ok: ui.online, busy: ui.connecting || !!ui.jobs }]}></span>
      {ui.jobs
        ? !ui.jobs.owned
          ? 'Checking activity'
          : 'In progress'
        : ui.connecting
          ? 'Connecting'
          : ui.online
            ? 'Connected'
            : ui.stopped
              ? 'Stopped'
              : 'Not connected'}
    </button>
    <button
      class="icon power"
      aria-label={action}
      title={action}
      disabled={!ui.ready || ui.connecting || ui.working}
      onclick={power}
    >
      {#if ui.online || ui.stopped}<Power size={19} />{:else}<Plug size={20} />{/if}
    </button>
  </div>
</aside>
<main id="main" tabindex="-1" inert={ui.drawer}>
  <div class="page">
    <header class="top">
      <div class="row heading">
        <button
          class="icon desktop sidebar-toggle"
          title={prefs.compact ? 'Expand sidebar' : 'Collapse sidebar'}
          aria-label={prefs.compact ? 'Expand sidebar' : 'Collapse sidebar'}
          aria-controls="rail"
          aria-expanded={!prefs.compact}
          onclick={side}
        >
          <PanelLeft size={22} />
        </button>
        <button
          class="icon mobile"
          aria-label="Open navigation"
          aria-controls="rail"
          aria-expanded={ui.drawer}
          bind:this={navToggle}
          onclick={() => drawer(true)}
        >
          <Menu size={23} />
        </button>
        <h1 tabindex="-1" id="routeTitle">
          {#if ui.route === 'home'}<span class="mobile word">
              <img src={logo} alt="" />Meridian
            </span>{/if}<span class={{ 'home-title': ui.route === 'home' }}>{names[ui.route]}</span>
        </h1>
      </div>
      <div class="row controls">
        <button
          class="search-trigger"
          aria-label="Search Meridian"
          aria-keyshortcuts="Control+k Meta+k"
          onclick={() => openDialog('search')}
        >
          <Search size={18} /><span>Search Meridian</span><kbd
            aria-hidden="true"
            data-shortcut={command + ' K'}
          ></kbd>
        </button>
        <button
          class="icon"
          aria-label={toggle}
          title={toggle}
          onclick={(e) => setTheme(dark() ? 'light' : 'dark', e.currentTarget)}
        >
          {#if dark()}<Sun />{:else}<Moon />{/if}
        </button>
        <button
          class="icon"
          title="Help & support"
          aria-label="Help and support"
          onclick={() => readDoc('help')}
        >
          <CircleHelp />
        </button>
      </div>
    </header>
    {#if ui.windowsValidation}
      <p class="callout">
        <strong>Windows test build</strong> · Your test history is separate. This build uses your installed Ollama.
      </p>
    {/if}
    {#if ui.prefWriteFailed}<div class="callout warn split" role="alert">
        <span>
          Preferences could not be saved. Changes apply in this window. Check available storage and access
          before closing. Benchmark history is stored separately.
        </span>
        <button class="link" onclick={persist}>Retry saving preferences</button>
      </div>
    {:else if ui.prefWarning}<div class="callout warn" role="status">
        Some preferences could not be restored. Check your defaults before starting a test. Your benchmark
        history is stored separately.
      </div>{/if}
    {#if ui.draftWarning && hasDraft}
      <p class="callout warn" role="alert">
        Meridian couldn’t enable a close warning. Keep this window open until you’ve finished with your
        draft.
      </p>
    {/if}
    {#if ui.bootError}
      <section class="card group" role="alert">
        <h2>
          {ui.workerLost
            ? 'The local worker stopped responding'
            : 'Meridian couldn’t open the local worker'}
        </h2>
        <p>{ui.bootError}</p>
        {#if ui.workerLost}
          <p>
            Reopen local history to check what was saved. Your test settings and custom prompts are still in
            this window. No operation will be repeated automatically.
          </p>
        {/if}
        <div class="wrap">
          <button id="worker-retry" class="primary" onclick={initialize}>
            {ui.workerLost ? 'Reopen local history' : 'Try again'}
          </button><button class="secondary" onclick={() => readDoc('help')}> Get help </button>
        </div>
      </section>
      <Recovery />
    {:else if !ui.ready}
      <p role="status" class="row"><LoaderCircle class="spin" />Opening Meridian…</p>
    {:else}
      {#if ui.problem && !ui.modal}<div class="callout error" role="alert">
          {ui.problem}<button class="link" onclick={() => (ui.problem = '')}>Dismiss</button>
        </div>{/if}
      {#if ui.pollError}<div class="callout warn" role="alert">
          {ui.pollError}<button class="link" onclick={watch}>Check progress</button>
        </div>{/if}
      {#if ui.jobs && ui.route !== 'work'}
        <button class="active-task" onclick={() => go('work', true)}>
          {#if ui.activity.run?.storage_pending}
            <CircleAlert size={19} /><span>Benchmark stopped · status not saved</span>
          {:else}
            <LoaderCircle class="spin" size={19} /><span>
              {ui.jobs.model} · {ui.jobs.owned ? ui.jobs.label : 'Checking saved activity'}
            </span>
          {/if}
          <span class="link">
            View progress <ChevronRight size={17} />
          </span>
        </button>
      {/if}
      {#if ui.stopped && !ui.jobs}<div class="callout split">
          <span>Meridian is disconnected. Your work is still here.</span><button
            class="link"
            onclick={power}
          >
            Reconnect
          </button>
        </div>{/if}
      {#key ui.route}
        <div class="screen">
          {#if ['lesson', 'guide', 'work', 'details', 'report'].includes(ui.route)}<button
              class="link back"
              onclick={back}
            >
              <ArrowLeft size={18} />Back
            </button>{/if}
          {#if ui.route === 'home'}<Overview />
          {:else if ui.route === 'library'}<Library />
          {:else if ['lab', 'work'].includes(ui.route)}<Benchmark />
          {:else if ui.route === 'report' && ui.reportSource}<Report source={ui.reportSource} />
          {:else if ['results', 'compare', 'details'].includes(ui.route)}<Evidence />
          {:else if ['learn', 'guide', 'lesson'].includes(ui.route)}<Learning />
          {:else if ui.route === 'settings'}<Preferences />{/if}
        </div>
      {/key}
    {/if}
  </div>
</main>
<Dialogs />
<div role="status" aria-live="polite" class={['toast', { raised: !!ui.notice }]}>{ui.notice}</div>
