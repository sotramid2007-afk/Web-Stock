<template>
  <ModalDialog
    :model-value="modelValue"
    :title="modalTitle"
    subtitle="Updates live stock level and records an immutable audit trail entry"
    size="md"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <form id="quick-movement-form" class="space-y-4" @submit.prevent="handleSubmit">
      <!-- Movement Type Selector -->
      <div class="grid grid-cols-3 gap-2">
        <button
          v-for="tab in movementTabs"
          :key="tab.value"
          type="button"
          class="flex flex-col items-center gap-1 rounded-xl border p-2.5 text-xs font-semibold transition"
          :class="
            form.movement_type === tab.value
              ? tab.activeClass
              : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-400 hover:bg-slate-50 dark:hover:bg-slate-800'
          "
          @click="form.movement_type = tab.value"
        >
          <component :is="tab.icon" class="h-4 w-4" />
          {{ tab.label }}
        </button>
      </div>

      <!-- Item Selector -->
      <div>
        <label class="form-label">Select Item *</label>
        <select
          v-model.number="form.item_id"
          class="input-field"
          :disabled="Boolean(lockedItem)"
        >
          <option :value="null" disabled>Choose an inventory item</option>
          <option v-for="it in availableItems" :key="it.id" :value="it.id">
            [{{ it.sku }}] {{ it.name }} (Current: {{ it.quantity }} {{ it.unit }})
          </option>
        </select>
      </div>

      <!-- Quantity & Preview -->
      <div v-if="selectedItem" class="rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200/80 dark:border-slate-700/70 p-3.5 flex items-center justify-between text-sm">
        <div>
          <p class="text-xs text-slate-500 dark:text-slate-400">Current On-Hand</p>
          <p class="font-mono font-semibold text-slate-900 dark:text-white">
            {{ selectedItem.quantity }} {{ selectedItem.unit }}
          </p>
        </div>
        <ArrowRight class="h-4 w-4 text-slate-400" />
        <div class="text-right">
          <p class="text-xs text-slate-500 dark:text-slate-400">Projected Balance</p>
          <p
            class="font-mono font-bold"
            :class="
              projectedBalance < 0
                ? 'text-rose-600'
                : projectedBalance <= selectedItem.reorder_level
                  ? 'text-amber-600 dark:text-amber-400'
                  : 'text-emerald-600 dark:text-emerald-400'
            "
          >
            {{ projectedBalance }} {{ selectedItem.unit }}
          </p>
        </div>
      </div>

      <div>
        <label class="form-label">
          {{
            form.movement_type === 'adjustment'
              ? 'Signed Adjustment Delta (e.g., -2 or +5) *'
              : 'Quantity *'
          }}
        </label>
        <input
          v-model.number="form.quantity"
          type="number"
          :min="form.movement_type === 'adjustment' ? undefined : 1"
          step="1"
          class="input-field font-mono"
          placeholder="Enter quantity"
        />
      </div>

      <div>
        <label class="form-label">Reason / Reference Note *</label>
        <textarea
          v-model="form.note"
          rows="2"
          class="input-field"
          :placeholder="notePlaceholder"
        />
      </div>

      <div
        v-if="errorMsg"
        class="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300"
      >
        {{ errorMsg }}
      </div>
    </form>

    <template #footer>
      <button type="button" class="btn-secondary" :disabled="submitting" @click="emit('update:modelValue', false)">
        Cancel
      </button>
      <button
        type="submit"
        form="quick-movement-form"
        :class="submitButtonClass"
        :disabled="submitting || !form.item_id || projectedBalance < 0"
      >
        <Loader2 v-if="submitting" class="h-4 w-4 animate-spin" />
        Record {{ activeTabLabel }}
      </button>
    </template>
  </ModalDialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ArrowDownLeft, ArrowRight, ArrowUpRight, Loader2, SlidersHorizontal } from 'lucide-vue-next'
import api from '@/services/api'
import { useInventoryStore } from '@/stores/inventory'
import { useToastStore } from '@/stores/toast'
import { extractErrorMessage } from '@/utils/formatters'
import ModalDialog from '@/components/common/ModalDialog.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  defaultType: { type: String, default: 'stock_in' },
  lockedItem: { type: Object, default: null },
  suggestedQuantity: { type: Number, default: null },
})

const emit = defineEmits(['update:modelValue', 'recorded'])

const inventory = useInventoryStore()
const toast = useToastStore()

const itemsList = ref([])
const submitting = ref(false)
const errorMsg = ref('')

const form = reactive({
  item_id: null,
  movement_type: 'stock_in',
  quantity: 1,
  note: '',
})

const movementTabs = [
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

const availableItems = computed(() => {
  if (props.lockedItem) return [props.lockedItem]
  return itemsList.value
})

const selectedItem = computed(() =>
  availableItems.value.find((i) => i.id === form.item_id) || null
)

const projectedBalance = computed(() => {
  if (!selectedItem.value) return 0
  const qty = Number(form.quantity || 0)
  if (form.movement_type === 'stock_in') return selectedItem.value.quantity + Math.abs(qty)
  if (form.movement_type === 'stock_out') return selectedItem.value.quantity - Math.abs(qty)
  return selectedItem.value.quantity + qty
})

const activeTabLabel = computed(
  () => movementTabs.find((t) => t.value === form.movement_type)?.label || 'Movement'
)

const modalTitle = computed(() => `Quick ${activeTabLabel.value}`)

const notePlaceholder = computed(() => {
  if (form.movement_type === 'stock_in') return 'e.g., PO #4890 supplier delivery received'
  if (form.movement_type === 'stock_out') return 'e.g., Customer Order #2188 dispatched'
  return 'e.g., Damaged in warehouse / cycle count audit correction'
})

const submitButtonClass = computed(() => {
  if (form.movement_type === 'stock_in') return 'btn-emerald'
  if (form.movement_type === 'stock_out') return 'btn-danger'
  return 'btn-amber'
})

async function loadItemsIfNeeded() {
  if (props.lockedItem) return
  try {
    const { data } = await api.get('/api/items', { params: { page_size: 200, sort_by: 'name', sort_dir: 'asc' } })
    itemsList.value = data.items
    if (!form.item_id && itemsList.value.length > 0) {
      form.item_id = itemsList.value[0].id
    }
  } catch {
    itemsList.value = []
  }
}

watch(
  () => props.modelValue,
  async (open) => {
    if (!open) return
    errorMsg.value = ''
    form.movement_type = props.defaultType || 'stock_in'
    form.item_id = props.lockedItem?.id ?? null
    form.quantity = props.suggestedQuantity || (form.movement_type === 'adjustment' ? -1 : 10)
    form.note = props.suggestedQuantity
      ? `Restock order for low-stock item (${props.lockedItem?.sku})`
      : ''
    await loadItemsIfNeeded()
  }
)

async function handleSubmit() {
  if (submitting.value) return
  errorMsg.value = ''
  if (!form.item_id) {
    errorMsg.value = 'Please select an item.'
    return
  }
  const qty = Number(form.quantity)
  if (!Number.isInteger(qty) || qty === 0) {
    errorMsg.value = 'Enter a non-zero whole number.'
    return
  }
  if (!form.note.trim()) {
    errorMsg.value = 'Please enter a brief reason or reference note.'
    return
  }

  submitting.value = true
  try {
    const { data } = await api.post('/api/movements', {
      item_id: form.item_id,
      movement_type: form.movement_type,
      quantity: form.movement_type === 'adjustment' ? qty : Math.abs(qty),
      note: form.note.trim(),
    })
    toast.success(
      `${activeTabLabel.value} recorded for ${data.item_sku}. New stock: ${data.resulting_quantity} ${data.item_unit}.`
    )
    inventory.fetchAlertBadge()
    emit('recorded', data)
    emit('update:modelValue', false)
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, 'Unable to record stock movement.')
  } finally {
    submitting.value = false
  }
}
</script>
