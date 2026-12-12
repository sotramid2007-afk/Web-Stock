<template>
  <ModalDialog
    :model-value="modelValue"
    :title="title"
    size="sm"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="flex items-start gap-3.5">
      <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-rose-100 dark:bg-rose-500/15 text-rose-600 dark:text-rose-400">
        <AlertTriangle class="h-5 w-5" />
      </div>
      <div class="text-sm text-slate-600 dark:text-slate-300 leading-relaxed">
        <p>{{ message }}</p>
      </div>
    </div>

    <template #footer>
      <button
        type="button"
        class="btn-secondary"
        :disabled="loading"
        @click="emit('update:modelValue', false)"
      >
        Cancel
      </button>
      <button
        type="button"
        class="btn-danger"
        :disabled="loading"
        @click="emit('confirm')"
      >
        <Loader2 v-if="loading" class="h-4 w-4 animate-spin" />
        {{ confirmLabel }}
      </button>
    </template>
  </ModalDialog>
</template>

<script setup>
import { AlertTriangle, Loader2 } from 'lucide-vue-next'
import ModalDialog from './ModalDialog.vue'

defineProps({
  modelValue: { type: Boolean, default: false },
  title: { type: String, default: 'Confirm Deletion' },
  message: { type: String, default: 'Are you sure you want to delete this record? This action cannot be undone.' },
  confirmLabel: { type: String, default: 'Delete' },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'confirm'])
</script>
