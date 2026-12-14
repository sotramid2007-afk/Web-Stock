<template>
  <span
    class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset whitespace-nowrap"
    :class="badgeConfig.classes"
  >
    <span class="h-1.5 w-1.5 rounded-full" :class="badgeConfig.dot" />
    {{ badgeConfig.label }}
  </span>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  status: {
    type: String,
    required: true,
  },
})

const MAP = {
  in_stock: {
    label: 'In Stock',
    dot: 'bg-emerald-500',
    classes: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20 dark:bg-emerald-500/10 dark:text-emerald-300 dark:ring-emerald-500/25',
  },
  low_stock: {
    label: 'Low Stock',
    dot: 'bg-amber-500',
    classes: 'bg-amber-50 text-amber-700 ring-amber-600/20 dark:bg-amber-500/10 dark:text-amber-300 dark:ring-amber-500/25',
  },
  out_of_stock: {
    label: 'Out of Stock',
    dot: 'bg-rose-500',
    classes: 'bg-rose-50 text-rose-700 ring-rose-600/20 dark:bg-rose-500/10 dark:text-rose-300 dark:ring-rose-500/25',
  },
  archived: {
    label: 'Archived',
    dot: 'bg-slate-400',
    classes: 'bg-slate-100 text-slate-600 ring-slate-500/20 dark:bg-slate-800 dark:text-slate-400 dark:ring-slate-600/30',
  },
  stock_in: {
    label: 'Stock In',
    dot: 'bg-emerald-500',
    classes: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20 dark:bg-emerald-500/10 dark:text-emerald-300 dark:ring-emerald-500/25',
  },
  stock_out: {
    label: 'Stock Out',
    dot: 'bg-rose-500',
    classes: 'bg-rose-50 text-rose-700 ring-rose-600/20 dark:bg-rose-500/10 dark:text-rose-300 dark:ring-rose-500/25',
  },
  adjustment: {
    label: 'Adjustment',
    dot: 'bg-amber-500',
    classes: 'bg-amber-50 text-amber-700 ring-amber-600/20 dark:bg-amber-500/10 dark:text-amber-300 dark:ring-amber-500/25',
  },
  admin: {
    label: 'Admin',
    dot: 'bg-indigo-500',
    classes: 'bg-indigo-50 text-indigo-700 ring-indigo-600/20 dark:bg-indigo-500/10 dark:text-indigo-300 dark:ring-indigo-500/25',
  },
  staff: {
    label: 'Staff',
    dot: 'bg-sky-500',
    classes: 'bg-sky-50 text-sky-700 ring-sky-600/20 dark:bg-sky-500/10 dark:text-sky-300 dark:ring-sky-500/25',
  },
  paid: {
    label: 'Paid',
    dot: 'bg-emerald-500',
    classes: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20 dark:bg-emerald-500/10 dark:text-emerald-300 dark:ring-emerald-500/25',
  },
  unpaid: {
    label: 'Unpaid',
    dot: 'bg-rose-500',
    classes: 'bg-rose-50 text-rose-700 ring-rose-600/20 dark:bg-rose-500/10 dark:text-rose-300 dark:ring-rose-500/25',
  },
  partial: {
    label: 'Partial',
    dot: 'bg-amber-500',
    classes: 'bg-amber-50 text-amber-700 ring-amber-600/20 dark:bg-amber-500/10 dark:text-amber-300 dark:ring-amber-500/25',
  },
  picked_up: {
    label: 'Picked Up',
    dot: 'bg-teal-500',
    classes: 'bg-teal-50 text-teal-700 ring-teal-600/20 dark:bg-teal-500/10 dark:text-teal-300 dark:ring-teal-500/25',
  },
  pending: {
    label: 'Pending',
    dot: 'bg-amber-500',
    classes: 'bg-amber-50 text-amber-700 ring-amber-600/20 dark:bg-amber-500/10 dark:text-amber-300 dark:ring-amber-500/25',
  },
  shipped: {
    label: 'Shipped',
    dot: 'bg-sky-500',
    classes: 'bg-sky-50 text-sky-700 ring-sky-600/20 dark:bg-sky-500/10 dark:text-sky-300 dark:ring-sky-500/25',
  },
  delivered: {
    label: 'Delivered',
    dot: 'bg-emerald-500',
    classes: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20 dark:bg-emerald-500/10 dark:text-emerald-300 dark:ring-emerald-500/25',
  },
  cancelled: {
    label: 'Cancelled',
    dot: 'bg-rose-500',
    classes: 'bg-rose-50 text-rose-700 ring-rose-600/20 dark:bg-rose-500/10 dark:text-rose-300 dark:ring-rose-500/25',
  },
}

const badgeConfig = computed(() => MAP[props.status] || {
  label: props.status,
  dot: 'bg-slate-400',
  classes: 'bg-slate-100 text-slate-700 ring-slate-500/20 dark:bg-slate-800 dark:text-slate-300',
})
</script>
