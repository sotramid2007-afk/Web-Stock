<template>
  <div class="space-y-6">
    <!-- Header & Report Tabs -->
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Inventory Reports & Analytics
        </h1>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Filterable stock valuation breakdown and date-range movement audit reports.
        </p>
      </div>

      <div class="inline-flex rounded-xl bg-slate-200/70 dark:bg-slate-800 p-1 text-sm font-semibold">
        <button
          type="button"
          class="rounded-lg px-4 py-1.5 transition"
          :class="activeTab === 'valuation' ? 'bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-sm' : 'text-slate-600 dark:text-slate-400'"
          @click="activeTab = 'valuation'"
        >
          Stock Valuation
        </button>
        <button
          type="button"
          class="rounded-lg px-4 py-1.5 transition"
          :class="activeTab === 'movements' ? 'bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-sm' : 'text-slate-600 dark:text-slate-400'"
          @click="activeTab = 'movements'"
        >
          Movement History
        </button>
      </div>
    </div>

    <!-- STOCK VALUATION TAB -->
    <template v-if="activeTab === 'valuation'">
      <div class="no-print card p-4 flex flex-wrap items-end gap-3">
        <div class="w-full sm:w-44">
          <label class="form-label">Category</label>
          <select v-model="valFilters.category_id" class="input-field text-xs">
            <option value="">All Categories</option>
            <option v-for="cat in inventory.categories" :key="cat.id" :value="String(cat.id)">
              {{ cat.name }}
            </option>
          </select>
        </div>
        <div class="w-full sm:w-44">
          <label class="form-label">Supplier</label>
          <select v-model="valFilters.supplier_id" class="input-field text-xs">
            <option value="">All Suppliers</option>
            <option v-for="sup in inventory.suppliers" :key="sup.id" :value="String(sup.id)">
              {{ sup.name }}
            </option>
          </select>
        </div>
        <div class="w-full sm:w-36">
          <label class="form-label">Stock Status</label>
          <select v-model="valFilters.stock_status" class="input-field text-xs">
            <option value="">All Statuses</option>
            <option value="in_stock">In Stock</option>
            <option value="low_stock">Low Stock</option>
            <option value="out_of_stock">Out of Stock</option>
          </select>
        </div>
        <div class="w-full sm:w-36">
          <label class="form-label">Updated From</label>
          <input v-model="valFilters.start_date" type="date" class="input-field text-xs" />
        </div>
        <div class="w-full sm:w-36">
          <label class="form-label">Updated To</label>
          <input v-model="valFilters.end_date" type="date" class="input-field text-xs" />
        </div>
        <div class="ml-auto flex flex-wrap items-center gap-2">
          <button type="button" class="btn-secondary text-xs" @click="resetValuationFilters">Reset</button>
          <button type="button" class="btn-secondary text-xs" @click="openReportPrint('print')">
            <Printer class="h-4 w-4" />
            Print Stock Sheet
          </button>
          <button type="button" class="btn-secondary text-xs" @click="openReportPrint('pdf')">
            <FileDown class="h-4 w-4" />
            Download PDF
          </button>
          <button type="button" class="btn-primary text-xs" @click="exportValuationCsv">
            <Download class="h-4 w-4" />
            Export CSV
          </button>
        </div>
      </div>

      <LoadingSpinner v-if="loadingVal && !valuation" label="Calculating stock valuation..." />

      <template v-else-if="valuation">
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="card p-4">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Total Cost Value</p>
            <p class="mt-2 text-2xl font-bold font-mono text-slate-900 dark:text-white">
              {{ formatCurrency(valuation.total_cost_value) }}
            </p>
            <p class="text-xs text-slate-500 mt-1">{{ valuation.total_skus }} SKUs · {{ formatNumber(valuation.total_units) }} units</p>
          </div>
          <div class="card p-4">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Total Retail Value</p>
            <p class="mt-2 text-2xl font-bold font-mono text-indigo-600 dark:text-indigo-400">
              {{ formatCurrency(valuation.total_retail_value) }}
            </p>
            <p class="text-xs text-slate-500 mt-1">At current selling prices</p>
          </div>
          <div class="card p-4">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Potential Gross Profit</p>
            <p class="mt-2 text-2xl font-bold font-mono text-emerald-600 dark:text-emerald-400">
              {{ formatCurrency(valuation.total_potential_profit) }}
            </p>
            <p class="text-xs text-slate-500 mt-1">Retail minus cost basis</p>
          </div>
          <div class="card p-4">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Avg. Gross Margin</p>
            <p class="mt-2 text-2xl font-bold font-mono text-slate-900 dark:text-white">
              {{ valuation.average_margin_percent.toFixed(1) }}%
            </p>
            <p class="text-xs text-slate-500 mt-1">Weighted across filtered stock</p>
          </div>
        </div>

        <!-- Category Valuation Breakdown -->
        <div class="card overflow-hidden">
          <div class="px-5 py-4 border-b border-slate-200/80 dark:border-slate-800">
            <h2 class="text-base font-semibold text-slate-900 dark:text-white">Valuation by Category</h2>
          </div>
          <div class="overflow-x-auto">
            <table class="min-w-full divide-y divide-slate-200/80 dark:divide-slate-800 text-sm">
              <thead class="bg-slate-50/80 dark:bg-slate-800/50 text-xs uppercase tracking-wider text-slate-500">
                <tr>
                  <th class="px-5 py-3 text-left font-semibold">Category</th>
                  <th class="px-4 py-3 text-right font-semibold">SKUs</th>
                  <th class="px-4 py-3 text-right font-semibold">Units</th>
                  <th class="px-4 py-3 text-right font-semibold">Cost Value</th>
                  <th class="px-4 py-3 text-right font-semibold">Retail Value</th>
                  <th class="px-4 py-3 text-right font-semibold">Est. Profit</th>
                  <th class="px-5 py-3 text-right font-semibold">Margin</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80 font-mono">
                <tr v-for="row in valuation.by_category" :key="row.category_id" class="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td class="px-5 py-3 font-sans font-semibold text-slate-900 dark:text-white">{{ row.category_name }}</td>
                  <td class="px-4 py-3 text-right">{{ row.sku_count }}</td>
                  <td class="px-4 py-3 text-right">{{ formatNumber(row.total_units) }}</td>
                  <td class="px-4 py-3 text-right">{{ formatCurrency(row.cost_value) }}</td>
                  <td class="px-4 py-3 text-right">{{ formatCurrency(row.retail_value) }}</td>
                  <td class="px-4 py-3 text-right text-emerald-600 dark:text-emerald-400 font-semibold">{{ formatCurrency(row.potential_profit) }}</td>
                  <td class="px-5 py-3 text-right">{{ row.margin_percent.toFixed(1) }}%</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- Item-Level Valuation Table -->
        <div class="card overflow-hidden">
          <div class="px-5 py-4 border-b border-slate-200/80 dark:border-slate-800">
            <h2 class="text-base font-semibold text-slate-900 dark:text-white">SKU-Level Valuation Details</h2>
          </div>
          <EmptyState
            v-if="valuation.items.length === 0"
            title="No items in this valuation range"
            description="Adjust your category, supplier, or date filter."
          />
          <div v-else class="overflow-x-auto">
            <table class="min-w-full divide-y divide-slate-200/80 dark:divide-slate-800 text-sm">
              <thead class="bg-slate-50/80 dark:bg-slate-800/50 text-xs uppercase tracking-wider text-slate-500">
                <tr>
                  <th class="px-5 py-3 text-left font-semibold">SKU / Name</th>
                  <th class="px-4 py-3 text-left font-semibold">Category</th>
                  <th class="px-4 py-3 text-right font-semibold">Qty</th>
                  <th class="px-4 py-3 text-right font-semibold">Unit Cost</th>
                  <th class="px-4 py-3 text-right font-semibold">Cost Value</th>
                  <th class="px-5 py-3 text-right font-semibold">Retail Value</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80">
                <tr v-for="item in valuation.items" :key="item.id" class="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td class="px-5 py-3">
                    <p class="font-medium text-slate-900 dark:text-slate-100">{{ item.name }}</p>
                    <p class="text-xs font-mono text-slate-500">{{ item.sku }}</p>
                  </td>
                  <td class="px-4 py-3 text-slate-600 dark:text-slate-300">{{ item.category_name }}</td>
                  <td class="px-4 py-3 text-right font-mono">{{ item.quantity }} {{ item.unit }}</td>
                  <td class="px-4 py-3 text-right font-mono">{{ formatCurrency(item.cost_price) }}</td>
                  <td class="px-4 py-3 text-right font-mono font-semibold">{{ formatCurrency(item.inventory_value) }}</td>
                  <td class="px-5 py-3 text-right font-mono text-indigo-600 dark:text-indigo-400 font-semibold">{{ formatCurrency(item.retail_value) }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </template>
    </template>

    <!-- MOVEMENT HISTORY REPORT TAB -->
    <template v-else>
      <div class="no-print card p-4 flex flex-wrap items-end gap-3">
        <div class="w-full sm:w-40">
          <label class="form-label">Start Date</label>
          <input v-model="movFilters.start_date" type="date" class="input-field text-xs" />
        </div>
        <div class="w-full sm:w-40">
          <label class="form-label">End Date</label>
          <input v-model="movFilters.end_date" type="date" class="input-field text-xs" />
        </div>
        <div class="w-full sm:w-40">
          <label class="form-label">Movement Type</label>
          <select v-model="movFilters.movement_type" class="input-field text-xs">
            <option value="">All Types</option>
            <option value="stock_in">Stock In</option>
            <option value="stock_out">Stock Out</option>
            <option value="adjustment">Adjustment</option>
          </select>
        </div>
        <div class="w-full sm:w-48">
          <label class="form-label">Category</label>
          <select v-model="movFilters.category_id" class="input-field text-xs">
            <option value="">All Categories</option>
            <option v-for="cat in inventory.categories" :key="cat.id" :value="String(cat.id)">
              {{ cat.name }}
            </option>
          </select>
        </div>
        <div class="ml-auto flex flex-wrap items-center gap-2">
          <button type="button" class="btn-secondary text-xs" @click="resetMovementFilters">Last 30d</button>
          <button type="button" class="btn-secondary text-xs" @click="openReportPrint('print')">
            <Printer class="h-4 w-4" />
            Print Stock Sheet
          </button>
          <button type="button" class="btn-secondary text-xs" @click="openReportPrint('pdf')">
            <FileDown class="h-4 w-4" />
            Download PDF
          </button>
          <button type="button" class="btn-primary text-xs" @click="exportMovementsCsv">
            <Download class="h-4 w-4" />
            Export CSV
          </button>
        </div>
      </div>

      <LoadingSpinner v-if="loadingMov && !movementReport" label="Generating movement report..." />

      <template v-else-if="movementReport">
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div class="card p-4">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Transactions</p>
            <p class="mt-2 text-2xl font-bold font-mono text-slate-900 dark:text-white">
              {{ formatNumber(movementReport.summary.total_transactions) }}
            </p>
          </div>
          <div class="card p-4">
            <p class="text-xs font-semibold uppercase tracking-wider text-emerald-600 dark:text-emerald-400">Total Stock In</p>
            <p class="mt-2 text-2xl font-bold font-mono text-emerald-600 dark:text-emerald-400">
              +{{ formatNumber(movementReport.summary.total_stock_in) }}
            </p>
          </div>
          <div class="card p-4">
            <p class="text-xs font-semibold uppercase tracking-wider text-rose-600 dark:text-rose-400">Total Stock Out</p>
            <p class="mt-2 text-2xl font-bold font-mono text-rose-600 dark:text-rose-400">
              -{{ formatNumber(movementReport.summary.total_stock_out) }}
            </p>
          </div>
          <div class="card p-4">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Net Stock Change</p>
            <p
              class="mt-2 text-2xl font-bold font-mono"
              :class="movementReport.summary.net_change >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'"
            >
              {{ movementReport.summary.net_change >= 0 ? '+' : '' }}{{ formatNumber(movementReport.summary.net_change) }}
            </p>
          </div>
        </div>

        <div class="card p-5">
          <h2 class="text-base font-semibold text-slate-900 dark:text-white mb-4">
            Daily Stock Flow Trend
          </h2>
          <StockTrendChart :data="movementReport.daily_breakdown" />
        </div>

        <div class="card overflow-hidden">
          <div class="px-5 py-4 border-b border-slate-200/80 dark:border-slate-800">
            <h2 class="text-base font-semibold text-slate-900 dark:text-white">
              Detailed Movement Audit ({{ movementReport.movements.length }} entries)
            </h2>
          </div>

          <EmptyState
            v-if="movementReport.movements.length === 0"
            title="No stock movements in selected date range"
            description="Try expanding the start or end date filters."
          />

          <div v-else class="overflow-x-auto">
            <table class="min-w-full divide-y divide-slate-200/80 dark:divide-slate-800 text-sm">
              <thead class="bg-slate-50/80 dark:bg-slate-800/50 text-xs uppercase tracking-wider text-slate-500">
                <tr>
                  <th class="px-4 py-3 text-left font-semibold">Date & Time</th>
                  <th class="px-4 py-3 text-left font-semibold">Item / SKU</th>
                  <th class="px-4 py-3 text-left font-semibold">Type</th>
                  <th class="px-4 py-3 text-right font-semibold">Delta</th>
                  <th class="px-4 py-3 text-left font-semibold">User</th>
                  <th class="px-4 py-3 text-left font-semibold">Note</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80">
                <tr v-for="m in movementReport.movements" :key="m.id" class="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td class="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">{{ formatDateTime(m.created_at) }}</td>
                  <td class="px-4 py-3">
                    <p class="font-medium text-slate-900 dark:text-slate-100">{{ m.item_name }}</p>
                    <p class="text-xs font-mono text-slate-500">{{ m.item_sku }}</p>
                  </td>
                  <td class="px-4 py-3"><StatusBadge :status="m.movement_type" /></td>
                  <td class="px-4 py-3 text-right font-mono font-semibold whitespace-nowrap">
                    <span :class="m.quantity_change > 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'">
                      {{ m.quantity_change > 0 ? '+' : '' }}{{ m.quantity_change }} {{ m.item_unit }}
                    </span>
                  </td>
                  <td class="px-4 py-3 text-xs font-medium">{{ m.username }}</td>
                  <td class="px-4 py-3 text-xs text-slate-600 dark:text-slate-300 max-w-xs">{{ m.note || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </template>
    </template>

    <StockPrintPreviewModal
      v-model="showPrintModal"
      report-title="Inventory Stock Valuation Report"
      :initial-mode="printInitialMode"
      :filters="reportPrintFilters"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { Download, FileDown, Printer } from 'lucide-vue-next'
import api, { downloadCsv } from '@/services/api'
import { useInventoryStore } from '@/stores/inventory'
import { useToastStore } from '@/stores/toast'
import { extractErrorMessage, formatCurrency, formatDateTime, formatNumber } from '@/utils/formatters'
import StockTrendChart from '@/components/charts/StockTrendChart.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import StockPrintPreviewModal from '@/components/modals/StockPrintPreviewModal.vue'

const inventory = useInventoryStore()
const toast = useToastStore()

const activeTab = ref('valuation')
const showPrintModal = ref(false)
const printInitialMode = ref('print')

function isoDateDaysAgo(daysAgo) {
  const d = new Date()
  d.setDate(d.getDate() - daysAgo)
  return d.toISOString().slice(0, 10)
}

const valFilters = reactive({
  category_id: '',
  supplier_id: '',
  stock_status: '',
  start_date: '',
  end_date: '',
})

const reportPrintFilters = computed(() => {
  if (activeTab.value === 'valuation') {
    return {
      category_id: valFilters.category_id,
      supplier_id: valFilters.supplier_id,
      stock_status: valFilters.stock_status,
      start_date: valFilters.start_date,
      end_date: valFilters.end_date,
      sort_by: 'sku',
      sort_dir: 'asc',
    }
  }
  return {
    category_id: movFilters.category_id,
    start_date: movFilters.start_date,
    end_date: movFilters.end_date,
    sort_by: 'sku',
    sort_dir: 'asc',
  }
})

function openReportPrint(mode) {
  printInitialMode.value = mode
  showPrintModal.value = true
}

const movFilters = reactive({
  start_date: isoDateDaysAgo(30),
  end_date: isoDateDaysAgo(0),
  movement_type: '',
  category_id: '',
})

const loadingVal = ref(false)
const valuation = ref(null)

const loadingMov = ref(false)
const movementReport = ref(null)

function buildValParams() {
  const p = {}
  if (valFilters.category_id) p.category_id = Number(valFilters.category_id)
  if (valFilters.supplier_id) p.supplier_id = Number(valFilters.supplier_id)
  if (valFilters.stock_status) p.stock_status = valFilters.stock_status
  if (valFilters.start_date) p.start_date = valFilters.start_date
  if (valFilters.end_date) p.end_date = valFilters.end_date
  return p
}

function buildMovParams() {
  const p = {}
  if (movFilters.start_date) p.start_date = movFilters.start_date
  if (movFilters.end_date) p.end_date = movFilters.end_date
  if (movFilters.movement_type) p.movement_type = movFilters.movement_type
  if (movFilters.category_id) p.category_id = Number(movFilters.category_id)
  return p
}

async function fetchValuation() {
  loadingVal.value = true
  try {
    const { data } = await api.get('/api/reports/valuation', { params: buildValParams() })
    valuation.value = data
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load valuation report.'))
  } finally {
    loadingVal.value = false
  }
}

async function fetchMovementReport() {
  loadingMov.value = true
  try {
    const { data } = await api.get('/api/reports/movements', { params: buildMovParams() })
    movementReport.value = data
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load movement history report.'))
  } finally {
    loadingMov.value = false
  }
}

watch(() => ({ ...valFilters }), fetchValuation)
watch(() => ({ ...movFilters }), fetchMovementReport)

function resetValuationFilters() {
  valFilters.category_id = ''
  valFilters.supplier_id = ''
  valFilters.stock_status = ''
  valFilters.start_date = ''
  valFilters.end_date = ''
}

function resetMovementFilters() {
  movFilters.start_date = isoDateDaysAgo(30)
  movFilters.end_date = isoDateDaysAgo(0)
  movFilters.movement_type = ''
  movFilters.category_id = ''
}

async function exportValuationCsv() {
  try {
    await downloadCsv('/api/reports/valuation/csv', buildValParams(), 'voltstock-valuation-report.csv')
    toast.success('Valuation report CSV downloaded.')
  } catch (err) {
    toast.error(extractErrorMessage(err, 'CSV export failed.'))
  }
}

async function exportMovementsCsv() {
  try {
    await downloadCsv('/api/reports/movements/csv', buildMovParams(), 'voltstock-movement-history.csv')
    toast.success('Movement report CSV downloaded.')
  } catch (err) {
    toast.error(extractErrorMessage(err, 'CSV export failed.'))
  }
}

onMounted(() => {
  fetchValuation()
  fetchMovementReport()
})
</script>
