<template>
  <div class="relative h-64 w-full">
    <Doughnut v-if="hasData" :data="chartData" :options="chartOptions" />
    <div v-else class="flex h-full items-center justify-center text-sm text-slate-400">
      No category stock data available.
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { ArcElement, Chart as ChartJS, Legend, Tooltip } from 'chart.js'
import { Doughnut } from 'vue-chartjs'
import { useThemeStore } from '@/stores/theme'
import { formatCurrency, formatNumber } from '@/utils/formatters'

ChartJS.register(ArcElement, Tooltip, Legend)

const props = defineProps({
  data: {
    type: Array,
    default: () => [],
  },
  metric: {
    type: String,
    default: 'units', // 'units' | 'value'
  },
})

const theme = useThemeStore()

const PALETTE = [
  '#4f46e5',
  '#0ea5e9',
  '#10b981',
  '#f59e0b',
  '#ec4899',
  '#8b5cf6',
  '#14b8a6',
  '#f97316',
]

const hasData = computed(() =>
  props.data.some((d) => (props.metric === 'value' ? d.total_value : d.total_units) > 0)
)

const chartData = computed(() => ({
  labels: props.data.map((d) => d.category_name),
  datasets: [
    {
      data: props.data.map((d) => (props.metric === 'value' ? d.total_value : d.total_units)),
      backgroundColor: props.data.map((_, i) => PALETTE[i % PALETTE.length]),
      borderColor: theme.isDark ? '#0f172a' : '#ffffff',
      borderWidth: 3,
      hoverOffset: 6,
    },
  ],
}))

const chartOptions = computed(() => ({
  responsive: true,
  maintainAspectRatio: false,
  cutout: '64%',
  plugins: {
    legend: {
      position: 'right',
      labels: {
        color: theme.isDark ? '#cbd5e1' : '#475569',
        usePointStyle: true,
        pointStyle: 'circle',
        padding: 14,
        font: { size: 12, family: 'Inter, sans-serif' },
      },
    },
    tooltip: {
      backgroundColor: theme.isDark ? '#1e293b' : '#0f172a',
      titleColor: '#f8fafc',
      bodyColor: '#e2e8f0',
      padding: 10,
      cornerRadius: 8,
      callbacks: {
        label(ctx) {
          const item = props.data[ctx.dataIndex]
          if (!item) return ''
          if (props.metric === 'value') {
            return ` ${formatCurrency(item.total_value)} (${formatNumber(item.total_units)} units)`
          }
          return ` ${formatNumber(item.total_units)} units (${formatCurrency(item.total_value)})`
        },
      },
    },
  },
}))
</script>
