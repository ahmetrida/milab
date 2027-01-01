<script lang="ts">
  import { tick } from 'svelte'
  import { Search, X, CornerDownLeft } from '@lucide/svelte'
  import Icon from './Icon.svelte'
  type Choice = {
    label: string
    detail?: string
    group?: string
    icon?: string
    key?: string
    pick: () => void
  }
  let {
    value = $bindable(''),
    choices = [],
    title = 'Search',
    wide = false,
    change,
    submit,
    initial = false
  }: {
    value: string
    choices: Choice[]
    title?: string
    wide?: boolean
    change?: () => void
    submit?: () => void
    initial?: boolean
  } = $props()
  let focused = $state(false),
    shown = $state(false),
    active = $state(-1),
    input: HTMLInputElement
  let enough = $derived(value.trim().length >= 3)
  let visible = $derived((wide || focused) && shown && enough && !!choices.length)
  const id = $props.id()
  function select(n: number) {
    if (!choices[n]) return
    active = -1
    shown = false
    choices[n].pick()
  }
  function clear() {
    value = ''
    active = -1
    shown = false
    input.focus()
    change?.()
  }
  function key(e: KeyboardEvent) {
    if (e.isComposing) return
    if (e.key === 'Escape' && visible && !wide) {
      e.preventDefault()
      e.stopPropagation()
      shown = false
      active = -1
      return
    }
    if (e.key === 'Enter') {
      e.preventDefault()
      if (visible && active >= 0) select(active)
      else if (wide && visible) select(0)
      else {
        shown = false
        submit?.()
      }
      return
    }
    if (!['ArrowDown', 'ArrowUp'].includes(e.key) || !enough || !choices.length) return
    e.preventDefault()
    shown = true
    if (active < 0) active = e.key === 'ArrowDown' ? 0 : choices.length - 1
    else active = (active + (e.key === 'ArrowDown' ? 1 : -1) + choices.length) % choices.length
    tick().then(() => document.getElementById(id + active)?.scrollIntoView({ block: 'nearest' }))
  }
  function blur(e: FocusEvent) {
    if ((e.currentTarget as HTMLElement).contains(e.relatedTarget as Node)) return
    focused = false
    active = -1
  }
</script>

<div class={['finder', { wide }]} onfocusout={blur}>
  <div class="finder-bar">
    <Search size={wide ? 23 : 19} />
    <input
      role="combobox"
      data-initial={initial || undefined}
      aria-label={title}
      aria-expanded={visible}
      aria-controls={id}
      aria-activedescendant={visible && active >= 0 ? id + active : undefined}
      aria-autocomplete="list"
      aria-haspopup="listbox"
      placeholder={title}
      bind:this={input}
      {value}
      autocomplete="off"
      spellcheck="false"
      onfocus={() => {
        focused = true
        shown = true
      }}
      oninput={(e) => {
        value = e.currentTarget.value
        active = -1
        shown = true
        change?.()
      }}
      onkeydown={key}
    />
    {#if value}<button class="icon" aria-label="Clear search" onclick={clear}><X size={18} /></button>{/if}
  </div>
  <div role="listbox" aria-label="Suggestions" {id} hidden={!visible} class="hits">
    {#if visible}
      {#each choices as c, i}
        {#if c.group && choices[i - 1]?.group !== c.group}<div class="eyebrow" role="presentation">
            {c.group}
          </div>{/if}
        <button
          role="option"
          aria-selected={active === i}
          id={id + i}
          tabindex="-1"
          onmousedown={(e) => e.preventDefault()}
          onclick={() => select(i)}
        >
          {#if c.icon}<Icon name={c.icon} size={19} />{/if}
          <span class="fill">
            {c.label}{#if c.detail}<small>{c.detail}</small>{/if}
          </span>
          {#if active === i}<CornerDownLeft size={16} />{/if}
        </button>
      {/each}
    {/if}
  </div>
  {#if wide && enough && !choices.length}<p role="status" class="muted">
      No matches found. Try a model tag, task or page name.
    </p>{/if}
</div>

<style>
  .finder {
    position: relative;
    flex: 1;
    min-width: 0;
  }
  .finder-bar {
    display: flex;
    align-items: center;
    color: var(--muted);
    gap: 10px;
    padding: 0 6px 0 15px;
    border-radius: 16px;
    background: var(--paper);
    border: 1px solid var(--edge);
  }
  .finder-bar:focus-within {
    box-shadow: 0 0 0 2px var(--tint);
    border-color: var(--focus);
  }
  .finder .finder-bar input {
    border: 0;
    outline: 0;
    min-height: 45px;
    padding: 10px 0;
    flex: 1;
    box-shadow: none;
    background: transparent;
    color: var(--ink);
    border-radius: 0;
  }
  .finder-bar .icon {
    width: 34px;
    height: 34px;
    border-radius: 11px;
  }
  .hits {
    position: absolute;
    background: var(--paper);
    border: 1px solid var(--border);
    width: 100%;
    min-width: min(310px, calc(100vw - 80px));
    left: 0;
    top: calc(100% + 6px);
    z-index: 5;
    padding: 7px;
    box-shadow:
      0 12px 50px #18121e21,
      0 1px 5px #2217370a;
    overflow: auto;
    overscroll-behavior: contain;
    border-radius: 18px;
    max-height: min(350px, 48vh);
  }
  .hits button {
    width: 100%;
    justify-content: flex-start;
    padding: 11px 13px;
    font-size: 15px;
    gap: 14px;
    text-align: left;
    overflow-wrap: anywhere;
  }
  .hits .eyebrow {
    padding: 10px 13px 6px;
    font-size: 11.5px;
  }
  .hits small {
    display: block;
    font-weight: 420;
    margin-top: 3px;
  }
  .hits button[aria-selected='true'] {
    background: var(--tint);
    color: var(--violet);
  }
  .hits button:hover {
    background: var(--well);
  }
  .wide .hits {
    position: relative;
    max-height: min(405px, 48dvh);
    min-width: 0;
    margin: 13px -3px -4px;
    padding: 2px;
    box-shadow: none;
    border: 0;
  }
  .wide .finder-bar input {
    min-height: 53px;
    font-size: 18px;
  }
  .wide > p {
    margin-top: 20px;
  }
</style>
