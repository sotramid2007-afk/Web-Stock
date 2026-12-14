<template>
  <div class="space-y-6">
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Low-Stock & Reorder Alerts
        </h1>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Items currently at or below their reorder threshold requiring procurement attention.
        </p>
      </div>
      <div class="flex items-center gap-2">
        <button type="button" class="btn-secondary" @click="fetchAlerts">
          <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': loading }" />
          Refresh
        </button>
      </div>
    </div>

    <LoadingSpinner v-if="loading && !summary" label="Scanning stock thresholds..." />

    <template v-else-if="summary">
      <!-- Alert Summary Strip -->
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div class="card p-4">
          <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Total Flagged</p>
          <p class="mt-2 text-2xl font-bold font-mono text-slate-900 dark:text-white">{{ summary.total_alerts }}</p>
        </div>
        <div class="card p-4 border-l-4 border-l-rose-500">
          <p class="text-xs font-semibold uppercase tracking-wider text-rose-600 dark:text-rose-400">Critical: Out of Stock</p>
          <p class="mt-2 text-2xl font-bold font-mono text-rose-600 dark:text-rose-400">{{ summary.out_of_stock_count }}</p>
        </div>
        <div class="card p-4 border-l-4 border-l-amber-500">
          <p class="text-xs font-semibold uppercase tracking-wider text-amber-600 dark:text-amber-400">Warning: Low Stock</p>
          <p class="mt-2 text-2xl font-bold font-mono text-amber-600 dark:text-amber-400">{{ summary.low_stock_count }}</p>
        </div>
        <div class="card p-4">
          <p class="text-xs font-semibold uppercase tracking-wider text-slate-500">Est. Restock Budget</p>
          <p class="mt-2 text-2xl font-bold font-mono text-indigo-600 dark:text-indigo-400">
            {{ formatPrimaryCurrency(summary.estimated_total_restock_cost) }}
          </p>
          <p
            v-if="formatSecondaryCurrency(summary.estimated_total_restock_cost)"
            class="text-xs font-mono text-indigo-500/80 dark:text-indigo-400/80"
          >
            {{ formatSecondaryCurrency(summary.estimated_total_restock_cost) }}
          </p>
        </div>
      </div>

      <!-- Severity & Category Filter -->
      <div class="card p-4 flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
        <div class="inline-flex rounded-xl bg-slate-100 dark:bg-slate-800 p-1 text-xs font-semibold">
          <button
            type="button"
            class="rounded-lg px-3 py-1.5 transition"
            :class="filters.severity === '' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
            @click="filters.severity = ''"
          >
            All Alerts
          </button>
          <button
            type="button"
            class="rounded-lg px-3 py-1.5 transition"
            :class="filters.severity === 'out_of_stock' ? 'bg-rose-600 text-white shadow-sm' : 'text-slate-500'"
            @click="filters.severity = 'out_of_stock'"
          >
            Out of Stock
          </button>
          <button
            type="button"
            class="rounded-lg px-3 py-1.5 transition"
            :class="filters.severity === 'low_stock' ? 'bg-amber-500 text-white shadow-sm' : 'text-slate-500'"
            @click="filters.severity = 'low_stock'"
          >
            Low Stock
          </button>
        </div>

        <select v-model="filters.category_id" class="input-field sm:w-56">
          <option value="">All Categories</option>
          <option v-for="cat in inventory.categories" :key="cat.id" :value="String(cat.id)">
            {{ cat.name }}
          </option>
        </select>

        <select v-model="filters.supplier_id" class="input-field sm:w-56">
          <option value="">All Suppliers</option>
          <option v-for="sup in inventory.suppliers" :key="sup.id" :value="String(sup.id)">
            {{ sup.name }}
          </option>
        </select>
      </div>

      <!-- Alerts List -->
      <div class="card overflow-hidden">
        <EmptyState
          v-if="summary.items.length === 0"
          :icon="CheckCircle2"
          title="All stock levels are healthy!"
          description="No items match the current low-stock or out-of-stock alert criteria."
        />

        <div v-else class="divide-y divide-slate-200/80 dark:divide-slate-800">
          <div
            v-for="item in summary.items"
            :key="item.id"
            class="p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4 hover:bg-slate-50/70 dark:hover:bg-slate-800/40 transition"
          >
            <div class="flex items-start gap-3.5 min-w-0">
              <div class="h-12 w-12 rounded-xl overflow-hidden bg-slate-100 dark:bg-slate-800 shrink-0 border border-slate-200 dark:border-slate-700 flex items-center justify-center">
                <img
                  v-if="item.image_url"
                  :src="resolveImageUrl(item.image_url)"
                  :alt="item.name"
                  class="h-full w-full object-cover"
                />
                <AlertTriangle v-else class="h-5 w-5 text-amber-500" />
              </div>

              <div class="min-w-0">
                <div class="flex flex-wrap items-center gap-2">
                  <p class="font-semibold text-slate-900 dark:text-white">{{ item.name }}</p>
                  <StatusBadge :status="item.stock_status" />
                </div>
                <p class="text-xs font-mono text-slate-500 mt-0.5">
                  {{ item.sku }} · {{ item.category_name }}
                </p>
                <div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500 dark:text-slate-400 mt-1.5 break-all sm:break-normal">
                  <span class="font-medium text-slate-700 dark:text-slate-300">
                    Supplier: {{ item.supplier_name }} ({{ item.supplier_contact }})
                  </span>
                  <span v-if="item.supplier_email" class="text-indigo-600 dark:text-indigo-400">
                    {{ item.supplier_email }}
                  </span>
                  <span v-if="item.supplier_phone" class="font-mono">{{ item.supplier_phone }}</span>
                </div>
              </div>
            </div>

            <div class="flex flex-wrap sm:flex-nowrap items-center justify-between lg:justify-end gap-5 shrink-0">
              <div class="flex items-center gap-5 text-right">
                <div>
                  <p class="text-[11px] uppercase tracking-wider text-slate-500">On Hand / Min</p>
                  <p class="font-mono text-sm font-bold" :class="item.quantity === 0 ? 'text-rose-600 dark:text-rose-400' : 'text-amber-600 dark:text-amber-400'">
                    {{ item.quantity }} / {{ item.reorder_level }} {{ item.unit }}
                  </p>
                </div>
                <div>
                  <p class="text-[11px] uppercase tracking-wider text-slate-500">Suggested Order</p>
                  <p class="font-mono text-sm font-bold text-slate-900 dark:text-white">
                    +{{ item.suggested_reorder_qty }} {{ item.unit }}
                  </p>
                  <p class="font-mono text-[11px] text-slate-500">
                    Est. {{ formatPrimaryCurrency(item.estimated_restock_cost) }}
                    <span v-if="formatSecondaryCurrency(item.estimated_restock_cost)" class="text-slate-400">
                      ({{ formatSecondaryCurrency(item.estimated_restock_cost) }})
                    </span>
                  </p>
                </div>
              </div>

              <button
                type="button"
                class="btn-emerald shrink-0"
                @click="openQuickRestock(item)"
              >
                <PackagePlus class="h-4 w-4" />
                Quick Restock
              </button>
            </div>
          </div>
        </div>
      </div>
    </template>

    <QuickMovementModal
      v-model="showRestockModal"
      default-type="stock_in"
      :locked-item="restockItem"
      :suggested-quantity="restockSuggestedQty"
      @recorded="fetchAlerts"
    />
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { AlertTriangle, CheckCircle2, PackagePlus, RefreshCw } from 'lucide-vue-next'
import api from '@/services/api'
import { useInventoryStore } from '@/stores/inventory'
import { useToastStore } from '@/stores/toast'
import {
  extractErrorMessage,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
  resolveImageUrl,
} from '@/utils/formatters'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import QuickMovementModal from '@/components/modals/QuickMovementModal.vue'

const inventory = useInventoryStore()
const toast = useToastStore()

const loading = ref(true)
const summary = ref(null)

const filters = reactive({
  severity: '',
  category_id: '',
  supplier_id: '',
})

const showRestockModal = ref(false)
const restockItem = ref(null)
const restockSuggestedQty = ref(10)

async function fetchAlerts() {
  loading.value = true
  try {
    const params = {}
    if (filters.severity) params.severity = filters.severity
    if (filters.category_id) params.category_id = Number(filters.category_id)
    if (filters.supplier_id) params.supplier_id = Number(filters.supplier_id)

    const { data } = await api.get('/api/reports/alerts', { params })
    summary.value = data
    inventory.fetchAlertBadge()
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load low-stock alerts.'))
  } finally {
    loading.value = false
  }
}

watch(
  () => [filters.severity, filters.category_id, filters.supplier_id],
  fetchAlerts
)

function openQuickRestock(item) {
  restockItem.value = item
  restockSuggestedQty.value = item.suggested_reorder_qty
  showRestockModal.value = true
}

onMounted(fetchAlerts)
</script>
