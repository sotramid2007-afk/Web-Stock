<template>
  <div class="space-y-5">
    <!-- Page Header -->
    <div class="no-print flex flex-col xl:flex-row xl:items-center xl:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Stock Items Catalog
        </h1>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Manage SKUs, pricing, reorder levels, bulk imports, and printable stock reports.
        </p>
      </div>
      <div class="flex flex-wrap items-center gap-2 shrink-0">
        <button type="button" class="btn-secondary px-3 py-2 text-xs whitespace-nowrap" @click="openPrintPreview('print')">
          <Printer class="h-4 w-4" />
          Print Stock Sheet
        </button>
        <button type="button" class="btn-secondary px-3 py-2 text-xs whitespace-nowrap" @click="openPrintPreview('pdf')">
          <FileDown class="h-4 w-4" />
          Download PDF
        </button>
        <button type="button" class="btn-secondary px-3 py-2 text-xs whitespace-nowrap" :disabled="exporting" @click="handleExportCsv">
          <Download class="h-4 w-4" />
          {{ exporting ? 'Exporting...' : 'Export CSV' }}
        </button>
        <button type="button" class="btn-secondary px-3 py-2 text-xs whitespace-nowrap" @click="showBulkImportModal = true">
          <FileSpreadsheet class="h-4 w-4" />
          Bulk Import
        </button>
        <button type="button" class="btn-emerald px-3 py-2 text-xs whitespace-nowrap" @click="openRecordSale(null)">
          <Receipt class="h-4 w-4" />
          Record Sale
        </button>
        <button type="button" class="btn-primary px-3.5 py-2 text-xs whitespace-nowrap" @click="openCreateModal">
          <Plus class="h-4 w-4" />
          Add Stock Item
        </button>
      </div>
    </div>

    <!-- Filter Bar -->
    <div class="no-print card p-4">
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-3 items-center">
        <div class="relative lg:col-span-4 flex items-center">
          <Search class="pointer-events-none absolute left-3 h-4 w-4 text-slate-400" />
          <input
            v-model="filters.search"
            type="text"
            placeholder="Search SKU, item, supplier..."
            class="input-field pl-9"
          />
        </div>

        <div class="lg:col-span-3">
          <select v-model="filters.category_id" class="input-field">
            <option value="">All Categories</option>
            <option v-for="cat in inventory.categories" :key="cat.id" :value="String(cat.id)">
              {{ cat.name }}
            </option>
          </select>
        </div>

        <div class="lg:col-span-3">
          <select v-model="filters.supplier_id" class="input-field">
            <option value="">All Suppliers</option>
            <option v-for="sup in inventory.suppliers" :key="sup.id" :value="String(sup.id)">
              {{ sup.name }}
            </option>
          </select>
        </div>

        <div class="lg:col-span-2">
          <select v-model="filters.stock_status" class="input-field">
            <option value="">All Statuses</option>
            <option value="in_stock">In Stock</option>
            <option value="low_stock">Low Stock</option>
            <option value="out_of_stock">Out of Stock</option>
          </select>
        </div>
      </div>

      <div class="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
        <div class="inline-flex rounded-lg bg-slate-100 dark:bg-slate-800 p-0.5 font-semibold">
          <button
            type="button"
            class="rounded-md px-2.5 py-1 transition"
            :class="filters.archive_view === 'active' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
            @click="filters.archive_view = 'active'"
          >
            Active SKUs
          </button>
          <button
            type="button"
            class="rounded-md px-2.5 py-1 transition"
            :class="filters.archive_view === 'all' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
            @click="filters.archive_view = 'all'"
          >
            Include Archived
          </button>
          <button
            type="button"
            class="rounded-md px-2.5 py-1 transition"
            :class="filters.archive_view === 'archived' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
            @click="filters.archive_view = 'archived'"
          >
            Archived Only
          </button>
        </div>

        <div v-if="hasActiveFilters" class="flex items-center gap-3">
          <span>Showing {{ formatNumber(total) }} filtered item(s)</span>
          <button type="button" class="font-semibold text-indigo-600 dark:text-indigo-400 hover:underline" @click="resetFilters">
            Clear all filters
          </button>
        </div>
      </div>
    </div>

    <!-- Data Table -->
    <div class="card overflow-hidden">
      <LoadingSpinner v-if="loading && items.length === 0" label="Loading stock catalog..." />

      <EmptyState
        v-else-if="!loading && items.length === 0"
        title="No matching stock items"
        description="Try adjusting your filters, bulk importing a spreadsheet, or adding a new SKU."
      >
        <template #action>
          <button v-if="hasActiveFilters" type="button" class="btn-secondary mr-2" @click="resetFilters">
            Reset Filters
          </button>
          <button type="button" class="btn-secondary mr-2" @click="showBulkImportModal = true">
            <FileSpreadsheet class="h-4 w-4" />
            Bulk Import
          </button>
          <button type="button" class="btn-primary" @click="openCreateModal">
            <Plus class="h-4 w-4" />
            Add Stock Item
          </button>
        </template>
      </EmptyState>

      <div v-else class="overflow-x-auto">
        <table class="min-w-full divide-y divide-slate-200/80 dark:divide-slate-800 text-sm">
          <thead class="bg-slate-50/80 dark:bg-slate-800/50 text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
            <tr>
              <th class="px-5 py-3 text-left font-semibold">
                <button type="button" class="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white" @click="toggleSort('name')">
                  Item / SKU
                  <ArrowUpDown class="h-3.5 w-3.5" />
                </button>
              </th>
              <th class="px-4 py-3 text-left font-semibold">Category & Supplier</th>
              <th class="px-4 py-3 text-right font-semibold">
                <button type="button" class="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white" @click="toggleSort('cost_price')">
                  Cost / Sell
                  <ArrowUpDown class="h-3.5 w-3.5" />
                </button>
              </th>
              <th class="px-4 py-3 text-right font-semibold">
                <button type="button" class="inline-flex items-center gap-1 hover:text-slate-900 dark:hover:text-white" @click="toggleSort('quantity')">
                  In Stock
                  <ArrowUpDown class="h-3.5 w-3.5" />
                </button>
              </th>
              <th class="px-4 py-3 text-left font-semibold">Status</th>
              <th class="no-print px-5 py-3 text-right font-semibold">Actions</th>
            </tr>
          </thead>

          <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80">
            <tr
              v-for="item in items"
              :key="item.id"
              class="hover:bg-slate-50/80 dark:hover:bg-slate-800/40 transition"
              :class="{ 'opacity-65 bg-slate-50/50 dark:bg-slate-900/40': !item.is_active }"
            >
              <!-- Item Image + Name + SKU -->
              <td class="px-5 py-3.5">
                <div class="flex items-center gap-3 min-w-[230px]">
                  <div class="h-11 w-11 rounded-xl overflow-hidden bg-slate-100 dark:bg-slate-800 border border-slate-200/80 dark:border-slate-700 flex items-center justify-center shrink-0">
                    <img
                      v-if="item.image_url"
                      :src="resolveImageUrl(item.image_url)"
                      :alt="item.name"
                      class="h-full w-full object-cover"
                    />
                    <Package v-else class="h-5 w-5 text-slate-400" />
                  </div>
                  <div class="min-w-0">
                    <p class="font-semibold text-slate-900 dark:text-slate-100 truncate max-w-[260px]" :title="item.name">
                      {{ item.name }}
                    </p>
                    <p class="text-xs font-mono text-slate-500 dark:text-slate-400 mt-0.5">
                      {{ item.sku }}
                    </p>
                  </div>
                </div>
              </td>

              <!-- Category & Supplier -->
              <td class="px-4 py-3.5 whitespace-nowrap">
                <p class="font-medium text-slate-800 dark:text-slate-200">{{ item.category_name }}</p>
                <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{{ item.supplier_name }}</p>
              </td>

              <!-- Pricing -->
              <td class="px-4 py-3.5 text-right whitespace-nowrap font-mono">
                <p class="font-semibold text-slate-900 dark:text-slate-100">{{ formatPrimaryCurrency(item.selling_price) }}</p>
                <p v-if="formatSecondaryCurrency(item.selling_price)" class="text-[11px] text-indigo-600/80 dark:text-indigo-400">
                  {{ formatSecondaryCurrency(item.selling_price) }}
                </p>
                <p class="text-[11px] text-slate-500 dark:text-slate-400">Cost: {{ formatPrimaryCurrency(item.cost_price) }}</p>
              </td>

              <!-- Quantity / Reorder -->
              <td class="px-4 py-3.5 text-right whitespace-nowrap font-mono">
                <p
                  class="font-bold text-base"
                  :class="
                    item.stock_status === 'out_of_stock'
                      ? 'text-rose-600 dark:text-rose-400'
                      : item.stock_status === 'low_stock'
                        ? 'text-amber-600 dark:text-amber-400'
                        : 'text-slate-900 dark:text-white'
                  "
                >
                  {{ formatNumber(item.quantity) }}
                  <span class="text-xs font-normal text-slate-500">{{ item.unit }}</span>
                </p>
                <p class="text-[11px] text-slate-500 dark:text-slate-400">
                  Min: {{ item.reorder_level }} {{ item.unit }}
                </p>
              </td>

              <!-- Status Badge -->
              <td class="px-4 py-3.5 whitespace-nowrap">
                <div class="flex items-center gap-1.5">
                  <StatusBadge v-if="!item.is_active" status="archived" />
                  <StatusBadge v-else :status="item.stock_status" />
                </div>
              </td>

              <!-- Actions -->
              <td class="no-print px-5 py-3.5 text-right whitespace-nowrap">
                <div class="inline-flex items-center gap-1">
                  <button
                    type="button"
                    class="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-semibold text-indigo-600 dark:text-indigo-400 bg-indigo-50/80 dark:bg-indigo-500/10 hover:bg-indigo-100 dark:hover:bg-indigo-500/20 transition"
                    title="View Sales / Buyers History for this product"
                    @click="openBuyersHistory(item)"
                  >
                    <Users class="h-3.5 w-3.5" />
                    <span class="hidden sm:inline">Sales / Buyers</span>
                  </button>
                  <button
                    type="button"
                    class="rounded-lg p-1.5 transition"
                    :class="
                      item.is_active
                        ? 'text-emerald-600 dark:text-emerald-400 hover:bg-emerald-50 dark:hover:bg-emerald-500/15'
                        : 'text-slate-300 dark:text-slate-700 cursor-not-allowed'
                    "
                    :disabled="!item.is_active"
                    :title="item.is_active ? 'Record Stock Movement' : 'Restore archived item before recording movements'"
                    @click="openStockMove(item)"
                  >
                    <ArrowLeftRight class="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    class="rounded-lg p-1.5 text-slate-500 hover:text-indigo-600 dark:hover:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-500/15 transition"
                    title="Edit Item"
                    @click="openEditModal(item)"
                  >
                    <Pencil class="h-4 w-4" />
                  </button>
                  <button
                    v-if="!item.is_active"
                    type="button"
                    class="rounded-lg p-1.5 transition"
                    :class="
                      auth.isAdmin
                        ? 'text-indigo-600 dark:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-500/15'
                        : 'text-slate-300 dark:text-slate-700 cursor-not-allowed'
                    "
                    :disabled="!auth.isAdmin"
                    :title="auth.isAdmin ? 'Restore Archived Item' : 'Admin role required to restore items'"
                    @click="restoreArchivedItem(item)"
                  >
                    <RotateCcw class="h-4 w-4" />
                  </button>
                  <button
                    v-else
                    type="button"
                    class="rounded-lg p-1.5 transition"
                    :class="
                      auth.isAdmin
                        ? 'text-slate-500 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-500/15'
                        : 'text-slate-300 dark:text-slate-700 cursor-not-allowed'
                    "
                    :disabled="!auth.isAdmin"
                    :title="auth.isAdmin ? 'Archive / Delete Item' : 'Admin role required to archive or delete items'"
                    @click="confirmDelete(item)"
                  >
                    <Archive class="h-4 w-4" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Scaling Pagination Footer (20 / 50 / 100 items per page) -->
      <div
        v-if="items.length > 0"
        class="no-print flex flex-col md:flex-row items-center justify-between gap-3 px-5 py-3.5 border-t border-slate-200/80 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/60 text-xs text-slate-600 dark:text-slate-400"
      >
        <div class="flex flex-wrap items-center gap-3">
          <p>
            Showing
            <span class="font-semibold text-slate-900 dark:text-slate-200">{{ rangeStart }}–{{ rangeEnd }}</span>
            of
            <span class="font-semibold text-slate-900 dark:text-slate-200">{{ formatNumber(total) }}</span>
            items
          </p>
          <div class="flex items-center gap-1.5">
            <label for="catalog-page-size" class="text-slate-500">Rows per page:</label>
            <select
              id="catalog-page-size"
              v-model.number="pageSize"
              class="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-2 py-1 text-xs font-semibold text-slate-800 dark:text-slate-100 focus:outline-none focus:border-indigo-500"
            >
              <option :value="20">20</option>
              <option :value="50">50</option>
              <option :value="100">100</option>
            </select>
          </div>
        </div>

        <div class="flex items-center gap-1.5">
          <span class="mr-2 font-medium">Page {{ page }} of {{ totalPages }}</span>
          <button
            type="button"
            class="btn-secondary px-2.5 py-1.5 text-xs"
            :disabled="page <= 1"
            @click="changePage(1)"
          >
            First
          </button>
          <button
            type="button"
            class="btn-secondary px-3 py-1.5 text-xs"
            :disabled="page <= 1"
            @click="changePage(page - 1)"
          >
            Previous
          </button>
          <button
            type="button"
            class="btn-secondary px-3 py-1.5 text-xs"
            :disabled="page >= totalPages"
            @click="changePage(page + 1)"
          >
            Next
          </button>
          <button
            type="button"
            class="btn-secondary px-2.5 py-1.5 text-xs"
            :disabled="page >= totalPages"
            @click="changePage(totalPages)"
          >
            Last
          </button>
        </div>
      </div>
    </div>

    <!-- Modals -->
    <ItemFormModal v-model="showFormModal" :item="editingItem" @saved="fetchItems" />
    <QuickMovementModal
      v-model="showMoveModal"
      :locked-item="movingItem"
      default-type="stock_in"
      @recorded="fetchItems"
    />
    <ConfirmModal
      v-model="showDeleteModal"
      title="Archive or Delete Stock Item"
      :message="`Proceed with removing '${deletingItem?.name}' (${deletingItem?.sku})? Items with past stock movements are safely archived (soft-deleted) to preserve historical reports; unused items with zero movements are permanently deleted.`"
      confirm-label="Archive / Remove"
      :loading="deleting"
      @confirm="executeDelete"
    />
    <BulkImportModal v-model="showBulkImportModal" @imported="onBulkImported" />
    <StockPrintPreviewModal
      v-model="showPrintModal"
      report-title="Stock Items Catalog Sheet"
      :initial-mode="printInitialMode"
      :filters="printFilters"
    />
    <ItemBuyersModal
      v-model="showBuyersModal"
      :item="buyersItem"
      @record-sale="openSaleFromBuyers"
    />
    <RecordSaleModal
      v-model="showRecordSaleModal"
      :preselected-item="salePreselectedItem"
      @saved="fetchItems"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  Archive,
  ArrowLeftRight,
  ArrowUpDown,
  Download,
  FileDown,
  FileSpreadsheet,
  Package,
  Pencil,
  Plus,
  Printer,
  Receipt,
  RotateCcw,
  Search,
  Users,
} from 'lucide-vue-next'
import api, { downloadCsv } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useInventoryStore } from '@/stores/inventory'
import { useToastStore } from '@/stores/toast'
import {
  extractErrorMessage,
  formatNumber,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
  resolveImageUrl,
} from '@/utils/formatters'
import ConfirmModal from '@/components/common/ConfirmModal.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import BulkImportModal from '@/components/modals/BulkImportModal.vue'
import ItemBuyersModal from '@/components/modals/ItemBuyersModal.vue'
import ItemFormModal from '@/components/modals/ItemFormModal.vue'
import QuickMovementModal from '@/components/modals/QuickMovementModal.vue'
import RecordSaleModal from '@/components/modals/RecordSaleModal.vue'
import StockPrintPreviewModal from '@/components/modals/StockPrintPreviewModal.vue'

const route = useRoute()
const auth = useAuthStore()
const inventory = useInventoryStore()
const toast = useToastStore()

const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const totalPages = ref(1)
const loading = ref(true)
const exporting = ref(false)

const filters = reactive({
  search: '',
  category_id: '',
  supplier_id: '',
  stock_status: '',
  archive_view: 'active', // 'active' | 'all' | 'archived'
  sort_by: 'updated_at',
  sort_dir: 'desc',
})

const showFormModal = ref(false)
const editingItem = ref(null)

const showMoveModal = ref(false)
const movingItem = ref(null)

const showDeleteModal = ref(false)
const deletingItem = ref(null)
const deleting = ref(false)

const showBulkImportModal = ref(false)
const showPrintModal = ref(false)
const printInitialMode = ref('print')

const showBuyersModal = ref(false)
const buyersItem = ref(null)

const showRecordSaleModal = ref(false)
const salePreselectedItem = ref(null)

const hasActiveFilters = computed(
  () => Boolean(filters.search || filters.category_id || filters.supplier_id || filters.stock_status)
)

const rangeStart = computed(() => (total.value === 0 ? 0 : (page.value - 1) * pageSize.value + 1))
const rangeEnd = computed(() => Math.min(page.value * pageSize.value, total.value))

const printFilters = computed(() => ({
  search: filters.search,
  category_id: filters.category_id,
  supplier_id: filters.supplier_id,
  stock_status: filters.stock_status,
  include_archived: filters.archive_view === 'all',
  archived_only: filters.archive_view === 'archived',
  sort_by: filters.sort_by,
  sort_dir: filters.sort_dir,
}))

function buildParams() {
  const params = {
    page: page.value,
    limit: pageSize.value,
    sort_by: filters.sort_by,
    sort_dir: filters.sort_dir,
  }
  if (filters.search.trim()) params.search = filters.search.trim()
  if (filters.category_id) params.category_id = Number(filters.category_id)
  if (filters.supplier_id) params.supplier_id = Number(filters.supplier_id)
  if (filters.stock_status) params.stock_status = filters.stock_status
  if (filters.archive_view === 'all') params.include_archived = true
  if (filters.archive_view === 'archived') params.archived_only = true
  return params
}

async function fetchItems() {
  loading.value = true
  try {
    const { data } = await api.get('/api/items', { params: buildParams() })
    items.value = data.items
    total.value = data.total
    totalPages.value = data.total_pages
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load stock items.'))
  } finally {
    loading.value = false
  }
}

let searchDebounce = null
watch(
  () => filters.search,
  () => {
    clearTimeout(searchDebounce)
    searchDebounce = setTimeout(() => {
      page.value = 1
      fetchItems()
    }, 240)
  }
)

watch(
  () => [filters.category_id, filters.supplier_id, filters.stock_status, filters.archive_view, pageSize.value],
  () => {
    page.value = 1
    fetchItems()
  }
)

watch(
  () => route.query,
  (q) => {
    if (typeof q.search === 'string') filters.search = q.search
    if (typeof q.status === 'string') filters.stock_status = q.status
  }
)

function toggleSort(column) {
  if (filters.sort_by === column) {
    filters.sort_dir = filters.sort_dir === 'asc' ? 'desc' : 'asc'
  } else {
    filters.sort_by = column
    filters.sort_dir = 'asc'
  }
  fetchItems()
}

function changePage(nextPage) {
  page.value = nextPage
  fetchItems()
}

function resetFilters() {
  filters.search = ''
  filters.category_id = ''
  filters.supplier_id = ''
  filters.stock_status = ''
  page.value = 1
  fetchItems()
}

function openCreateModal() {
  editingItem.value = null
  showFormModal.value = true
}

function openEditModal(item) {
  editingItem.value = item
  showFormModal.value = true
}

function openStockMove(item) {
  movingItem.value = item
  showMoveModal.value = true
}

function openPrintPreview(mode) {
  printInitialMode.value = mode
  showPrintModal.value = true
}

function openBuyersHistory(item) {
  buyersItem.value = item
  showBuyersModal.value = true
}

function openRecordSale(item) {
  salePreselectedItem.value = item
  showRecordSaleModal.value = true
}

function openSaleFromBuyers(item) {
  showBuyersModal.value = false
  openRecordSale(item)
}

function onBulkImported() {
  page.value = 1
  fetchItems()
}

function confirmDelete(item) {
  if (!auth.isAdmin) return
  deletingItem.value = item
  showDeleteModal.value = true
}

async function executeDelete() {
  if (deleting.value || !deletingItem.value) return
  deleting.value = true
  try {
    const { data } = await api.delete(`/api/items/${deletingItem.value.id}`)
    toast.success(data?.message || `Updated ${deletingItem.value.sku}.`)
    showDeleteModal.value = false
    inventory.fetchAlertBadge()
    fetchItems()
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Unable to archive or delete item.'))
  } finally {
    deleting.value = false
  }
}

async function restoreArchivedItem(item) {
  if (!auth.isAdmin) return
  try {
    await api.post(`/api/items/${item.id}/restore`)
    toast.success(`Restored ${item.sku} back to active inventory.`)
    inventory.fetchAlertBadge()
    fetchItems()
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Unable to restore item.'))
  }
}

async function handleExportCsv() {
  exporting.value = true
  try {
    const params = {}
    if (filters.search.trim()) params.search = filters.search.trim()
    if (filters.category_id) params.category_id = Number(filters.category_id)
    if (filters.supplier_id) params.supplier_id = Number(filters.supplier_id)
    if (filters.stock_status) params.stock_status = filters.stock_status
    if (filters.archive_view === 'all') params.include_archived = true
    if (filters.archive_view === 'archived') params.archived_only = true
    await downloadCsv('/api/items/export/csv', params, 'doudi-inventory.csv')
    toast.success('Exported inventory list to CSV.')
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to export CSV.'))
  } finally {
    exporting.value = false
  }
}

onMounted(() => {
  if (typeof route.query.search === 'string') filters.search = route.query.search
  if (typeof route.query.status === 'string') filters.stock_status = route.query.status
  fetchItems()
})
</script>
