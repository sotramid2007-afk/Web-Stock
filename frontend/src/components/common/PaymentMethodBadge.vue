<template>
  <span
    class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset whitespace-nowrap"
    :class="badgeStyle.classes"
  >
    <span class="h-1.5 w-1.5 rounded-full shrink-0" :class="badgeStyle.dot" />
    {{ method || 'Cash' }}
  </span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  method: {
    type: String,
    default: 'Cash',
  },
})

const METHOD_STYLES = {
  aba: {
    dot: 'bg-sky-500',
    classes: 'bg-sky-50 text-sky-800 ring-sky-600/25 dark:bg-sky-500/15 dark:text-sky-300 dark:ring-sky-400/30',
  },
  wing: {
    dot: 'bg-lime-500',
    classes: 'bg-lime-50 text-lime-800 ring-lime-600/25 dark:bg-lime-500/15 dark:text-lime-300 dark:ring-lime-400/30',
  },
  acleda: {
    dot: 'bg-amber-500',
    classes: 'bg-amber-50 text-amber-800 ring-amber-600/25 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-400/30',
  },
  khqr: {
    dot: 'bg-rose-500',
    classes: 'bg-rose-50 text-rose-800 ring-rose-600/25 dark:bg-rose-500/15 dark:text-rose-300 dark:ring-rose-400/30',
  },
  cash: {
    dot: 'bg-emerald-500',
    classes: 'bg-emerald-50 text-emerald-800 ring-emerald-600/25 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-400/30',
  },
}

const badgeStyle = computed(() => {
  const key = (props.method || '').trim().toLowerCase()
  return (
    METHOD_STYLES[key] || {
      dot: 'bg-violet-500',
      classes: 'bg-violet-50 text-violet-800 ring-violet-600/25 dark:bg-violet-500/15 dark:text-violet-300 dark:ring-violet-400/30',
    }
  )
})
</script>
