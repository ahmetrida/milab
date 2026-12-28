<script lang="ts">
  import { ChevronLeft, ChevronRight } from '@lucide/svelte'
  let { page, count, change }: { page: number; count: number; change: (page: number) => void } = $props()
</script>

{#if count > 1}
  <div class="wrap pagination">
    <button
      class="secondary icon"
      disabled={page <= 0}
      aria-label="Previous page"
      onclick={() => change(page - 1)}
    >
      <ChevronLeft size={18} />
    </button>
    <span>Page {page + 1} of {count}</span>
    <button
      class="secondary icon"
      disabled={page + 1 >= count}
      aria-label="Next page"
      onclick={() => change(page + 1)}
    >
      <ChevronRight size={18} />
    </button>
  </div>
{/if}

<style>
  .pagination {
    justify-content: center;
    gap: 15px;
    color: var(--copy);
    font-size: 15px;
  }
  .pagination button {
    padding: 0;
    min-height: 42px;
  }
</style>
