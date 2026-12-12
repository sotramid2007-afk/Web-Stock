<template>
  <div class="flex flex-col items-center justify-center text-center py-14 px-6">
    <div class="flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 dark:bg-slate-800 text-slate-400 dark:text-slate-500 mb-3.5">
      <component :is="icon" class="h-6 w-6" />
    </div>
    <h3 class="text-sm font-semibold text-slate-900 dark:text-slate-100">{{ title }}</h3>
    <p v-if="description" class="text-sm text-slate-500 dark:text-slate-400 mt-1 max-w-sm">
      {{ description }}
    </p>
    <div v-if="$slots.action" class="mt-4">
      <slot name="action" />
    </div>
  </div>
</template>

<script setup>
import { PackageOpen } from 'lucide-vue-next'

defineProps({
  icon: { type: [Object, Function], default: () => PackageOpen },
  title: { type: String, default: 'No records found' },
  description: { type: String, default: '' },
})
</script>
