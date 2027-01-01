<script lang="ts">
  let { index, value }: { index: number; value: number } = $props()
  let v = $derived(Number(value))
  let exp = $derived([3, 2, 1.5, 1.3].map((x) => Math.exp(x / Math.max(0.05, v))))
  let capacity = $derived(index === 2 ? 8 : 4096)
  let demand = $derived(index === 2 ? v : v + 3328)
  let route = $derived(v ? 'Cloud' : 'Local')
  let explain = $derived(
    [
      v ? 'Cloud · a provider receives the request.' : 'Local · the model processes it on this device.',
      Math.ceil(16 / v) +
        ' rounds for 16 independent tasks using ' +
        v +
        ' parallel ' +
        (v === 1 ? 'lane.' : 'lanes.'),
      Math.abs(capacity - demand) + ' GB ' + (demand > capacity ? 'over capacity.' : 'remaining.'),
      'One billion weights need about ' + v / 8 + ' GB before format overhead and runtime memory.',
      Math.abs(capacity - demand) +
        ' tokens ' +
        (demand > capacity ? 'over capacity.' : 'remaining after input and output.'),
      v === 0
        ? 'The highest-scoring token is chosen at zero temperature.'
        : 'The next token has a wider spread of possibilities as temperature rises.',
      v + 1 + ' requests in total. Only ' + v + ' measured.',
      'Return the seed to ' + v + ' to see this illustrative pattern again.',
      'With three correct and ' +
        v +
        ' eligible, accuracy is ' +
        Math.round(300 / v) +
        '%. Coverage is ' +
        v +
        ' out of nine.',
      'The steeper the decline, the slower the processor runs under sustained load.',
      'At 20 tokens per second with a one-second wait, the response takes ' + (1 + v / 20) + ' seconds.',
      v
        ? 'Review the run and model names before you share.'
        : 'Identifying labels are hidden in the report.'
    ][index]
  )
  let id = $props.id()
</script>

<figure>
  <svg viewBox="0 0 500 192" aria-hidden="true">
    <defs>
      <linearGradient {id} x1="0.5" y1="0" x2="0.5" y2="1">
        <stop stop-color="#b180ef" /><stop offset="1" stop-color="#795296" />
      </linearGradient>
    </defs>
    {#if index === 0}
      <path d="M56 96H423" stroke="var(--outline)" stroke-width="2" fill="none" stroke-dasharray="4 6" />
      <rect
        x="28"
        y="58"
        width="57"
        height="44"
        rx="8"
        fill="var(--paper)"
        stroke="var(--violet)"
        stroke-width="3"
      />
      <path d="M29 62L55 84L84 62" fill="none" stroke="var(--violet)" stroke-width="3" />
      <path
        d="M152 49Q152 38 163 38H275Q286 38 286 49V115H152ZM135 120H303L294 132H145Z"
        fill="var(--paper)"
        stroke="var(--violet)"
        stroke-width="3"
      />
      <path
        d="M378 114C330 114 330 60 372 60C391 12 452 28 451 65C493 63 493 114 457 114Z"
        fill="var(--paper)"
        stroke="var(--violet)"
        stroke-width="3"
      />
      <circle cx={v ? 412 : 220} cy="79" r="13" fill={'url(#' + id + ')'} />
      <text x="55" y="164">Prompt</text><text x="220" y="164">Device</text><text x="412" y="164">
        Cloud
      </text>
    {:else if index === 1}
      {#each Array(16) as _, i}
        <rect
          x={250 - Math.ceil(16 / v) * 14 + Math.floor(i / v) * 28}
          y={95 - Math.min(16, v) * 10 + (i % v) * 20}
          width="23"
          height="16"
          rx="5"
          fill={i % 2 ? 'var(--violet)' : 'var(--accent)'}
        />
      {/each}
    {:else if index === 2 || index === 4}
      <text x="250" y="46">{index === 2 ? '8 GB dedicated GPU memory' : '4,096 token window'}</text>
      <rect x="28" y="72" width="444" height="48" rx="14" fill="var(--paper)" />
      <rect
        x="28"
        y="72"
        width={Math.min(1, demand / capacity) * 444}
        height="48"
        rx="14"
        fill={demand > capacity ? 'var(--risk)' : 'url(#' + id + ')'}
      />
      <text x="250" y="160">
        {demand.toLocaleString('en-GB')}
        {index === 2 ? 'GB' : 'tokens'} requested
      </text>
    {:else if index === 3}
      {#each Array(16) as _, i}<rect
          x={28 + i * 28}
          y="37"
          width="22"
          height="92"
          rx="7"
          fill={i < v ? 'url(#' + id + ')' : 'var(--paper)'}
        />{/each}
      <text x="250" y="164">{v} bits per weight</text>
    {:else if index === 5}
      {#each exp as x, i}
        {const h = $derived((120 * x) / exp.reduce((s, n) => s + n))}
        <rect x={48 + i * 110} y={138 - h} width="73" height={h + 2} rx="9" fill={'url(#' + id + ')'} />
        <text x={84 + i * 110} y="170">{['Tea', 'Coffee', 'Juice', 'Milk'][i]}</text>
      {/each}
    {:else if index === 6}
      <rect x="30" y="20" width="34" height="119" rx="8" fill="var(--outline)" /><text x="49" y="166">
        Warm
      </text>
      {#each Array(10) as _, i}
        {const height = $derived([62, 78, 59, 64, 69][i % 5])}
        <rect
          x={85 + i * 39}
          y={139 - height}
          width="29"
          {height}
          rx="7"
          fill={i < v ? 'url(#' + id + ')' : 'var(--paper)'}
        />
      {/each}
      <text x="267" y="166">Measured</text>
    {:else if index === 7}
      {#each Array(12) as _, i}<rect
          x={31 + i * 37}
          y={59 + 34 * Math.sin((i + 1) * v)}
          width="30"
          height="68"
          rx="10"
          fill={i % 2 ? 'url(#' + id + ')' : 'var(--violet)'}
        />{/each}
    {:else if index === 8}
      {#each Array(9) as _, i}
        <rect
          x={27 + i * 50}
          y="41"
          width="43"
          height="79"
          rx="10"
          fill={i < 3 ? 'url(#' + id + ')' : i < v ? 'var(--outline)' : 'var(--paper)'}
        />
      {/each}
      <text x="250" y="157">Correct · Other eligible · Excluded</text>
    {:else if index === 9}
      <path d="M29 25V144H474" stroke="var(--outline)" stroke-width="2" fill="none" />
      <path
        d={'M40 43H153Q258 42 367 ' + (43 + v * 8) + 'L465 ' + (46 + v * 8)}
        stroke="var(--violet)"
        stroke-linecap="round"
        stroke-width="6"
        fill="none"
      />
      <text x="250" y="177">Time under load</text>
    {:else if index === 10}
      <rect x="28" y="61" width="40" height="60" rx="8" fill="var(--outline)" /><rect
        x="72"
        y="61"
        width={v * 2}
        height="60"
        rx="8"
        fill={'url(#' + id + ')'}
      /><text x="250" y="163">Wait · Generation</text>
    {:else}
      <rect x="108" y="9" width="284" height="174" rx="19" fill="var(--paper)" />
      <text x="250" y="46">Report</text>
      <rect x="140" y="68" width="218" height="13" rx="6" fill="var(--accent)" />
      <rect x="140" y="95" width="171" height="13" rx="6" fill={v ? 'var(--accent)' : 'var(--press)'} />
      <text x="250" y="149">{v ? 'Names included' : 'Names hidden'}</text>
    {/if}
  </svg>
  <figcaption class="copy">{explain}</figcaption>
</figure>

<style>
  figure {
    display: grid;
    gap: 14px;
  }
  svg {
    display: block;
    width: 100%;
    margin: auto;
    max-width: 570px;
  }
  text {
    font-family: Meridian, sans-serif;
    font-size: 17px;
    font-weight: 529;
    text-anchor: middle;
    fill: var(--ink);
  }
  rect,
  circle {
    transition: all 0.24s var(--ease);
  }
  figcaption {
    font-size: 16px;
    text-align: center;
    min-height: 3em;
    max-width: 440px;
    margin: auto;
    text-wrap: pretty;
  }
</style>
