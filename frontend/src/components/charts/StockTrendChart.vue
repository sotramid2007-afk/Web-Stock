<template>
  <div class="relative h-64 w-full">
    <Line v-if="data.length > 0" :data="chartData" :options="chartOptions" />
    <div v-else class="flex h-full items-center justify-center text-sm text-slate-400">
      No stock movement activity in this period.
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import {
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Tooltip,
} from 'chart.js'
import { Line } from 'vue-chartjs'
import { useThemeStore } from '@/stores/theme'
import { formatShortDate } from '@/utils/formatters'

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Tooltip, Legend, Filler)

const props = defineProps({
  data: {
    type: Array,
    default: () => [],
  },
})

const theme = useThemeStore()

const chartData = computed(() => ({
  labels: props.data.map((p) => formatShortDate(p.date)),
  datasets: [
    {
      label: 'Stock In',
      data: props.data.map((p) => p.stock_in),
      borderColor: '#10b981',
      backgroundColor: 'rgba(16, 185, 129, 0.14)',
      borderWidth: 2.2,
      pointRadius: 2.5,
      pointHoverRadius: 5,
      tension: 0.35,
      fill: true,
    },
    {
      label: 'Stock Out',
      data: props.data.map((p) => p.stock_out),
      borderColor: '#f43f5e',
      backgroundColor: 'rgba(244, 63, 94, 0.12)',
      borderWidth: 2.2,
      pointRadius: 2.5,
      pointHoverRadius: 5,
      tension: 0.35,
      fill: true,
    },
  ],
}))

const chartOptions = computed(() => ({
  responsive: true,
  maintainAspectRatio: false,
  interaction: {
    mode: 'index',
    intersect: false,
  },
  plugins: {
    legend: {
      position: 'top',
      align: 'end',
      labels: {
        color: theme.isDark ? '#cbd5e1' : '#475569',
        usePointStyle: true,
        pointStyle: 'circle',
        padding: 16,
        font: { size: 12, family: 'Inter, sans-serif' },
      },
    },
    tooltip: {
      backgroundColor: theme.isDark ? '#1e293b' : '#0f172a',
      titleColor: '#f8fafc',
      bodyColor: '#e2e8f0',
      padding: 10,
      cornerRadius: 8,
    },
  },
  scales: {
    x: {
      grid: { display: false },
      ticks: {
        color: theme.isDark ? '#94a3b8' : '#64748b',
        maxTicksLimit: 8,
        font: { size: 11 },
      },
    },
    y: {
      beginAtZero: true,
      grid: {
        color: theme.isDark ? 'rgba(148, 163, 184, 0.1)' : 'rgba(148, 163, 184, 0.2)',
      },
      ticks: {
        precision: 0,
        color: theme.isDark ? '#94a3b8' : '#64748b',
        font: { size: 11 },
      },
    },
  },
}))
</script>
