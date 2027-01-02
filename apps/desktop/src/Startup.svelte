<script lang="ts">
  import { onMount, tick } from 'svelte'
  import { invoke } from '@tauri-apps/api/core'
  import { componentTerms, windowsNotice } from './documents'
  import { message } from './bridge'
  import logo from '../assets/meridian.svg'
  import App from './App.svelte'

  let ready = $state(false)
  let busy = $state(false)
  let revision = $state('')
  let agreed = $state(false)
  let error = $state('')
  let heading = $state<HTMLHeadingElement>()

  async function review(choice: 'inspect' | 'accept' | 'decline') {
    if (busy || ready || (choice === 'accept' && (!agreed || !revision))) return
    busy = true
    error = ''
    try {
      const decision = choice === 'accept' ? { choice, revision } : { choice }
      const result = await invoke<string | null>('review_package', { decision })
      if (choice === 'decline') return
      if (result === null) {
        ready = true
        if (revision) {
          window.scrollTo(0, 0)
          await tick()
          document.querySelector<HTMLElement>('#routeTitle')?.focus({ preventScroll: true })
        }
      } else if (choice === 'inspect' && typeof result === 'string' && /^[a-f0-9]{64}$/.test(result)) {
        revision = result
        await tick()
        heading?.focus()
      } else {
        throw new Error('Unexpected package review response')
      }
    } catch (problem) {
      agreed = false
      error = message(problem)
    } finally {
      busy = false
    }
  }

  onMount(() => {
    document.documentElement.classList.toggle('dark', matchMedia('(prefers-color-scheme: dark)').matches)
    void review('inspect')
  })
</script>

{#if ready}
  <App />
{:else if revision || error}
  <main class="review">
    <article class="card">
      <header class="row">
        <img src={logo} alt="" width="42" height="42" />
        <div>
          <strong>Meridian Inference Lab</strong>
          {#if revision}<p class="small">Windows test build</p>{/if}
        </div>
      </header>
      {#if revision}
        <h1 tabindex="-1" bind:this={heading}>Windows component conditions</h1>
        <p>
          I, Ahmet Rida, ask you to review the Windows components before opening your test history. Scroll
          through the full conditions below. Connecting to Ollama is a separate choice.
        </p>
        <!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard users need to scroll the full notice.) -->
        <section aria-label="Windows conditions" tabindex="0">
          {#each componentTerms as text}<p>{text}</p>{/each}
          <h2>{windowsNotice[0]}</h2>
          <pre>{windowsNotice[1]}</pre>
        </section>
        <p class="small">
          For this decision, Meridian saves only the revision in your local test folder. Declining closes
          this window without opening history or connecting to Ollama.
        </p>
        <label class="check">
          <input type="checkbox" autocomplete="off" disabled={busy} bind:checked={agreed} />
          <span>I agree to the Windows component conditions</span>
        </label>
      {:else}
        <h1>Meridian could not open</h1>
      {/if}
      {#if error}<p class="callout error" role="alert">{error}</p>{/if}
      <div class="actions">
        {#if revision}
          <button class="secondary" disabled={busy} onclick={() => review('decline')}>
            Decline and close
          </button>
          <button class="primary" disabled={!agreed || busy} onclick={() => review('accept')}>
            Accept and continue
          </button>
        {:else}
          <button class="secondary" disabled={busy} onclick={() => review('inspect')}>Try again</button>
        {/if}
      </div>
    </article>
  </main>
{/if}

<style>
  .review {
    display: grid;
    align-items: center;
    min-height: 100vh;
    max-width: 784px;
    margin: 0 auto;
    padding: clamp(12px, 3vw, 30px);
  }
  article {
    display: grid;
    gap: 16px;
  }
  h1:focus {
    outline: none;
  }
  h2 {
    font-size: 1.06rem;
    margin: 20px 0 12px;
  }
  section {
    background: var(--well);
    padding: 18px;
    border-radius: 14px;
    border: 1px solid var(--edge);
    max-height: clamp(190px, 32vh, 360px);
    overflow: auto;
    scrollbar-gutter: stable;
  }
  section p + p {
    margin-top: 12px;
  }
  pre {
    padding: 0;
    overflow: visible;
    white-space: pre-wrap;
  }
  label.check {
    align-items: center;
    font-weight: 560;
    min-height: 44px;
  }
  @media (max-width: 520px) {
    .actions {
      display: grid;
      grid-template-columns: 1fr;
    }
    article {
      padding: 18px;
    }
  }
  @media (forced-colors: active) {
    section,
    button {
      border: 1px solid;
    }
  }
</style>
