<template>
  <div class="space-y-6">
    <div>
      <h1 class="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
        Stock Movements & Adjustments
      </h1>
      <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
        Record inbound purchases, outbound dispatches, and physical audit corrections with automatic stock updates.
      </p>
    </div>

    <div class="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
      <!-- Dedicated Transaction Form Panel -->
      <div class="card p-6 xl:col-span-4 space-y-5">
        <div>
          <h2 class="text-base font-semibold text-slate-900 dark:text-white">
            Record Transaction
          </h2>
          <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            Automatically updates live SKU stock and logs user, delta & timestamp.
          </p>
        </div>

        <!-- Type Selector -->
        <div class="grid grid-cols-3 gap-2">
          <button
            v-for="tab in tabs"
            :key="tab.value"
            type="button"
            class="flex flex-col items-center gap-1 rounded-xl border py-2.5 px-2 text-xs font-semibold transition"
            :class="
              form.movement_type === tab.value
                ? tab.activeClass
                : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-400 hover:bg-slate-50 dark:hover:bg-slate-800'
            "
            @click="switchType(tab.value)"
          >
            <component :is="tab.icon" class="h-4 w-4" />
            {{ tab.label }}
          </button>
        </div>

        <form class="space-y-4" @submit.prevent="submitMovement">
          <div>
            <label class="form-label">Inventory Item *</label>
            <select v-model.number="form.item_id" class="input-field" required>
              <option :value="null" disabled>Select an item...</option>
              <option v-for="it in allItems" :key="it.id" :value="it.id">
                [{{ it.sku }}] {{ it.name }} ({{ it.quantity }} {{ it.unit }})
              </option>
            </select>
          </div>

          <!-- Selected Item Live Summary -->
          <div
            v-if="selectedItem"
            class="rounded-xl border border-slate-200 dark:border-slate-700/80 bg-slate-50 dark:bg-slate-800/70 p-3.5 space-y-2"
          >
            <div class="flex items-center justify-between text-xs">
              <span class="text-slate-500 dark:text-slate-400">Current Stock</span>
              <span class="font-mono font-semibold text-slate-900 dark:text-white">
                {{ selectedItem.quantity }} {{ selectedItem.unit }}
              </span>
            </div>
            <div class="flex items-center justify-between text-xs">
              <span class="text-slate-500 dark:text-slate-400">Reorder Threshold</span>
              <span class="font-mono text-slate-600 dark:text-slate-300">
                {{ selectedItem.reorder_level }} {{ selectedItem.unit }}
              </span>
            </div>
            <div class="pt-2 border-t border-slate-200 dark:border-slate-700 flex items-center justify-between text-sm">
              <span class="font-medium text-slate-700 dark:text-slate-200">New Balance</span>
              <span
                class="font-mono font-bold"
                :class="
                  projectedStock < 0
                    ? 'text-rose-600'
                    : projectedStock === 0
                      ? 'text-rose-500'
                      : projectedStock <= selectedItem.reorder_level
                        ? 'text-amber-600 dark:text-amber-400'
                        : 'text-emerald-600 dark:text-emerald-400'
                "
              >
                {{ projectedStock }} {{ selectedItem.unit }}
              </span>
            </div>
          </div>

          <!-- Adjustment Mode Switch -->
          <div v-if="form.movement_type === 'adjustment'" class="space-y-2">
            <label class="form-label">Adjustment Method</label>
            <div class="grid grid-cols-2 rounded-lg bg-slate-100 dark:bg-slate-800 p-1 text-xs">
              <button
                type="button"
                class="rounded-md py-1.5 font-semibold transition"
                :class="adjustmentMode === 'delta' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
                @click="adjustmentMode = 'delta'"
              >
                Signed Delta (+/-)
              </button>
              <button
                type="button"
                class="rounded-md py-1.5 font-semibold transition"
                :class="adjustmentMode === 'audit' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
                @click="adjustmentMode = 'audit'"
              >
                Set Audited Count
              </button>
            </div>
          </div>

          <!-- Quantity Input -->
          <div v-if="form.movement_type === 'adjustment' && adjustmentMode === 'audit'">
            <label class="form-label">Audited Physical Count *</label>
            <input
              v-model.number="form.target_quantity"
              type="number"
              min="0"
              step="1"
              class="input-field font-mono"
              placeholder="Actual physical stock count"
              required
            />
            <p v-if="selectedItem" class="text-xs text-slate-500 mt-1">
              Calculated delta:
              <span class="font-mono font-semibold">
                {{ computedDelta > 0 ? '+' : '' }}{{ computedDelta }} {{ selectedItem.unit }}
              </span>
            </p>
          </div>

          <div v-else>
            <label class="form-label">
              {{
                form.movement_type === 'adjustment'
                  ? 'Quantity Delta (positive or negative) *'
                  : 'Quantity *'
              }}
            </label>
            <input
              v-model.number="form.quantity"
              type="number"
              :min="form.movement_type === 'adjustment' ? undefined : 1"
              step="1"
              class="input-field font-mono"
              required
            />
          </div>

          <div>
            <label class="form-label">Reason / Audit Note *</label>
            <textarea
              v-model="form.note"
              rows="3"
              class="input-field"
              :placeholder="notePlaceholder"
              required
            />
          </div>

          <div
            v-if="formError"
            class="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300"
          >
            {{ formError }}
          </div>

          <button
            type="submit"
            class="w-full py-2.5"
            :class="submitButtonClass"
            :disabled="submitting || !form.item_id || projectedStock < 0 || computedDelta === 0"
          >
            <Loader2 v-if="submitting" class="h-4 w-4 animate-spin" />
            Record {{ activeTabLabel }}
          </button>
        </form>
      </div>

      <!-- Movement Audit Ledger -->
      <div class="card xl:col-span-8 overflow-hidden">
        <div class="p-4 border-b border-slate-200/80 dark:border-slate-800 space-y-3">
          <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
            <div>
              <h2 class="text-base font-semibold text-slate-900 dark:text-white">
                Movement History Ledger
              </h2>
              <p class="text-xs text-slate-500 dark:text-slate-400">
                {{ total }} total stock transactions logged
              </p>
            </div>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
            <input
              v-model="ledgerFilters.search"
              type="text"
              placeholder="Search SKU, item, or note..."
              class="input-field text-xs"
            />
            <select v-model="ledgerFilters.movement_type" class="input-field text-xs">
              <option value="">All Types</option>
              <option value="stock_in">Stock In</option>
              <option value="stock_out">Stock Out</option>
              <option value="adjustment">Adjustments</option>
            </select>
            <input
              v-model="ledgerFilters.start_date"
              type="date"
              class="input-field text-xs"
              title="Start Date"
            />
            <input
              v-model="ledgerFilters.end_date"
              type="date"
              class="input-field text-xs"
              title="End Date"
            />
          </div>
        </div>

        <LoadingSpinner v-if="loading && movements.length === 0" label="Loading stock movements..." />

        <EmptyState
          v-else-if="!loading && movements.length === 0"
          title="No movement records found"
          description="Try broadening your date or type filter, or record a new transaction."
        />

        <div v-else class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200/80 dark:divide-slate-800 text-sm">
            <thead class="bg-slate-50/80 dark:bg-slate-800/50 text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <tr>
                <th class="px-4 py-3 text-left font-semibold">Timestamp</th>
                <th class="px-4 py-3 text-left font-semibold">Item</th>
                <th class="px-4 py-3 text-left font-semibold">Type</th>
                <th class="px-4 py-3 text-right font-semibold">Delta</th>
                <th class="px-4 py-3 text-left font-semibold">Note</th>
                <th class="px-4 py-3 text-left font-semibold">User</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80">
              <tr
                v-for="m in movements"
                :key="m.id"
                class="hover:bg-slate-50/80 dark:hover:bg-slate-800/40 transition"
              >
                <td class="px-4 py-3 text-xs text-slate-500 dark:text-slate-400 whitespace-nowrap">
                  {{ formatDateTime(m.created_at) }}
                </td>
                <td class="px-4 py-3">
                  <p class="font-medium text-slate-900 dark:text-slate-100">
                    {{ m.item_name }}
                    <span v-if="m.item_is_active === false" class="ml-1.5 rounded bg-slate-200 dark:bg-slate-700 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:text-slate-300">
                      Archived
                    </span>
                  </p>
                  <p class="text-xs font-mono text-slate-500">{{ m.item_sku }}</p>
                </td>
                <td class="px-4 py-3 whitespace-nowrap">
                  <StatusBadge :status="m.movement_type" />
                </td>
                <td class="px-4 py-3 text-right font-mono font-semibold whitespace-nowrap">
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
                <td class="px-4 py-3 text-xs text-slate-600 dark:text-slate-300 max-w-xs">
                  <span
                    v-if="m.sale_invoice_no"
                    class="inline-flex items-center rounded bg-indigo-50 dark:bg-indigo-500/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-indigo-700 dark:text-indigo-300 mr-1.5"
                  >
                    {{ m.sale_invoice_no }}
                  </span>
                  {{ m.note || '—' }}
                </td>
                <td class="px-4 py-3 text-xs font-medium text-slate-700 dark:text-slate-300 whitespace-nowrap">
                  {{ m.username }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div
          v-if="movements.length > 0"
          class="flex items-center justify-between px-4 py-3 border-t border-slate-200/80 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/60 text-xs text-slate-500"
        >
          <span>Page {{ page }} of {{ totalPages }}</span>
          <div class="flex gap-2">
            <button type="button" class="btn-secondary px-3 py-1 text-xs" :disabled="page <= 1" @click="goPage(page - 1)">
              Previous
            </button>
            <button type="button" class="btn-secondary px-3 py-1 text-xs" :disabled="page >= totalPages" @click="goPage(page + 1)">
              Next
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { ArrowDownLeft, ArrowUpRight, Loader2, SlidersHorizontal } from 'lucide-vue-next'
import api from '@/services/api'
import { useInventoryStore } from '@/stores/inventory'
import { useToastStore } from '@/stores/toast'
import { extractErrorMessage, formatDateTime } from '@/utils/formatters'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'

const inventory = useInventoryStore()
const toast = useToastStore()

const allItems = ref([])
const movements = ref([])
const total = ref(0)
const page = ref(1)
const totalPages = ref(1)
const loading = ref(true)
const submitting = ref(false)
const formError = ref('')
const adjustmentMode = ref('delta')

const form = reactive({
  item_id: null,
  movement_type: 'stock_in',
  quantity: 5,
  target_quantity: 0,
  note: '',
})

const ledgerFilters = reactive({
  search: '',
  movement_type: '',
  start_date: '',
  end_date: '',
})

const tabs = [
  {
    value: 'stock_in',
    label: 'Stock In',
    icon: ArrowDownLeft,
    activeClass: 'border-emerald-500 bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300',
  },
  {
    value: 'stock_out',
    label: 'Stock Out',
    icon: ArrowUpRight,
    activeClass: 'border-rose-500 bg-rose-50 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300',
  },
  {
    value: 'adjustment',
    label: 'Adjustment',
    icon: SlidersHorizontal,
    activeClass: 'border-amber-500 bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300',
  },
]

const selectedItem = computed(() => allItems.value.find((i) => i.id === form.item_id) || null)

const computedDelta = computed(() => {
  if (!selectedItem.value) return 0
  if (form.movement_type === 'stock_in') return Math.abs(Number(form.quantity || 0))
  if (form.movement_type === 'stock_out') return -Math.abs(Number(form.quantity || 0))
  if (adjustmentMode.value === 'audit') {
    return Number(form.target_quantity ?? 0) - selectedItem.value.quantity
  }
  return Number(form.quantity || 0)
})

const projectedStock = computed(() => {
  if (!selectedItem.value) return 0
  return selectedItem.value.quantity + computedDelta.value
})

const activeTabLabel = computed(
  () => tabs.find((t) => t.value === form.movement_type)?.label || 'Movement'
)

const notePlaceholder = computed(() => {
  if (form.movement_type === 'stock_in') return 'PO number, supplier invoice, or receiving dock note...'
  if (form.movement_type === 'stock_out') return 'Sales order number, customer name, or dispatch note...'
  return 'Reason for adjustment: damaged goods, lost item, or physical audit count...'
})

const submitButtonClass = computed(() => {
  if (form.movement_type === 'stock_in') return 'btn-emerald'
  if (form.movement_type === 'stock_out') return 'btn-danger'
  return 'btn-amber'
})

function switchType(type) {
  form.movement_type = type
  formError.value = ''
  if (type === 'adjustment') {
    form.quantity = -1
    form.target_quantity = selectedItem.value?.quantity ?? 0
  } else {
    form.quantity = 5
  }
}

watch(selectedItem, (it) => {
  if (it) form.target_quantity = it.quantity
})

async function fetchItems() {
  try {
    const { data } = await api.get('/api/items', { params: { page_size: 200, sort_by: 'name', sort_dir: 'asc' } })
    allItems.value = data.items
    if (!form.item_id && allItems.value.length > 0) {
      form.item_id = allItems.value[0].id
    }
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Unable to load items list.'))
  }
}

async function fetchMovements() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: 20 }
    if (ledgerFilters.search.trim()) params.search = ledgerFilters.search.trim()
    if (ledgerFilters.movement_type) params.movement_type = ledgerFilters.movement_type
    if (ledgerFilters.start_date) params.start_date = ledgerFilters.start_date
    if (ledgerFilters.end_date) params.end_date = ledgerFilters.end_date

    const { data } = await api.get('/api/movements', { params })
    movements.value = data.movements
    total.value = data.total
    totalPages.value = data.total_pages
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load movement history.'))
  } finally {
    loading.value = false
  }
}

let filterTimer = null
watch(
  () => ledgerFilters.search,
  () => {
    clearTimeout(filterTimer)
    filterTimer = setTimeout(() => {
      page.value = 1
      fetchMovements()
    }, 240)
  }
)

watch(
  () => [ledgerFilters.movement_type, ledgerFilters.start_date, ledgerFilters.end_date],
  () => {
    page.value = 1
    fetchMovements()
  }
)

function goPage(next) {
  page.value = next
  fetchMovements()
}

async function submitMovement() {
  if (submitting.value) return
  formError.value = ''
  if (!form.item_id) {
    formError.value = 'Please select an item.'
    return
  }
  if (computedDelta.value === 0) {
    formError.value = 'Quantity change must be non-zero.'
    return
  }
  if (!form.note.trim()) {
    formError.value = 'Please provide a reason note.'
    return
  }

  submitting.value = true
  try {
    const payload = {
      item_id: form.item_id,
      movement_type: form.movement_type,
      quantity: form.movement_type === 'adjustment' ? computedDelta.value : Math.abs(Number(form.quantity)),
      note: form.note.trim(),
    }
    if (form.movement_type === 'adjustment' && adjustmentMode.value === 'audit') {
      payload.target_quantity = Number(form.target_quantity)
    }

    const { data } = await api.post('/api/movements', payload)
    toast.success(
      `Recorded ${activeTabLabel.value} (${data.quantity_change > 0 ? '+' : ''}${data.quantity_change}) for ${data.item_sku}.`
    )
    form.note = ''
    await Promise.all([fetchItems(), fetchMovements(), inventory.fetchAlertBadge()])
  } catch (err) {
    formError.value = extractErrorMessage(err, 'Failed to record stock movement.')
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  await Promise.all([fetchItems(), fetchMovements()])
})
</script>
