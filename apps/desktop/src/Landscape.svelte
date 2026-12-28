<script lang="ts">
  import { onMount } from 'svelte'
  import { Pause, Play } from '@lucide/svelte'
  import balloon from '../assets/aerostat.webp'
  import { prefs, ui, motionOff, toast } from './store.svelte'
  let sky: HTMLElement
  let quiet = $derived(motionOff())
  const bg = import.meta.glob<string>('../assets/range-*.webp', { eager: true, import: 'default' })
  const ranges = [0, 1, 2, 3, 4, 5, 6].map((i) => bg['../assets/range-' + i + '.webp'])
  const depths = [0.1, 0.16, 0.29, 0.45, 0.56, 0.78, 1.1]
  let reset: () => void
  onMount(() => {
    const plane = sky.querySelector<HTMLElement>('.world')!
    let frame = 0,
      tx = 0,
      ty = 0,
      x = 0,
      y = 0,
      scroll = 0,
      last = 0,
      visible = true
    const layers = Array.from(plane.querySelectorAll<HTMLElement>('[data-z]')).map((el) => ({
      el,
      z: Number(el.dataset.z),
      drift: Number(el.dataset.drift)
    }))
    function move(t: number) {
      frame = 0
      if (!visible || document.hidden || quiet) return
      const factor = 1 - Math.exp(-Math.min(70, Math.max(1, t - last)) / 104)
      const target = Math.min(scrollY, sky.offsetHeight * 1.1)
      last = t
      x += (tx - x) * factor
      y += (ty - y) * factor
      scroll += (target - scroll) * Math.min(1, factor * 2.7)
      const scale = Math.min(1.35, sky.offsetWidth / 1010)
      for (const { el, z, drift } of layers) {
        el.style.transform = `translate3d(${(-x * z * 18 * scale).toFixed(2)}px,${(-y * z * 10 * scale + scroll * drift).toFixed(2)}px,0)`
      }
      if (Math.abs(x - tx) + Math.abs(y - ty) > 0.002 || Math.abs(scroll - target) > 0.1) start()
    }
    function start() {
      if (!frame && visible && !document.hidden && !quiet) frame = requestAnimationFrame(move)
    }
    function follow(e: PointerEvent) {
      if (!visible || quiet || e.pointerType === 'touch' || ui.modal) return
      const r = sky.getBoundingClientRect()
      const cap = (n: number) => Math.max(-1, Math.min(1, n))
      tx = cap(((e.clientX - r.left) * 2) / r.width - 1)
      ty = cap(((e.clientY - r.top) * 2) / r.height - 1)
      start()
    }
    function out() {
      tx = ty = 0
      start()
    }
    const observe = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting
      sky.classList.toggle('asleep', !visible)
      start()
    })
    observe.observe(sky)
    window.addEventListener('pointermove', follow, { passive: true })
    document.addEventListener('pointerleave', out)
    window.addEventListener('scroll', start, { passive: true })
    window.addEventListener('resize', start)
    document.addEventListener('visibilitychange', start)
    reset = () => {
      cancelAnimationFrame(frame)
      frame = 0
      tx = ty = x = y = scroll = 0
      for (const { el } of layers) el.style.removeProperty('transform')
      start()
    }
    start()
    return () => {
      cancelAnimationFrame(frame)
      observe.disconnect()
      window.removeEventListener('pointermove', follow)
      window.removeEventListener('scroll', start)
      window.removeEventListener('resize', start)
      document.removeEventListener('pointerleave', out)
      document.removeEventListener('visibilitychange', start)
    }
  })
  $effect(() => {
    if (quiet) reset?.()
    else reset?.()
  })
</script>

<section class="panorama" bind:this={sky} aria-labelledby="taskQuestion">
  <div class="world" aria-hidden="true">
    <div class="sky"></div>
    <i class="sun" data-z=".08" data-drift=".23"></i>
    {#each ranges as url, i}
      <img
        alt=""
        draggable="false"
        class={'peak peak' + i}
        src={url}
        data-z={depths[i]}
        data-drift={[0.28, 0.222, 0.175, 0.128, 0.088, 0.055, 0.011][i]}
      />
    {/each}
    <div class="glints" data-z=".56" data-drift=".088">
      {#each Array(48) as _, i}
        <i
          style={`left:${65 + Math.sin(i * 12.7) * (1 + (i % 6))}%;top:${72 + ((i * 3.13) % 23)}%;width:${0.15 + (i % 9) * 0.117}%;--i:${i * -1.31}s`}
        ></i>
      {/each}
    </div>
    <div class="balloon far" data-z=".37" data-drift=".154">
      <img src={balloon} alt="" draggable="false" />
    </div>
    <div class="balloon mid" data-z=".6" data-drift=".14">
      <img src={balloon} alt="" draggable="false" />
    </div>
    <div class="balloon main" data-z="1.25" data-drift=".105">
      <img src={balloon} alt="" draggable="false" />
    </div>
    <svg class="flock" data-z=".41" data-drift=".17" viewBox="0 0 170 100" fill="currentColor">
      {#each [[44, 23, 0.64, -21], [13, 13, 0.44, 18], [93, 13, 0.52, -3], [107, 45, 0.8, 17], [73, 50, 0.39, 7]] as [x, y, s, a]}
        <path
          transform={`translate(${x} ${y}) scale(${s}) rotate(${a})`}
          d="M0 0Q7 0 11 4Q15 0 23 0Q15.5 2 11 7Q6 1.8 0 0"
        />
      {/each}
    </svg>
  </div>
  <div class="mist"></div>
  <div class="intro">
    <h2 id="taskQuestion">What can AI<br /><em>help you with?</em></h2>
    <p>Choose a task to find a model for your device.</p>
  </div>
  <button
    class="motion icon"
    aria-label={quiet ? 'Play animation' : 'Pause animation'}
    title={ui.reduce
      ? 'Reduced motion is on in your device settings'
      : quiet
        ? 'Play animation'
        : 'Pause animation'}
    onclick={() =>
      ui.reduce ? toast('Motion is reduced in your system settings.') : (prefs.quiet = !prefs.quiet)}
  >
    {#if quiet}<Play size={16} fill="currentColor" />{:else}<Pause
        size={15}
        strokeWidth={3}
        fill="currentColor"
      />{/if}
  </button>
</section>

<style>
  .panorama {
    isolation: isolate;
    overflow: hidden;
    position: relative;
    display: grid;
    align-items: center;
    border-radius: 32px;
    background: #eee7fa;
    container: scenery / inline-size;
    box-shadow: inset 0 0 0 1px #72539b0a;
  }
  .world,
  .mist,
  .sky,
  .glints {
    position: absolute;
    inset: 0;
    pointer-events: none;
    user-select: none;
    overflow: hidden;
  }
  .sky {
    background:
      radial-gradient(ellipse at 65.5% 51%, #fff5d5 0, #ffe7d7ad 23%, transparent 54%),
      linear-gradient(179deg, #b9a2ed, #e2caf5 32%, #ffdedd 57%, #ffbcac);
  }
  .sun {
    position: absolute;
    width: 8.1%;
    aspect-ratio: 1;
    border-radius: 50%;
    background: #fffaf0;
    box-shadow:
      0 0 30px 12px #fff3d4bd,
      0 0 74px 40px #ffe4c388;
    left: 61.5%;
    bottom: 47%;
  }
  .peak {
    position: absolute;
    width: 83.334%;
    height: 111.11%;
    left: 20%;
    top: 0;
    max-width: none;
    mask-image: linear-gradient(to right, transparent, #000 15%);
  }
  [data-z] {
    will-change: transform;
  }
  :global(.still) [data-z],
  :global(.asleep) [data-z] {
    will-change: auto;
  }
  .balloon {
    position: absolute;
    display: flex;
    justify-content: center;
    aspect-ratio: 0.719;
    overflow: visible;
  }
  .balloon img {
    display: block;
    width: 100%;
    height: auto;
    transform-origin: 50% 34%;
    animation: aerostat 8s ease-in-out infinite;
  }
  .main {
    height: 62%;
    left: 78.5%;
    translate: -50% 0;
    top: 8%;
    filter: drop-shadow(3px 13px 15px #70448620);
  }
  .far {
    height: 12%;
    left: 90%;
    top: 22%;
    opacity: 0.73;
    filter: hue-rotate(15deg) saturate(0.64);
  }
  .mid {
    height: 19%;
    left: 55%;
    top: 26%;
    opacity: 0.84;
    filter: saturate(0.7) hue-rotate(9deg);
  }
  .mid img {
    animation-delay: -2.3s;
    animation-duration: 12s;
  }
  .far img {
    animation-delay: -5.2s;
    animation-duration: 16s;
  }
  .flock {
    position: absolute;
    top: 22%;
    left: 60%;
    width: 9%;
    color: #5737698f;
  }
  .glints i {
    height: 1.55px;
    position: absolute;
    border-radius: 100%;
    background: #fffef0;
    transform-origin: left;
    opacity: 0.63;
    animation: light 3.45s var(--i) ease-in-out infinite;
  }
  :global(.asleep) * {
    animation-play-state: paused !important;
  }
  @keyframes aerostat {
    0%,
    100% {
      transform: translate(-1%, 1.8%) rotate(-1.35deg);
    }
    48% {
      transform: translate(1.2%, -2.5%) rotate(1.45deg);
    }
  }
  @keyframes light {
    0%,
    85%,
    100% {
      opacity: 0.04;
      transform: scaleX(0.25);
    }
    58% {
      opacity: 0.9;
      transform: scaleX(1.45);
    }
  }
  .mist {
    background: linear-gradient(
      104deg,
      #f1eafb 3%,
      #f0eafa 21%,
      #f0eafaed 34%,
      #f0eafacd 43%,
      #eee5f73d 54%,
      transparent 64%
    );
  }
  .intro {
    position: relative;
    max-width: 57%;
    margin-left: 5.1%;
    min-height: clamp(290px, 30.2cqw, 418px);
    padding-block: 3.3cqw;
    display: flex;
    flex-direction: column;
    justify-content: center;
  }
  .intro h2 {
    color: #22192f;
    font-size: clamp(54px, 5.78cqw, 86px);
    font-weight: 594;
    letter-spacing: -0.036em;
    word-spacing: 0.018em;
    line-height: 1.053;
    font-variation-settings: 'opsz' 46;
  }
  em {
    font-style: normal;
    color: #8156a8;
    background: linear-gradient(105deg, #714593, #9567bc);
    background-clip: text;
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
  }
  .intro p {
    font-size: clamp(16px, 1.68cqw, 22px);
    max-width: 43cqw;
    line-height: 1.45;
    color: #544863;
    font-weight: 433;
    letter-spacing: -0.013em;
    margin-top: 1.7cqw;
    text-wrap: pretty;
  }
  .motion.icon {
    position: absolute;
    bottom: 18px;
    right: 18px;
    width: 36px;
    height: 36px;
    border-radius: 50%;
    border: 1px solid #ffffff61;
    color: white;
    background: #21153142;
    backdrop-filter: blur(16px);
    box-shadow: 0 2px 6px #29143c22;
  }
  .motion.icon:hover {
    background: #2115319c;
  }
  .motion:focus-visible {
    outline-color: white;
  }
  :global(.dark) .panorama {
    background: #231a30;
  }
  :global(.dark) .sky {
    background:
      radial-gradient(ellipse at 66% 63%, #ffbe99 0, #ec9ab73b 38%, transparent 58%),
      linear-gradient(178deg, #191837 0, #5d4b8f 29%, #b576ac 47%, #fc8f6c 61%);
  }
  :global(.dark) .sky:after {
    content: '';
    position: absolute;
    inset: 0;
    background:
      radial-gradient(circle at 30% 30%, white 0 1px, transparent 1.3px) 0 0/169px 127px,
      radial-gradient(circle, #fff 0 0.6px, transparent 0.9px) 50px 27px/59px 62px;
    opacity: 0.7;
    mask-image: linear-gradient(black, transparent 39%);
  }
  :global(.dark) .sun {
    background: #fff6e6;
    box-shadow:
      0 0 55px #ffcfccce,
      0 0 123px #ffa6ca;
  }
  :global(.dark) .peak0 {
    opacity: 0.27;
  }
  :global(.dark) .peak1 {
    filter: brightness(0.75) saturate(1.34);
  }
  :global(.dark) .peak2 {
    filter: brightness(0.73) saturate(1.4);
  }
  :global(.dark) .peak3 {
    filter: brightness(0.65);
  }
  :global(.dark) .peak4 {
    filter: brightness(0.69) saturate(1.6);
  }
  :global(.dark) .peak5,
  :global(.dark) .peak6 {
    filter: brightness(0.47);
  }
  :global(.dark) .main {
    filter: saturate(0.85) drop-shadow(0 10px 22px #1a053957);
  }
  :global(.dark) .mist {
    background: linear-gradient(103deg, #271d36 9%, #261c36f7 27%, #291d37bc 40%, #25183200 65%);
  }
  :global(.dark) .intro h2 {
    color: #fffaff;
  }
  :global(.dark) .intro em {
    background-image: linear-gradient(105deg, #d9b8ff, #daaaff);
  }
  :global(.dark) .intro p {
    color: #f3e7fb;
  }
  @container scenery (max-width:840px) {
    .intro {
      min-height: 36cqw;
    }
    .intro h2 {
      font-size: 6.14cqw;
    }
    .intro p {
      font-size: clamp(15px, 2.1cqw, 17px);
      max-width: 42cqw;
    }
    .main {
      height: 57%;
      left: 79%;
      top: 11%;
    }
  }
  @container scenery (max-width:595px) {
    .intro {
      padding: 7cqw 6.7cqw 50cqw;
      margin: 0;
      max-width: 100%;
      text-align: left;
    }
    .intro h2 {
      font-size: 9.55cqw;
      line-height: 1.02;
    }
    .intro p {
      font-size: clamp(14px, 4cqw, 18px);
      max-width: 82cqw;
      line-height: 1.34;
      margin-top: 2.9cqw;
    }
    .world {
      inset: auto 0 0 auto;
      width: 188%;
      height: 56cqw;
    }
    .main {
      height: 66%;
      left: 82%;
      top: 11%;
    }
    .mid {
      top: 29%;
      left: 57%;
    }
    .far {
      top: 26%;
      left: 92%;
    }
    .mist {
      background: linear-gradient(#f0eafa calc(100% - 55cqw), transparent calc(100% - 38cqw));
    }
    :global(.dark) .mist {
      background: linear-gradient(#271d36 calc(100% - 55cqw), transparent calc(100% - 38cqw));
    }
    .motion.icon {
      bottom: 12px;
      right: 12px;
    }
  }
</style>
