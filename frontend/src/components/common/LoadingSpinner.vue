<template>
  <div class="flex flex-col items-center justify-center gap-3 py-14 text-slate-500 dark:text-slate-400">
    <Loader2 class="h-7 w-7 animate-spin text-indigo-600 dark:text-indigo-400" />
    <p v-if="label" class="text-sm font-medium">{{ label }}</p>
  </div>
</template>

<script setup>
import { Loader2 } from 'lucide-vue-next'

defineProps({
  label: { type: String, default: 'Loading data...' },
})
</script>
