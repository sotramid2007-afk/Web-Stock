<template>
  <ModalDialog
    :model-value="modelValue"
    title="Print Preview & A4 PDF Export"
    subtitle="Review the formatted A4 stock sheet before printing or downloading PDF"
    size="2xl"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <!-- Preview Controls Toolbar -->
    <div class="no-print flex flex-wrap items-center justify-between gap-3 pb-4 mb-4 border-b border-slate-200 dark:border-slate-800">
      <div class="flex flex-wrap items-center gap-3">
        <div class="inline-flex rounded-lg bg-slate-100 dark:bg-slate-800 p-0.5 text-xs font-semibold">
          <button
            type="button"
            class="rounded-md px-3 py-1.5 transition"
            :class="orientation === 'landscape' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
            @click="orientation = 'landscape'"
          >
            A4 Landscape
          </button>
          <button
            type="button"
            class="rounded-md px-3 py-1.5 transition"
            :class="orientation === 'portrait' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
            @click="orientation = 'portrait'"
          >
            A4 Portrait
          </button>
        </div>

        <span v-if="reportData" class="text-xs text-slate-500 dark:text-slate-400">
          <strong class="text-slate-800 dark:text-slate-200">{{ formatNumber(reportData.summary.total_items) }}</strong> matching SKU(s) · Est.
          <strong class="text-slate-800 dark:text-slate-200">{{ estimatedPages }}</strong> A4 page(s)
        </span>
      </div>

      <div class="flex items-center gap-2">
        <button
          type="button"
          :class="initialMode === 'print' ? 'btn-primary' : 'btn-secondary'"
          :disabled="loading || !reportData || reportData.items.length === 0"
          @click="handleBrowserPrint"
        >
          <Printer class="h-4 w-4" />
          Print Now
        </button>
        <button
          type="button"
          :class="initialMode === 'pdf' ? 'btn-primary' : 'btn-emerald'"
          :disabled="loading || generatingPdf || !reportData || reportData.items.length === 0"
          @click="handleDownloadPdf"
        >
          <Loader2 v-if="generatingPdf" class="h-4 w-4 animate-spin" />
          <FileDown v-else class="h-4 w-4" />
          {{ generatingPdf ? 'Generating PDF...' : 'Download A4 PDF' }}
        </button>
      </div>
    </div>

    <LoadingSpinner v-if="loading" label="Preparing full filtered stock sheet..." />

    <div
      v-else-if="errorMsg"
      class="rounded-xl border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 p-4 text-sm text-rose-700 dark:text-rose-300"
    >
      {{ errorMsg }}
    </div>

    <EmptyState
      v-else-if="reportData && reportData.items.length === 0"
      title="No items match the active filters"
      description="Clear or broaden your filters to generate a stock report."
    />

    <!-- Paper-Styled Live A4 Preview Sheet -->
    <div
      v-else-if="reportData"
      class="rounded-xl border border-slate-300 dark:border-slate-700 bg-white text-slate-900 shadow-inner overflow-hidden"
    >
      <!-- A4 Report Header -->
      <div class="bg-slate-900 text-white px-6 py-4 border-b-4 border-indigo-600 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <p class="text-base font-bold tracking-tight">DouDi</p>
          <p class="text-xs text-slate-300">{{ reportTitle }}</p>
        </div>
        <div class="sm:text-right text-xs text-slate-300 space-y-0.5">
          <p>Generated: <span class="font-medium text-white">{{ formatDateTime(reportData.generated_at) }}</span></p>
          <p>
            {{ formatNumber(reportData.summary.total_items) }} SKUs ·
            {{ formatNumber(reportData.summary.total_units) }} Units
          </p>
        </div>
      </div>

      <!-- Applied Filters Banner -->
      <div class="px-6 py-2.5 bg-slate-50 border-b border-slate-200 text-xs flex flex-wrap items-center gap-x-4 gap-y-1 text-slate-600">
        <span class="font-bold uppercase tracking-wider text-slate-500">Applied Filters:</span>
        <span>Category: <strong class="text-slate-900">{{ reportData.applied_filters.category }}</strong></span>
        <span>Supplier: <strong class="text-slate-900">{{ reportData.applied_filters.supplier }}</strong></span>
        <span>Status: <strong class="text-slate-900">{{ reportData.applied_filters.status }}</strong></span>
        <span v-if="reportData.applied_filters.search !== 'None'">
          Search: <strong class="text-slate-900">"{{ reportData.applied_filters.search }}"</strong>
        </span>
        <span v-if="reportData.applied_filters.date_range !== 'All Dates'">
          Dates: <strong class="text-slate-900">{{ reportData.applied_filters.date_range }}</strong>
        </span>
      </div>

      <!-- Structured Stock Table -->
      <div class="overflow-x-auto">
        <table class="min-w-full divide-y divide-slate-200 text-xs">
          <thead class="bg-slate-800 text-white">
            <tr>
              <th class="px-3 py-2 text-left font-semibold">SKU</th>
              <th class="px-3 py-2 text-left font-semibold">Item Name</th>
              <th class="px-3 py-2 text-left font-semibold">Category</th>
              <th class="px-2.5 py-2 text-center font-semibold">Unit</th>
              <th class="px-3 py-2 text-right font-semibold">Qty</th>
              <th class="px-3 py-2 text-right font-semibold">Unit Cost</th>
              <th class="px-3 py-2 text-right font-semibold">Selling Price</th>
              <th class="px-3 py-2 text-right font-semibold">Total Value</th>
              <th class="px-3 py-2 text-center font-semibold">Status</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-200">
            <tr
              v-for="(item, idx) in previewItems"
              :key="item.id"
              :class="idx % 2 === 1 ? 'bg-slate-50' : 'bg-white'"
            >
              <td class="px-3 py-2 font-mono font-semibold text-slate-900 whitespace-nowrap">{{ item.sku }}</td>
              <td class="px-3 py-2 text-slate-800 max-w-[210px] truncate" :title="item.name">{{ item.name }}</td>
              <td class="px-3 py-2 text-slate-600 whitespace-nowrap">{{ item.category_name }}</td>
              <td class="px-2.5 py-2 text-center text-slate-600">{{ item.unit }}</td>
              <td class="px-3 py-2 text-right font-mono font-bold text-slate-900">{{ formatNumber(item.quantity) }}</td>
              <td class="px-3 py-2 text-right font-mono text-slate-700 whitespace-nowrap">{{ formatPrimaryCurrency(item.cost_price) }}</td>
              <td class="px-3 py-2 text-right font-mono text-slate-700 whitespace-nowrap">{{ formatPrimaryCurrency(item.selling_price) }}</td>
              <td class="px-3 py-2 text-right font-mono font-semibold text-slate-900 whitespace-nowrap">{{ formatPrimaryCurrency(item.inventory_value) }}</td>
              <td class="px-3 py-2 text-center whitespace-nowrap">
                <span
                  class="inline-block rounded-full px-2 py-0.5 text-[10px] font-bold"
                  :class="statusChipClass(item.stock_status)"
                >
                  {{ statusLabel(item.stock_status) }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Large dataset preview truncation notice (all rows included in print & PDF) -->
      <div
        v-if="reportData.items.length > PREVIEW_LIMIT"
        class="px-6 py-2 bg-indigo-50 border-t border-indigo-100 text-xs text-indigo-700 text-center font-medium"
      >
        Showing first {{ PREVIEW_LIMIT }} rows in modal preview for speed. All
        <strong>{{ formatNumber(reportData.items.length) }} rows</strong> will be included across multiple pages when printing or downloading PDF.
      </div>

      <!-- Grand Totals Summary Footer (Final Page) -->
      <div class="p-4 bg-slate-100 border-t border-slate-300 grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div>
          <p class="text-[10px] font-bold uppercase tracking-wider text-slate-500">Total Items (SKUs)</p>
          <p class="text-base font-bold font-mono text-slate-900">{{ formatNumber(reportData.summary.total_items) }}</p>
        </div>
        <div>
          <p class="text-[10px] font-bold uppercase tracking-wider text-slate-500">Total Units in Stock</p>
          <p class="text-base font-bold font-mono text-slate-900">{{ formatNumber(reportData.summary.total_units) }}</p>
        </div>
        <div>
          <p class="text-[10px] font-bold uppercase tracking-wider text-slate-500">Total Valuation (Cost)</p>
          <p class="text-base font-bold font-mono text-indigo-700">{{ formatPrimaryCurrency(reportData.summary.total_cost_value) }}</p>
          <p v-if="formatSecondaryCurrency(reportData.summary.total_cost_value)" class="text-[11px] font-mono text-indigo-600/80">
            {{ formatSecondaryCurrency(reportData.summary.total_cost_value) }}
          </p>
        </div>
        <div>
          <p class="text-[10px] font-bold uppercase tracking-wider text-slate-500">Total Retail Value</p>
          <p class="text-base font-bold font-mono text-emerald-700">{{ formatPrimaryCurrency(reportData.summary.total_retail_value) }}</p>
          <p v-if="formatSecondaryCurrency(reportData.summary.total_retail_value)" class="text-[11px] font-mono text-emerald-600/80">
            {{ formatSecondaryCurrency(reportData.summary.total_retail_value) }}
          </p>
        </div>
      </div>

      <div class="px-6 py-2 bg-white border-t border-slate-200 flex items-center justify-between text-[11px] text-slate-500">
        <span>
          DouDi · Confidential Stock Sheet
          <template v-if="currencyState.mode !== 'usd'"> · Rate: $1 = {{ formatKhr(1) }}</template>
        </span>
        <span>Multi-page PDF includes repeating headers & Page X of Y footer</span>
      </div>
    </div>

    <template #footer>
      <button type="button" class="btn-secondary" @click="emit('update:modelValue', false)">
        Close
      </button>
      <button
        type="button"
        class="btn-secondary"
        :disabled="loading || !reportData || reportData.items.length === 0"
        @click="handleBrowserPrint"
      >
        <Printer class="h-4 w-4" />
        Print Stock Sheet
      </button>
      <button
        type="button"
        class="btn-primary"
        :disabled="loading || generatingPdf || !reportData || reportData.items.length === 0"
        @click="handleDownloadPdf"
      >
        <Loader2 v-if="generatingPdf" class="h-4 w-4 animate-spin" />
        <FileDown v-else class="h-4 w-4" />
        Download PDF
      </button>
    </template>
  </ModalDialog>

  <!-- Dedicated Full Multi-Page Browser Print Sheet (hidden on screen, shown ONLY in @media print) -->
  <Teleport to="body">
    <div v-if="modelValue && reportData" class="print-only-sheet">
      <div style="display:flex; justify-content:space-between; align-items:flex-end; border-bottom:2px solid #0f172a; padding-bottom:8px; margin-bottom:10px;">
        <div>
          <div style="font-size:18px; font-weight:700; color:#0f172a;">DouDi</div>
          <div style="font-size:12px; color:#475569; margin-top:2px;">{{ reportTitle }}</div>
        </div>
        <div style="text-align:right; font-size:10px; color:#334155;">
          <div><strong>Generated:</strong> {{ formatDateTime(reportData.generated_at) }}</div>
          <div>
            <strong>Filters:</strong>
            {{ reportData.applied_filters.category }} ·
            {{ reportData.applied_filters.supplier }} ·
            {{ reportData.applied_filters.status }}
            <span v-if="reportData.applied_filters.search !== 'None'"> · "{{ reportData.applied_filters.search }}"</span>
          </div>
        </div>
      </div>

      <table>
        <thead>
          <tr style="background:#1e293b; color:#ffffff;">
            <th style="padding:6px 6px; text-align:left; border:1px solid #cbd5e1;">SKU</th>
            <th style="padding:6px 6px; text-align:left; border:1px solid #cbd5e1;">Item Name</th>
            <th style="padding:6px 6px; text-align:left; border:1px solid #cbd5e1;">Category</th>
            <th style="padding:6px 5px; text-align:center; border:1px solid #cbd5e1;">Unit</th>
            <th style="padding:6px 6px; text-align:right; border:1px solid #cbd5e1;">Qty</th>
            <th style="padding:6px 6px; text-align:right; border:1px solid #cbd5e1;">Unit Cost</th>
            <th style="padding:6px 6px; text-align:right; border:1px solid #cbd5e1;">Selling Price</th>
            <th style="padding:6px 6px; text-align:right; border:1px solid #cbd5e1;">Total Value</th>
            <th style="padding:6px 6px; text-align:center; border:1px solid #cbd5e1;">Status</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="(item, idx) in reportData.items"
            :key="item.id"
            :style="{ background: idx % 2 === 1 ? '#f8fafc' : '#ffffff' }"
          >
            <td style="padding:5px 6px; border:1px solid #cbd5e1; font-family:monospace; font-weight:600;">{{ item.sku }}</td>
            <td style="padding:5px 6px; border:1px solid #cbd5e1;">{{ item.name }}</td>
            <td style="padding:5px 6px; border:1px solid #cbd5e1;">{{ item.category_name }}</td>
            <td style="padding:5px 5px; border:1px solid #cbd5e1; text-align:center;">{{ item.unit }}</td>
            <td style="padding:5px 6px; border:1px solid #cbd5e1; text-align:right; font-family:monospace; font-weight:700;">{{ formatNumber(item.quantity) }}</td>
            <td style="padding:5px 6px; border:1px solid #cbd5e1; text-align:right; font-family:monospace;">{{ formatPrimaryCurrency(item.cost_price) }}</td>
            <td style="padding:5px 6px; border:1px solid #cbd5e1; text-align:right; font-family:monospace;">{{ formatPrimaryCurrency(item.selling_price) }}</td>
            <td style="padding:5px 6px; border:1px solid #cbd5e1; text-align:right; font-family:monospace; font-weight:700;">{{ formatPrimaryCurrency(item.inventory_value) }}</td>
            <td style="padding:5px 6px; border:1px solid #cbd5e1; text-align:center; font-weight:700;">{{ statusLabel(item.stock_status) }}</td>
          </tr>
        </tbody>
      </table>

      <!-- Grand Totals Footer on Final Print Page -->
      <div
        class="print-summary-footer"
        style="margin-top:12px; padding:10px 14px; border:1px solid #94a3b8; background:#f1f5f9; display:flex; justify-content:space-between; gap:16px;"
      >
        <div>
          <div style="font-size:9px; color:#475569; font-weight:700;">TOTAL ITEMS (SKUs)</div>
          <div style="font-size:14px; font-weight:700; font-family:monospace;">{{ formatNumber(reportData.summary.total_items) }}</div>
        </div>
        <div>
          <div style="font-size:9px; color:#475569; font-weight:700;">TOTAL UNITS IN STOCK</div>
          <div style="font-size:14px; font-weight:700; font-family:monospace;">{{ formatNumber(reportData.summary.total_units) }}</div>
        </div>
        <div>
          <div style="font-size:9px; color:#475569; font-weight:700;">INVENTORY VALUATION (COST)</div>
          <div style="font-size:14px; font-weight:700; font-family:monospace; color:#4338ca;">{{ formatPrimaryCurrency(reportData.summary.total_cost_value) }}</div>
          <div v-if="formatSecondaryCurrency(reportData.summary.total_cost_value)" style="font-size:10px; font-family:monospace; color:#4338ca;">
            {{ formatSecondaryCurrency(reportData.summary.total_cost_value) }}
          </div>
        </div>
        <div>
          <div style="font-size:9px; color:#475569; font-weight:700;">TOTAL RETAIL VALUATION</div>
          <div style="font-size:14px; font-weight:700; font-family:monospace; color:#047857;">{{ formatPrimaryCurrency(reportData.summary.total_retail_value) }}</div>
          <div v-if="formatSecondaryCurrency(reportData.summary.total_retail_value)" style="font-size:10px; font-family:monospace; color:#047857;">
            {{ formatSecondaryCurrency(reportData.summary.total_retail_value) }}
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { FileDown, Loader2, Printer } from 'lucide-vue-next'
import api from '@/services/api'
import { currencyState } from '@/stores/currency'
import { useToastStore } from '@/stores/toast'
import {
  extractErrorMessage,
  formatDateTime,
  formatKhr,
  formatNumber,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
} from '@/utils/formatters'
import { generateStockReportPdf } from '@/utils/pdfExport'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'

const PREVIEW_LIMIT = 60

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  reportTitle: { type: String, default: 'Inventory Stock Sheet' },
  initialMode: { type: String, default: 'print' }, // 'print' | 'pdf'
  filters: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['update:modelValue'])
const toast = useToastStore()

const loading = ref(false)
const generatingPdf = ref(false)
const errorMsg = ref('')
const reportData = ref(null)
const orientation = ref('landscape')

const previewItems = computed(() => (reportData.value?.items || []).slice(0, PREVIEW_LIMIT))

const estimatedPages = computed(() => {
  const count = reportData.value?.items?.length || 0
  const rowsPerPage = orientation.value === 'landscape' ? 22 : 34
  return Math.max(1, Math.ceil(count / rowsPerPage))
})

function statusLabel(status) {
  return {
    in_stock: 'In Stock',
    low_stock: 'Low Stock',
    out_of_stock: 'Out of Stock',
  }[status] || status
}

function statusChipClass(status) {
  return {
    in_stock: 'bg-emerald-100 text-emerald-700',
    low_stock: 'bg-amber-100 text-amber-800',
    out_of_stock: 'bg-rose-100 text-rose-700',
  }[status] || 'bg-slate-100 text-slate-700'
}

async function loadReportData() {
  loading.value = true
  errorMsg.value = ''
  try {
    const params = {}
    if (props.filters.search?.trim()) params.search = props.filters.search.trim()
    if (props.filters.category_id) params.category_id = Number(props.filters.category_id)
    if (props.filters.supplier_id) params.supplier_id = Number(props.filters.supplier_id)
    if (props.filters.stock_status) params.stock_status = props.filters.stock_status
    if (props.filters.start_date) params.start_date = props.filters.start_date
    if (props.filters.end_date) params.end_date = props.filters.end_date
    if (props.filters.include_archived) params.include_archived = true
    if (props.filters.archived_only) params.archived_only = true
    if (props.filters.sort_by) params.sort_by = props.filters.sort_by
    if (props.filters.sort_dir) params.sort_dir = props.filters.sort_dir

    const { data } = await api.get('/api/items/report-data', { params })
    reportData.value = data
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, 'Unable to prepare stock report data.')
  } finally {
    loading.value = false
  }
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      loadReportData()
    }
  }
)

function cleanupPrintClass() {
  document.body.classList.remove('printing-stock-sheet')
  document.getElementById('voltstock-page-orientation')?.remove()
}

function handleBrowserPrint() {
  if (!reportData.value) return
  let styleEl = document.getElementById('voltstock-page-orientation')
  if (!styleEl) {
    styleEl = document.createElement('style')
    styleEl.id = 'voltstock-page-orientation'
    document.head.appendChild(styleEl)
  }
  styleEl.textContent = `@page { size: A4 ${orientation.value}; margin: 12mm; }`

  document.body.classList.add('printing-stock-sheet')
  window.addEventListener('afterprint', cleanupPrintClass, { once: true })
  setTimeout(() => {
    window.print()
    // Fallback cleanup for browsers that don't reliably fire afterprint
    setTimeout(cleanupPrintClass, 1500)
  }, 80)
}

function handleDownloadPdf() {
  if (!reportData.value) return
  generatingPdf.value = true
  try {
    const dateStamp = new Date().toISOString().slice(0, 10)
    const slug = props.reportTitle.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
    const { totalPages } = generateStockReportPdf({
      businessName: 'DouDi',
      reportTitle: props.reportTitle,
      generatedAt: reportData.value.generated_at,
      appliedFilters: reportData.value.applied_filters,
      summary: reportData.value.summary,
      items: reportData.value.items,
      orientation: orientation.value,
      filename: `doudi-${slug}-${dateStamp}.pdf`,
    })
    toast.success(`Downloaded ${totalPages}-page A4 PDF (${reportData.value.summary.total_items} items).`)
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to generate PDF report.'))
  } finally {
    generatingPdf.value = false
  }
}

onBeforeUnmount(() => {
  cleanupPrintClass()
  window.removeEventListener('afterprint', cleanupPrintClass)
})
</script>
