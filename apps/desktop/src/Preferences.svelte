<script lang="ts">
  import { Monitor, Sun, Moon, ChevronRight, ArrowUpRight } from '@lucide/svelte'
  import {
    ui,
    prefs,
    setTheme,
    openDialog,
    readDoc,
    preferenceFeedback,
    primaryOS,
    defaultsDirty,
    guide
  } from './store.svelte'
  import Recovery from './Recovery.svelte'
  import { documents } from './documents'
  import { call, message } from './bridge'
  import { power, refresh, external } from './runtime'
  import { valid } from './preferences'
  import { verifiedChoice } from './inventory'
  import Parameters from './Parameters.svelte'
  import Icon from './Icon.svelte'
  import logo from '../assets/meridian.svg'
  const sections = [
    ['Appearance', 'Palette'],
    ['Local AI', 'Cpu'],
    ['Test defaults', 'SlidersHorizontal'],
    ['Privacy and data', 'ShieldCheck'],
    ['Recovery and updates', 'RefreshCw'],
    ['About Meridian', 'Info']
  ]
  const themes = [
    ['system', 'System', Monitor],
    ['light', 'Light', Sun],
    ['dark', 'Dark', Moon]
  ] as const
  let counts = $state<{ runs: number; comparisons: number }>()
  let issue = $state('')
  const activeJob = $derived(ui.jobs?.id)
  $effect(() => {
    if (ui.setting !== 'Privacy and data') return
    const active = activeJob
    let current = true
    counts = undefined
    issue = ''
    const order = 'newest'
    void Promise.all([
      call('history', { query: '', offset: 0 }),
      call('comparisons', { query: '', offset: 0, order })
    ])
      .then(([runs, comparisons]) => {
        if (current) counts = { runs: runs.total, comparisons: comparisons.total }
      })
      .catch((e) => {
        if (current) issue = message(e)
      })
    return () => {
      current = false
    }
  })
  let selected = $derived(verifiedChoice(ui.inventory, prefs.defaultModel, prefs.defaultDigest))
  function prefer(tag: string) {
    const model = ui.inventory.find((m) => m.tag === tag)
    prefs.defaultModel = tag
    prefs.defaultDigest = model?.digest || ''
    void preferenceFeedback(tag ? 'Preferred model saved.' : 'Automatic selection restored.')
  }
  function save() {
    if (!valid(ui.defaultsDraft)) return
    prefs.config = { ...ui.defaultsDraft }
    void preferenceFeedback('Defaults saved for new sessions. Your current test is unchanged.')
  }
</script>

<div class="settings">
  <nav class="group card" aria-label="Settings sections">
    {#each sections as [label, icon]}
      <button
        class="rail-action"
        aria-current={ui.setting === label ? 'page' : undefined}
        onclick={() => (ui.setting = label)}
      >
        <Icon name={icon} />{label}
      </button>
    {/each}
  </nav>
  <div class="stack">
    {#if ui.setting === 'Appearance'}
      <section class="card stack">
        <h2>Appearance</h2>
        <div class="themes">
          {#each themes as [mode, name, Glyph]}
            <button
              class="group"
              aria-pressed={prefs.theme === mode}
              onclick={(e) => setTheme(mode, e.currentTarget)}
            >
              <span class={'swatch ' + mode}><i></i><b></b></span><span class="row">
                <Glyph size={18} />{name}
              </span>
            </button>
          {/each}
        </div>
        <label class="check topline">
          <input type="checkbox" bind:checked={prefs.quiet} /><span>
            Reduce motion<small>
              {ui.reduce
                ? 'Your system already requests reduced motion.'
                : 'Pause the landscape and minimise transitions.'}
            </small>
          </span>
        </label>
        <label class="check">
          <input type="checkbox" bind:checked={prefs.compact} /><span>
            Compact sidebar<small>Show navigation icons only on larger screens.</small>
          </span>
        </label>
      </section>
    {:else if ui.setting === 'Local AI'}
      <section class="card stack">
        <h2>Local AI</h2>
        <div class="pad group">
          <div class="split">
            <strong>{ui.online ? 'Ollama ' + ui.version : 'Not connected'}</strong>
            <button class="secondary" onclick={power} disabled={ui.connecting || ui.working}>
              {ui.online ? 'Stop Meridian' : ui.fault ? 'Retry' : 'Connect Ollama'}
            </button>
          </div>
          <code>127.0.0.1:11434</code><small>
            Meridian connects to your existing local service. Stop leaves Ollama running.
          </small>
        </div>
        <label>
          Preferred model<select
            aria-label="Preferred model"
            value={selected?.tag || ''}
            onchange={(e) => prefer(e.currentTarget.value)}
            disabled={!ui.online || ui.checkingModels}
          >
            <option value="">
              {prefs.defaultModel && !selected ? 'Preferred model unavailable' : 'Automatic selection'}
            </option>
            {#each ui.inventory as model}<option value={model.tag} disabled={!!model.problem}>
                {model.name}{model.name === model.tag ? '' : ' · ' + model.tag}
              </option>{/each}
          </select><small>
            The preference is used on the next connection if the installed digest still matches.
          </small>
        </label>
        {#if ui.online && ui.readingsStale}
          <p class="callout warn" role="status">
            Refresh inventory to check which models are still available.
          </p>
        {/if}
        {#if prefs.defaultModel && !selected}
          <div class="group tight">
            <p class="callout warn">
              The preferred model could not be verified. Meridian will wait for your choice.
            </p>
            <button class="link left" disabled={ui.checkingModels} onclick={() => prefer('')}>
              Clear preference
            </button>
          </div>
        {/if}
        <div class="split">
          <button class="link" onclick={() => openDialog('device')}>
            Your device<ChevronRight size={16} />
          </button><button
            class="secondary"
            disabled={!ui.online || ui.checkingModels || ui.working || !!ui.jobs}
            onclick={refresh}
          >
            Refresh inventory
          </button>
        </div>
      </section>
    {:else if ui.setting === 'Test defaults'}
      <section class="card stack">
        <h2>Test defaults</h2>
        <p class="copy">Adjust future sessions. The current test keeps its own settings.</p>
        <Parameters bind:p={ui.defaultsDraft} forSettings />
        {#if defaultsDirty()}<p role="status" class="small">
            Unsaved changes stay in this window until you save or discard them.
          </p>{/if}
        <div class="actions">
          {#if defaultsDirty()}<button
              class="secondary"
              onclick={() => (ui.defaultsDraft = { ...prefs.config })}
            >
              Discard edits
            </button>{/if}
          <button class="primary" disabled={!valid(ui.defaultsDraft) || !defaultsDirty()} onclick={save}>
            Save defaults
          </button>
        </div>
      </section>
    {:else if ui.setting === 'Privacy and data'}
      <section class="card stack">
        <h2>Privacy and data</h2>
        <p>
          Saved trials stay in your existing LocalInferenceLab history. Meridian omits prompts, answers and
          thinking text from this database.
        </p>
        <div class="pad group">
          {#if counts}<div class="wrap">
              <strong>Benchmark records · {counts.runs}</strong><strong>
                Saved comparisons · {counts.comparisons}
              </strong>
            </div>
          {:else if issue}<p role="status" class="callout warn">{issue}</p>{:else}<span role="status">
              Reading local history…
            </span>{/if}
          <p>
            Run names and saved comparisons stay in this profile. Deleting a comparison keeps its source
            runs. Resetting preferences leaves all history in place.
          </p>
          <strong>Local storage</strong><code>
            {ui.windowsValidation
              ? '%LOCALAPPDATA%\\MeridianValidation\\LocalInferenceLab'
              : primaryOS() === 'Windows'
                ? '%LOCALAPPDATA%\\LocalInferenceLab'
                : primaryOS() === 'macOS'
                  ? '~/Library/Application Support/LocalInferenceLab'
                  : primaryOS() === 'Linux'
                    ? '$XDG_DATA_HOME/LocalInferenceLab or ~/.local/share/LocalInferenceLab'
                    : 'Platform unavailable. Check the profile location before copying data.'}
          </code>
          <p>
            For a backup, close Meridian and all other LocalInferenceLab sessions before copying the
            complete data folder. Store it securely. If a run was interrupted, reopen history after its
            45-second lease expires.
          </p>
        </div>
        <div class="split">
          <button class="link" onclick={() => readDoc('privacy')}>
            Privacy policy<ChevronRight size={16} />
          </button>
          <button class="secondary" disabled={!!ui.jobs} onclick={() => openDialog('reset')}>
            Reset preferences
          </button>
        </div>
      </section>
    {:else if ui.setting === 'Recovery and updates'}
      <Recovery />
      <section class="card group">
        <h2>Check for updates</h2>
        <p>
          Desktop 0.1.0 · {primaryOS()}. Meridian does not install updates automatically. Check the version,
          operating system and release notes before switching builds.
        </p>
        <div class="wrap">
          <button class="secondary" data-focus="verify-build" onclick={() => guide(5)}>
            Verify Meridian
          </button>
          <button class="link" onclick={() => external({ site: 'releases' })}>
            Open project releases<ArrowUpRight size={16} />
          </button>
        </div>
      </section>
    {:else}
      <section class="card stack">
        <div class="row">
          <img width="66" alt="" src={logo} />
          <div class="group tight">
            <h2>Meridian Inference Lab</h2>
            <small>Desktop 0.1.0 · {primaryOS()}</small>
          </div>
        </div>
        <div class="wrap">
          <button class="secondary" onclick={() => external({ site: 'project' })}>
            Project<ArrowUpRight size={16} />
          </button>
          <button class="secondary" onclick={() => external({ site: 'releases' })}>
            Check releases<ArrowUpRight size={16} />
          </button>
        </div>
        <div class="docs">
          {#each Object.entries(documents) as [key, doc]}<button class="split" onclick={() => readDoc(key)}>
              {doc.title}<ChevronRight size={18} />
            </button>{/each}
        </div>
      </section>
    {/if}
  </div>
</div>

<style>
  .settings {
    display: grid;
    grid-template-columns: minmax(220px, 27%) minmax(0, 1fr);
    gap: var(--gap);
    align-items: start;
    max-width: 1240px;
  }
  .settings nav {
    padding: 13px;
    gap: 5px;
  }
  .settings nav button {
    font-size: 16px;
    text-align: left;
    height: auto;
    min-height: 48px;
  }
  .themes {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
  }
  .themes button {
    border: 1.5px solid var(--border);
    border-radius: 20px;
    padding: 10px 10px 15px;
    justify-items: center;
    min-width: 0;
  }
  .themes .row {
    gap: 7px;
    font-size: 15px;
  }
  .themes button[aria-pressed='true'] {
    border-color: var(--accent);
    background: var(--tint);
  }
  .swatch {
    display: block;
    width: 100%;
    height: 105px;
    border-radius: 12px;
    background: #f2f0f5;
    position: relative;
    overflow: hidden;
  }
  .swatch i,
  .swatch b {
    display: block;
    position: absolute;
    inset: 10% 70% 10% 6%;
    background: #fff;
    border-radius: 7px;
  }
  .swatch b {
    inset: 10% 6% 45% 35%;
    background: linear-gradient(135deg, #e8dbff, #aa7cc8);
  }
  .swatch.dark {
    background: #22202c;
  }
  .swatch.dark i {
    background: #474354;
  }
  .swatch.system {
    background: linear-gradient(114deg, #ebe7f0 50%, #24212b 50.5%);
  }
  .docs button {
    width: 100%;
    padding: 16px 0;
    border-top: 1px solid var(--border);
    text-align: left;
  }
  .docs button:hover {
    color: var(--violet);
  }
  @media (max-width: 1100px) {
    .settings {
      grid-template-columns: 1fr;
    }
    .settings nav {
      display: flex;
      flex-wrap: wrap;
    }
    .settings nav button {
      width: auto;
      flex: 1 1 auto;
    }
    .settings nav button {
      padding: 10px;
      gap: 6px;
    }
  }
  @media (max-width: 550px) {
    .themes .row {
      font-size: 13px;
    }
    .themes :global(svg) {
      display: none;
    }
    .themes {
      gap: 6px;
    }
    .swatch {
      height: 70px;
    }
    .themes button {
      padding: 5px 5px 10px;
    }
  }
</style>
