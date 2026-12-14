<template>
  <div class="space-y-6">
    <!-- Header + Quick Actions -->
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Dashboard Overview
        </h1>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Live snapshot of stock levels, valuation, and 30-day movement trends.
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2">
        <button type="button" class="btn-emerald" @click="showSaleModal = true">
          <Receipt class="h-4 w-4" />
          Record Sale
        </button>
        <button type="button" class="btn-secondary" @click="openQuickMovement('stock_in')">
          <ArrowDownLeft class="h-4 w-4 text-emerald-600" />
          Stock In
        </button>
        <button type="button" class="btn-danger" @click="openQuickMovement('stock_out')">
          <ArrowUpRight class="h-4 w-4" />
          Stock Out
        </button>
        <button type="button" class="btn-primary" @click="showItemModal = true">
          <Plus class="h-4 w-4" />
          Add Item
        </button>
        <button type="button" class="btn-secondary" :disabled="exporting" @click="exportCsv">
          <Download class="h-4 w-4" />
          CSV
        </button>
      </div>
    </div>

    <LoadingSpinner v-if="loading && !overview" label="Loading dashboard analytics..." />

    <template v-else-if="overview">
      <!-- Empty Inventory Onboarding Banner (after clearing sample data) -->
      <div
        v-if="overview.kpis.total_skus === 0"
        class="card p-6 border-indigo-200 dark:border-indigo-800/70 bg-gradient-to-r from-indigo-50/80 via-white to-emerald-50/70 dark:from-indigo-950/30 dark:via-slate-900 dark:to-emerald-950/20"
      >
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div class="space-y-1">
            <h2 class="text-base font-bold text-slate-900 dark:text-white">
              Your inventory workspace is empty and ready for real stock data
            </h2>
            <p class="text-sm text-slate-600 dark:text-slate-400 max-w-2xl">
              Import 100+ items at once from a CSV or Excel spreadsheet (categories &amp; suppliers are auto-created), or set up your categories and suppliers manually.
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-2 shrink-0">
            <button type="button" class="btn-primary" @click="showBulkImport = true">
              <FileSpreadsheet class="h-4 w-4" />
              Bulk Import CSV / Excel
            </button>
            <RouterLink to="/categories" class="btn-secondary">Add Categories</RouterLink>
            <RouterLink to="/suppliers" class="btn-secondary">Add Suppliers</RouterLink>
          </div>
        </div>
      </div>

      <!-- KPI Cards -->
      <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <RouterLink
          to="/items"
          class="card p-5 hover:border-indigo-300 dark:hover:border-indigo-700 transition group"
        >
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Total SKUs
            </p>
            <div class="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-50 dark:bg-indigo-500/15 text-indigo-600 dark:text-indigo-400">
              <Boxes class="h-5 w-5" />
            </div>
          </div>
          <p class="mt-3 text-3xl font-bold font-mono text-slate-900 dark:text-white">
            {{ formatNumber(overview.kpis.total_skus) }}
          </p>
          <p class="mt-1.5 text-xs text-slate-500 dark:text-slate-400">
            <span class="font-semibold text-slate-700 dark:text-slate-200">{{ formatNumber(overview.kpis.total_units) }}</span> total units in stock
          </p>
        </RouterLink>

        <RouterLink
          to="/reports"
          class="card p-5 hover:border-emerald-300 dark:hover:border-emerald-700 transition group"
        >
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Total Inventory Value
            </p>
            <div class="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 dark:bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
              <DollarSign class="h-5 w-5" />
            </div>
          </div>
          <p class="mt-3 text-3xl font-bold font-mono text-slate-900 dark:text-white">
            {{ formatPrimaryCurrency(overview.kpis.total_inventory_value) }}
          </p>
          <p v-if="formatSecondaryCurrency(overview.kpis.total_inventory_value)" class="text-xs font-mono font-semibold text-slate-500 dark:text-slate-400 mt-0.5">
            {{ formatSecondaryCurrency(overview.kpis.total_inventory_value) }}
          </p>
          <p class="mt-1.5 text-xs text-slate-500 dark:text-slate-400">
            Retail value: <span class="font-semibold text-emerald-600 dark:text-emerald-400">{{ formatPrimaryCurrency(overview.kpis.total_retail_value) }}</span>
          </p>
        </RouterLink>

        <RouterLink
          :to="{ name: 'items', query: { status: 'low_stock' } }"
          class="card p-5 hover:border-amber-300 dark:hover:border-amber-700 transition group"
        >
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Low Stock Items
            </p>
            <div class="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 dark:bg-amber-500/15 text-amber-600 dark:text-amber-400">
              <AlertTriangle class="h-5 w-5" />
            </div>
          </div>
          <p class="mt-3 text-3xl font-bold font-mono text-amber-600 dark:text-amber-400">
            {{ formatNumber(overview.kpis.low_stock_count) }}
          </p>
          <p class="mt-1.5 text-xs text-slate-500 dark:text-slate-400">
            At or below reorder threshold
          </p>
        </RouterLink>

        <RouterLink
          :to="{ name: 'items', query: { status: 'out_of_stock' } }"
          class="card p-5 hover:border-rose-300 dark:hover:border-rose-700 transition group"
        >
          <div class="flex items-center justify-between">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Out-of-Stock Items
            </p>
            <div class="flex h-9 w-9 items-center justify-center rounded-xl bg-rose-50 dark:bg-rose-500/15 text-rose-600 dark:text-rose-400">
              <PackageX class="h-5 w-5" />
            </div>
          </div>
          <p class="mt-3 text-3xl font-bold font-mono text-rose-600 dark:text-rose-400">
            {{ formatNumber(overview.kpis.out_of_stock_count) }}
          </p>
          <p class="mt-1.5 text-xs text-slate-500 dark:text-slate-400">
            Immediate restock required
          </p>
        </RouterLink>
      </div>

      <!-- Sales Summary by Payment Method -->
      <div v-if="overview.sales_summary" class="card p-5 space-y-4">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 class="text-base font-semibold text-slate-900 dark:text-white">
              Sales &amp; Payment Method Summary
            </h2>
            <p class="text-xs text-slate-500 dark:text-slate-400">
              Revenue breakdown across ABA, Wing, ACLEDA, KHQR, Cash, and total discounts given
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <span class="rounded-lg bg-emerald-50 dark:bg-emerald-500/15 px-3 py-1.5 text-xs font-semibold text-emerald-700 dark:text-emerald-300 font-mono">
              Paid: {{ formatPrimaryCurrency(overview.sales_summary.total_paid_revenue) }}
            </span>
            <span
              v-if="overview.sales_summary.total_unpaid_amount > 0"
              class="rounded-lg bg-rose-50 dark:bg-rose-500/15 px-3 py-1.5 text-xs font-semibold text-rose-700 dark:text-rose-300 font-mono"
            >
              Unpaid: {{ formatPrimaryCurrency(overview.sales_summary.total_unpaid_amount) }}
            </span>
            <span class="rounded-lg bg-amber-50 dark:bg-amber-500/15 px-3 py-1.5 text-xs font-semibold text-amber-700 dark:text-amber-300 font-mono">
              Discounts: {{ formatPrimaryCurrency(overview.sales_summary.total_discounts_given) }}
            </span>
            <RouterLink to="/sales" class="btn-secondary text-xs py-1.5">
              Sales History
              <ArrowRight class="h-3.5 w-3.5" />
            </RouterLink>
          </div>
        </div>

        <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <RouterLink
            v-for="row in overview.sales_summary.by_payment_method"
            :key="row.payment_method"
            :to="{ name: 'sales', query: { payment_method: row.payment_method } }"
            class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/50 p-3 hover:border-indigo-300 dark:hover:border-indigo-700 transition"
          >
            <div class="flex items-center justify-between gap-1">
              <PaymentMethodBadge :method="row.payment_method" />
              <span class="text-[11px] font-mono text-slate-500">{{ row.sales_count }}x</span>
            </div>
            <p class="mt-2.5 text-lg font-bold font-mono text-slate-900 dark:text-white">
              {{ formatPrimaryCurrency(row.total_amount) }}
            </p>
            <p v-if="formatSecondaryCurrency(row.total_amount)" class="text-[10px] font-mono text-slate-500 dark:text-slate-400">
              {{ formatSecondaryCurrency(row.total_amount) }}
            </p>
            <p class="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
              Paid: {{ formatPrimaryCurrency(row.paid_amount) }}
            </p>
          </RouterLink>
        </div>
      </div>

      <!-- Charts Row -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div class="card p-5 lg:col-span-7">
          <div class="flex items-center justify-between mb-4">
            <div>
              <h2 class="text-base font-semibold text-slate-900 dark:text-white">
                Stock-In vs. Stock-Out Trends
              </h2>
              <p class="text-xs text-slate-500 dark:text-slate-400">Daily unit flow over the last 30 days</p>
            </div>
            <RouterLink to="/reports" class="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:underline">
              Full Report →
            </RouterLink>
          </div>
          <StockTrendChart :data="overview.stock_trends_30d" />
        </div>

        <div class="card p-5 lg:col-span-5">
          <div class="flex items-center justify-between mb-4">
            <div>
              <h2 class="text-base font-semibold text-slate-900 dark:text-white">
                Stock by Category
              </h2>
              <p class="text-xs text-slate-500 dark:text-slate-400">Distribution across product lines</p>
            </div>
            <div class="inline-flex rounded-lg bg-slate-100 dark:bg-slate-800 p-0.5 text-xs">
              <button
                type="button"
                class="rounded-md px-2.5 py-1 font-medium transition"
                :class="distributionMetric === 'units' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
                @click="distributionMetric = 'units'"
              >
                Units
              </button>
              <button
                type="button"
                class="rounded-md px-2.5 py-1 font-medium transition"
                :class="distributionMetric === 'value' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
                @click="distributionMetric = 'value'"
              >
                Value
              </button>
            </div>
          </div>
          <CategoryDistributionChart :data="overview.category_distribution" :metric="distributionMetric" />
        </div>
      </div>

      <!-- Recent Stock Movement Log -->
      <div class="card overflow-hidden">
        <div class="flex items-center justify-between px-5 py-4 border-b border-slate-200/80 dark:border-slate-800">
          <div>
            <h2 class="text-base font-semibold text-slate-900 dark:text-white">
              Recent Stock Movements
            </h2>
            <p class="text-xs text-slate-500 dark:text-slate-400">
              Latest inbound restocks, dispatches, and inventory audits
            </p>
          </div>
          <RouterLink to="/movements" class="btn-secondary text-xs py-1.5">
            View Full Ledger
            <ArrowRight class="h-3.5 w-3.5" />
          </RouterLink>
        </div>

        <div v-if="overview.recent_movements.length === 0">
          <EmptyState
            title="No stock movements recorded yet"
            description="Record a Stock In, Stock Out, or Adjustment to see live audit activity here."
          />
        </div>

        <div v-else class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200/80 dark:divide-slate-800 text-sm">
            <thead class="bg-slate-50/80 dark:bg-slate-800/50 text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <tr>
                <th class="px-5 py-3 text-left font-semibold">Item</th>
                <th class="px-4 py-3 text-left font-semibold">Type</th>
                <th class="px-4 py-3 text-right font-semibold">Delta</th>
                <th class="px-4 py-3 text-left font-semibold">Reason / Note</th>
                <th class="px-4 py-3 text-left font-semibold">Recorded By</th>
                <th class="px-5 py-3 text-right font-semibold">Time</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80">
              <tr
                v-for="m in overview.recent_movements"
                :key="m.id"
                class="hover:bg-slate-50/80 dark:hover:bg-slate-800/40 transition"
              >
                <td class="px-5 py-3.5">
                  <p class="font-medium text-slate-900 dark:text-slate-100">{{ m.item_name }}</p>
                  <p class="text-xs font-mono text-slate-500">{{ m.item_sku }}</p>
                </td>
                <td class="px-4 py-3.5">
                  <StatusBadge :status="m.movement_type" />
                </td>
                <td class="px-4 py-3.5 text-right font-mono font-semibold">
                  <span
                    :class="
                      m.quantity_change > 0
                        ? 'text-emerald-600 dark:text-emerald-400'
                        : 'text-rose-600 dark:text-rose-400'
                    "
                  >
                    {{ m.quantity_change > 0 ? '+' : '' }}{{ m.quantity_change }} {{ m.item_unit }}
                  </span>
                </td>
                <td class="px-4 py-3.5 text-slate-600 dark:text-slate-300 max-w-xs truncate">
                  {{ m.note || '—' }}
                </td>
                <td class="px-4 py-3.5 text-slate-600 dark:text-slate-300">
                  <span class="inline-flex items-center gap-1.5 text-xs font-medium">
                    <User class="h-3.5 w-3.5 text-slate-400" />
                    {{ m.username }}
                  </span>
                </td>
                <td class="px-5 py-3.5 text-right text-xs text-slate-500 dark:text-slate-400 whitespace-nowrap" :title="formatDateTime(m.created_at)">
                  {{ formatRelativeTime(m.created_at) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>

    <!-- Modals -->
    <ItemFormModal v-model="showItemModal" @saved="fetchOverview" />
    <BulkImportModal v-model="showBulkImport" @imported="fetchOverview" />
    <RecordSaleModal v-model="showSaleModal" @saved="fetchOverview" />
    <QuickMovementModal
      v-model="showMovementModal"
      :default-type="quickMovementType"
      @recorded="fetchOverview"
    />
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import {
  AlertTriangle,
  ArrowDownLeft,
  ArrowRight,
  ArrowUpRight,
  Boxes,
  DollarSign,
  Download,
  FileSpreadsheet,
  PackageX,
  Plus,
  Receipt,
  User,
} from 'lucide-vue-next'
import api, { downloadCsv } from '@/services/api'
import { useToastStore } from '@/stores/toast'
import {
  extractErrorMessage,
  formatDateTime,
  formatNumber,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
  formatRelativeTime,
} from '@/utils/formatters'
import CategoryDistributionChart from '@/components/charts/CategoryDistributionChart.vue'
import StockTrendChart from '@/components/charts/StockTrendChart.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import PaymentMethodBadge from '@/components/common/PaymentMethodBadge.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import ItemFormModal from '@/components/modals/ItemFormModal.vue'
import BulkImportModal from '@/components/modals/BulkImportModal.vue'
import QuickMovementModal from '@/components/modals/QuickMovementModal.vue'
import RecordSaleModal from '@/components/modals/RecordSaleModal.vue'

const toast = useToastStore()

const loading = ref(true)
const exporting = ref(false)
const overview = ref(null)
const distributionMetric = ref('units')
const showItemModal = ref(false)
const showBulkImport = ref(false)
const showSaleModal = ref(false)
const showMovementModal = ref(false)
const quickMovementType = ref('stock_in')

async function fetchOverview() {
  loading.value = true
  try {
    const { data } = await api.get('/api/dashboard/overview', { params: { days: 30 } })
    overview.value = data
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load dashboard overview.'))
  } finally {
    loading.value = false
  }
}

function openQuickMovement(type) {
  quickMovementType.value = type
  showMovementModal.value = true
}

async function exportCsv() {
  exporting.value = true
  try {
    await downloadCsv('/api/items/export/csv', {}, 'doudi-inventory.csv')
    toast.success('Inventory CSV exported.')
  } catch (err) {
    toast.error(extractErrorMessage(err, 'CSV export failed.'))
  } finally {
    exporting.value = false
  }
}

onMounted(fetchOverview)
</script>
