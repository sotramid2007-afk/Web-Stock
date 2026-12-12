<template>
  <ModalDialog
    :model-value="modelValue"
    :title="isEditing ? 'Edit Stock Item' : 'Add New Stock Item'"
    :subtitle="isEditing ? `Updating SKU ${item?.sku}` : 'Create a new inventory SKU in your catalog'"
    size="xl"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <form id="item-form" class="space-y-5" @submit.prevent="handleSubmit">
      <!-- Helpful prompt when categories or suppliers have been cleared -->
      <div
        v-if="inventory.categories.length === 0 || inventory.suppliers.length === 0"
        class="rounded-xl border border-amber-200 dark:border-amber-800/70 bg-amber-50/80 dark:bg-amber-500/10 p-3.5 text-xs sm:text-sm text-amber-900 dark:text-amber-200 space-y-1.5"
      >
        <p class="font-semibold">Setup needed before adding items manually</p>
        <p>
          Please create at least one
          <RouterLink to="/categories" class="underline font-semibold" @click="emit('update:modelValue', false)">Category</RouterLink>
          and one
          <RouterLink to="/suppliers" class="underline font-semibold" @click="emit('update:modelValue', false)">Supplier</RouterLink>
          first — or use <strong>Bulk Import (CSV/Excel)</strong> in the Stock Catalog to auto-create them automatically.
        </p>
      </div>

      <!-- Image preview + URL/Upload -->
      <div class="flex flex-col sm:flex-row items-start sm:items-center gap-4 p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/70">
        <div class="h-16 w-16 rounded-xl overflow-hidden bg-slate-200 dark:bg-slate-700 flex items-center justify-center shrink-0 border border-slate-300/60 dark:border-slate-600">
          <img
            v-if="form.image_url"
            :src="resolveImageUrl(form.image_url)"
            alt="Item preview"
            class="h-full w-full object-cover"
          />
          <ImageIcon v-else class="h-7 w-7 text-slate-400" />
        </div>
        <div class="flex-1 w-full space-y-2">
          <label class="form-label mb-0">Item Image (URL or Upload)</label>
          <div class="flex flex-col sm:flex-row gap-2">
            <input
              v-model="form.image_url"
              type="text"
              placeholder="/static/images/laptop.svg or https://..."
              class="input-field flex-1"
            />
            <label class="btn-secondary cursor-pointer shrink-0">
              <Upload class="h-4 w-4" />
              <span>{{ uploading ? 'Uploading...' : 'Upload File' }}</span>
              <input
                type="file"
                accept=".png,.jpg,.jpeg,.webp,.gif"
                class="hidden"
                :disabled="uploading"
                @change="handleFileUpload"
              />
            </label>
          </div>
        </div>
      </div>

      <!-- Core Identifiers -->
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <label class="form-label">SKU / Barcode *</label>
          <input
            v-model="form.sku"
            type="text"
            placeholder="e.g., VS-LAP-016"
            class="input-field font-mono uppercase"
            :class="{ 'input-error': errors.sku }"
          />
          <p v-if="errors.sku" class="text-xs text-rose-500 mt-1">{{ errors.sku }}</p>
        </div>

        <div class="sm:col-span-2">
          <label class="form-label">Item Name *</label>
          <input
            v-model="form.name"
            type="text"
            placeholder="e.g., ProDock 100W USB-C Hub"
            class="input-field"
            :class="{ 'input-error': errors.name }"
          />
          <p v-if="errors.name" class="text-xs text-rose-500 mt-1">{{ errors.name }}</p>
        </div>
      </div>

      <!-- Category & Supplier -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label class="form-label">Category *</label>
          <select
            v-model.number="form.category_id"
            class="input-field"
            :class="{ 'input-error': errors.category_id }"
          >
            <option :value="null" disabled>Select a category</option>
            <option v-for="cat in inventory.categories" :key="cat.id" :value="cat.id">
              {{ cat.name }}
            </option>
          </select>
          <p v-if="errors.category_id" class="text-xs text-rose-500 mt-1">{{ errors.category_id }}</p>
        </div>

        <div>
          <label class="form-label">Supplier *</label>
          <select
            v-model.number="form.supplier_id"
            class="input-field"
            :class="{ 'input-error': errors.supplier_id }"
          >
            <option :value="null" disabled>Select a supplier</option>
            <option v-for="sup in inventory.suppliers" :key="sup.id" :value="sup.id">
              {{ sup.name }}
            </option>
          </select>
          <p v-if="errors.supplier_id" class="text-xs text-rose-500 mt-1">{{ errors.supplier_id }}</p>
        </div>
      </div>

      <!-- Pricing -->
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <label class="form-label">Cost Price (USD) *</label>
          <input
            v-model="form.cost_price"
            type="number"
            step="0.01"
            min="0"
            class="input-field font-mono"
            :class="{ 'input-error': errors.cost_price }"
          />
          <p v-if="errors.cost_price" class="text-xs text-rose-500 mt-1">{{ errors.cost_price }}</p>
        </div>

        <div>
          <label class="form-label">Selling Price (USD) *</label>
          <input
            v-model="form.selling_price"
            type="number"
            step="0.01"
            min="0"
            class="input-field font-mono"
            :class="{ 'input-error': errors.selling_price }"
          />
          <p v-if="errors.selling_price" class="text-xs text-rose-500 mt-1">{{ errors.selling_price }}</p>
        </div>

        <div class="flex flex-col justify-end">
          <div class="rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/70 px-3 py-2">
            <p class="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">Gross Margin</p>
            <p
              class="text-sm font-semibold font-mono"
              :class="marginPercent >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'"
            >
              {{ marginPercent.toFixed(1) }}% ({{ formatCurrency(unitProfit) }}/unit)
            </p>
          </div>
        </div>
      </div>

      <!-- Stock Controls -->
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <label class="form-label">Quantity in Stock *</label>
          <input
            v-model.number="form.quantity"
            type="number"
            min="0"
            step="1"
            class="input-field font-mono"
            :class="{ 'input-error': errors.quantity }"
          />
          <p v-if="errors.quantity" class="text-xs text-rose-500 mt-1">{{ errors.quantity }}</p>
          <p v-else-if="isEditing" class="text-[11px] text-slate-500 mt-1">
            Changing qty here logs an audit adjustment.
          </p>
        </div>

        <div>
          <label class="form-label">Reorder Threshold *</label>
          <input
            v-model.number="form.reorder_level"
            type="number"
            min="0"
            step="1"
            class="input-field font-mono"
            :class="{ 'input-error': errors.reorder_level }"
          />
          <p v-if="errors.reorder_level" class="text-xs text-rose-500 mt-1">{{ errors.reorder_level }}</p>
        </div>

        <div>
          <label class="form-label">Unit *</label>
          <select v-model="form.unit" class="input-field">
            <option value="pcs">pcs (Pieces)</option>
            <option value="box">box (Boxes)</option>
            <option value="kg">kg (Kilograms)</option>
            <option value="set">set (Sets)</option>
            <option value="pack">pack (Packs)</option>
            <option value="roll">roll (Rolls)</option>
          </select>
        </div>
      </div>

      <div
        v-if="serverError"
        class="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 px-4 py-3 text-sm text-rose-700 dark:text-rose-300"
      >
        {{ serverError }}
      </div>
    </form>

    <template #footer>
      <button type="button" class="btn-secondary" :disabled="saving" @click="emit('update:modelValue', false)">
        Cancel
      </button>
      <button type="submit" form="item-form" class="btn-primary" :disabled="saving || uploading">
        <Loader2 v-if="saving" class="h-4 w-4 animate-spin" />
        {{ isEditing ? 'Save Changes' : 'Create Item' }}
      </button>
    </template>
  </ModalDialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { Image as ImageIcon, Loader2, Upload } from 'lucide-vue-next'
import api from '@/services/api'
import { useInventoryStore } from '@/stores/inventory'
import { useToastStore } from '@/stores/toast'
import { extractErrorMessage, formatCurrency, resolveImageUrl } from '@/utils/formatters'
import ModalDialog from '@/components/common/ModalDialog.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  item: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'saved'])

const inventory = useInventoryStore()
const toast = useToastStore()

const saving = ref(false)
const uploading = ref(false)
const serverError = ref('')

const form = reactive({
  sku: '',
  name: '',
  category_id: null,
  supplier_id: null,
  cost_price: 0,
  selling_price: 0,
  quantity: 0,
  reorder_level: 10,
  unit: 'pcs',
  image_url: '',
})

const errors = reactive({})

const isEditing = computed(() => Boolean(props.item?.id))

const unitProfit = computed(() => Number(form.selling_price || 0) - Number(form.cost_price || 0))
const marginPercent = computed(() => {
  const sell = Number(form.selling_price || 0)
  return sell > 0 ? (unitProfit.value / sell) * 100 : 0
})

function resetForm() {
  Object.keys(errors).forEach((k) => delete errors[k])
  serverError.value = ''

  if (props.item) {
    form.sku = props.item.sku
    form.name = props.item.name
    form.category_id = props.item.category_id
    form.supplier_id = props.item.supplier_id
    form.cost_price = props.item.cost_price
    form.selling_price = props.item.selling_price
    form.quantity = props.item.quantity
    form.reorder_level = props.item.reorder_level
    form.unit = props.item.unit
    form.image_url = props.item.image_url || ''
  } else {
    form.sku = ''
    form.name = ''
    form.category_id = inventory.categories[0]?.id ?? null
    form.supplier_id = inventory.suppliers[0]?.id ?? null
    form.cost_price = ''
    form.selling_price = ''
    form.quantity = 0
    form.reorder_level = 10
    form.unit = 'pcs'
    form.image_url = ''
  }
}

watch(
  () => [props.modelValue, props.item],
  ([open]) => {
    if (open) resetForm()
  }
)

function validate() {
  Object.keys(errors).forEach((k) => delete errors[k])
  if (!form.sku || form.sku.trim().length < 2) errors.sku = 'SKU must be at least 2 characters.'
  if (!form.name || form.name.trim().length < 2) errors.name = 'Item name must be at least 2 characters.'
  if (!form.category_id) errors.category_id = 'Please choose a category.'
  if (!form.supplier_id) errors.supplier_id = 'Please choose a supplier.'
  if (form.cost_price === '' || Number(form.cost_price) < 0) errors.cost_price = 'Enter a valid non-negative cost.'
  if (form.selling_price === '' || Number(form.selling_price) < 0) errors.selling_price = 'Enter a valid non-negative price.'
  if (form.quantity === '' || Number(form.quantity) < 0 || !Number.isInteger(Number(form.quantity))) {
    errors.quantity = 'Quantity must be a whole number ≥ 0.'
  }
  if (form.reorder_level === '' || Number(form.reorder_level) < 0 || !Number.isInteger(Number(form.reorder_level))) {
    errors.reorder_level = 'Reorder threshold must be a whole number ≥ 0.'
  }
  return Object.keys(errors).length === 0
}

async function handleFileUpload(event) {
  const file = event.target.files?.[0]
  if (!file) return
  uploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', file)
    const { data } = await api.post('/api/items/upload-image', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    form.image_url = data.image_url
    toast.success('Item image uploaded.')
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to upload image.'))
  } finally {
    uploading.value = false
    event.target.value = ''
  }
}

async function handleSubmit() {
  if (saving.value || uploading.value) return
  if (!validate()) return
  saving.value = true
  serverError.value = ''

  const payload = {
    sku: form.sku.trim().toUpperCase(),
    name: form.name.trim(),
    category_id: Number(form.category_id),
    supplier_id: Number(form.supplier_id),
    cost_price: Number(form.cost_price).toFixed(2),
    selling_price: Number(form.selling_price).toFixed(2),
    quantity: Number(form.quantity),
    reorder_level: Number(form.reorder_level),
    unit: form.unit,
    image_url: form.image_url?.trim() || null,
  }

  try {
    let response
    if (isEditing.value) {
      response = await api.put(`/api/items/${props.item.id}`, payload)
      toast.success(`Updated ${response.data.sku} successfully.`)
    } else {
      response = await api.post('/api/items', payload)
      toast.success(`Added ${response.data.sku} to stock catalog.`)
    }
    inventory.fetchAlertBadge()
    emit('saved', response.data)
    emit('update:modelValue', false)
  } catch (err) {
    serverError.value = extractErrorMessage(err, 'Unable to save item.')
  } finally {
    saving.value = false
  }
}
</script>
