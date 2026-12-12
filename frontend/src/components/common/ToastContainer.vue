<template>
  <Teleport to="body">
    <div
      class="fixed top-4 right-4 z-[100] flex flex-col gap-2.5 w-full max-w-sm pointer-events-none px-4 sm:px-0"
      aria-live="polite"
    >
      <TransitionGroup name="toast">
        <div
          v-for="toast in toastStore.toasts"
          :key="toast.id"
          class="pointer-events-auto flex items-start gap-3 rounded-xl border p-3.5 shadow-lg backdrop-blur-md transition-all"
          :class="variantClasses(toast.type)"
        >
          <component :is="iconFor(toast.type)" class="h-5 w-5 shrink-0 mt-0.5" :class="iconColor(toast.type)" />
          <div class="min-w-0 flex-1">
            <p v-if="toast.title" class="text-sm font-semibold leading-tight">{{ toast.title }}</p>
            <p class="text-xs sm:text-sm opacity-90 mt-0.5 break-words">{{ toast.message }}</p>
          </div>
          <button
            type="button"
            class="rounded-md p-1 opacity-60 hover:opacity-100 transition"
            aria-label="Dismiss notification"
            @click="toastStore.remove(toast.id)"
          >
            <X class="h-4 w-4" />
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<script setup>
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-vue-next'
import { useToastStore } from '@/stores/toast'

const toastStore = useToastStore()

function iconFor(type) {
  return {
    success: CheckCircle2,
    error: AlertCircle,
    warning: AlertTriangle,
    info: Info,
  }[type] || Info
}

function variantClasses(type) {
  return {
    success: 'bg-white/95 dark:bg-slate-900/95 border-emerald-200 dark:border-emerald-800/70 text-slate-900 dark:text-slate-100',
    error: 'bg-white/95 dark:bg-slate-900/95 border-rose-200 dark:border-rose-800/70 text-slate-900 dark:text-slate-100',
    warning: 'bg-white/95 dark:bg-slate-900/95 border-amber-200 dark:border-amber-800/70 text-slate-900 dark:text-slate-100',
    info: 'bg-white/95 dark:bg-slate-900/95 border-indigo-200 dark:border-indigo-800/70 text-slate-900 dark:text-slate-100',
  }[type]
}

function iconColor(type) {
  return {
    success: 'text-emerald-500',
    error: 'text-rose-500',
    warning: 'text-amber-500',
    info: 'text-indigo-500',
  }[type]
}
</script>

<style scoped>
.toast-enter-active,
.toast-leave-active {
  transition: all 0.22s ease;
}
.toast-enter-from {
  opacity: 0;
  transform: translateX(24px) scale(0.96);
}
.toast-leave-to {
  opacity: 0;
  transform: translateX(24px) scale(0.96);
}
</style>
