<template>
  <ModalDialog
    :model-value="modelValue"
    title="Bulk Import Stock Items (CSV / Excel)"
    subtitle="Upload 100+ inventory items at once from a .csv or .xlsx spreadsheet"
    size="lg"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="space-y-5">
      <!-- Template Download Bar -->
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl border border-indigo-200/80 dark:border-indigo-800/60 bg-indigo-50/70 dark:bg-indigo-500/10 p-4">
        <div class="text-xs sm:text-sm text-indigo-900 dark:text-indigo-200">
          <p class="font-semibold">Need a starter spreadsheet?</p>
          <p class="text-indigo-700/90 dark:text-indigo-300/80 mt-0.5">
            Required columns: <code class="font-mono">sku, name, category, supplier, cost_price, selling_price, quantity, reorder_level, unit</code>. Missing categories or suppliers are created automatically.
          </p>
        </div>
        <button
          type="button"
          class="btn-secondary shrink-0 text-xs"
          :disabled="downloadingTemplate"
          @click="handleDownloadTemplate"
        >
          <Download class="h-4 w-4" />
          Download Template
        </button>
      </div>

      <!-- Dropzone -->
      <div
        class="rounded-2xl border-2 border-dashed p-7 text-center transition cursor-pointer"
        :class="
          isDragging
            ? 'border-indigo-500 bg-indigo-50/60 dark:bg-indigo-500/10'
            : 'border-slate-300 dark:border-slate-700 hover:border-indigo-400 dark:hover:border-indigo-600 bg-slate-50/60 dark:bg-slate-800/40'
        "
        @dragover.prevent="isDragging = true"
        @dragleave.prevent="isDragging = false"
        @drop.prevent="handleDrop"
        @click="fileInput?.click()"
      >
        <input
          ref="fileInput"
          type="file"
          accept=".csv,.xlsx"
          class="hidden"
          @change="handleFileSelect"
        />
        <div class="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-100 dark:bg-indigo-500/20 text-indigo-600 dark:text-indigo-400 mb-3">
          <FileSpreadsheet class="h-6 w-6" />
        </div>
        <template v-if="selectedFile">
          <p class="text-sm font-semibold text-slate-900 dark:text-white">{{ selectedFile.name }}</p>
          <p class="text-xs text-slate-500 mt-1">
            {{ (selectedFile.size / 1024).toFixed(1) }} KB · Click or drag another file to replace
          </p>
        </template>
        <template v-else>
          <p class="text-sm font-semibold text-slate-900 dark:text-white">
            Drop your CSV or Excel (.xlsx) file here, or click to browse
          </p>
          <p class="text-xs text-slate-500 mt-1">Supports spreadsheets up to 10 MB (100+ / 1,000+ SKUs)</p>
        </template>
      </div>

      <!-- Update Existing SKU Option -->
      <label class="flex items-start gap-3 rounded-xl border border-slate-200 dark:border-slate-800 p-3.5 cursor-pointer select-none">
        <input
          v-model="updateExisting"
          type="checkbox"
          class="mt-0.5 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
        />
        <div class="text-xs sm:text-sm">
          <p class="font-semibold text-slate-900 dark:text-slate-100">Update existing items when SKU already exists</p>
          <p class="text-slate-500 dark:text-slate-400">
            If unchecked, duplicate SKUs are safely skipped and listed in the import report. Quantity changes automatically log audit adjustments.
          </p>
        </div>
      </label>

      <!-- Server Error -->
      <div
        v-if="errorMsg"
        class="rounded-xl border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 p-3.5 text-sm text-rose-700 dark:text-rose-300"
      >
        {{ errorMsg }}
      </div>

      <!-- Import Results Summary -->
      <div
        v-if="result"
        class="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/60 p-4 space-y-3"
      >
        <div class="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
          <CheckCircle2 class="h-5 w-5 text-emerald-500" />
          Import Completed ({{ result.total_rows }} rows processed)
        </div>

        <div class="grid grid-cols-3 gap-2.5 text-center">
          <div class="rounded-lg bg-emerald-50 dark:bg-emerald-500/15 p-2.5">
            <p class="text-[11px] font-semibold uppercase text-emerald-700 dark:text-emerald-300">Created</p>
            <p class="text-xl font-bold font-mono text-emerald-700 dark:text-emerald-300">{{ result.created_count }}</p>
          </div>
          <div class="rounded-lg bg-indigo-50 dark:bg-indigo-500/15 p-2.5">
            <p class="text-[11px] font-semibold uppercase text-indigo-700 dark:text-indigo-300">Updated</p>
            <p class="text-xl font-bold font-mono text-indigo-700 dark:text-indigo-300">{{ result.updated_count }}</p>
          </div>
          <div class="rounded-lg bg-amber-50 dark:bg-amber-500/15 p-2.5">
            <p class="text-[11px] font-semibold uppercase text-amber-700 dark:text-amber-300">Skipped</p>
            <p class="text-xl font-bold font-mono text-amber-700 dark:text-amber-300">{{ result.skipped_count }}</p>
          </div>
        </div>

        <div v-if="result.auto_created_categories.length || result.auto_created_suppliers.length" class="text-xs text-slate-600 dark:text-slate-300 space-y-1">
          <p v-if="result.auto_created_categories.length">
            <strong>New Categories Added:</strong> {{ result.auto_created_categories.join(', ') }}
          </p>
          <p v-if="result.auto_created_suppliers.length">
            <strong>New Suppliers Added:</strong> {{ result.auto_created_suppliers.join(', ') }}
          </p>
        </div>

        <div v-if="result.errors.length > 0" class="space-y-1.5">
          <p class="text-xs font-semibold text-rose-600 dark:text-rose-400">
            Row Issues ({{ result.errors.length }}):
          </p>
          <ul class="max-h-36 overflow-y-auto rounded-lg border border-rose-200 dark:border-rose-800/70 bg-white dark:bg-slate-900 divide-y divide-slate-100 dark:divide-slate-800 text-xs">
            <li v-for="(err, idx) in result.errors" :key="idx" class="px-3 py-1.5 text-slate-700 dark:text-slate-300">
              <span class="font-mono font-semibold text-rose-600">Row {{ err.row }}</span>
              <span v-if="err.sku" class="font-mono text-slate-500"> [{{ err.sku }}]</span>: {{ err.error }}
            </li>
          </ul>
        </div>
      </div>
    </div>

    <template #footer>
      <button type="button" class="btn-secondary" :disabled="uploading" @click="emit('update:modelValue', false)">
        {{ result ? 'Done' : 'Cancel' }}
      </button>
      <button
        type="button"
        class="btn-primary"
        :disabled="!selectedFile || uploading"
        @click="handleImport"
      >
        <Loader2 v-if="uploading" class="h-4 w-4 animate-spin" />
        <Upload v-else class="h-4 w-4" />
        {{ uploading ? 'Importing Items...' : 'Start Bulk Import' }}
      </button>
    </template>
  </ModalDialog>
</template>

<script setup>
import { ref, watch } from 'vue'
import { CheckCircle2, Download, FileSpreadsheet, Loader2, Upload } from 'lucide-vue-next'
import api, { downloadCsv } from '@/services/api'
import { useInventoryStore } from '@/stores/inventory'
import { useToastStore } from '@/stores/toast'
import { extractErrorMessage } from '@/utils/formatters'
import ModalDialog from '@/components/common/ModalDialog.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'imported'])

const inventory = useInventoryStore()
const toast = useToastStore()

const fileInput = ref(null)
const selectedFile = ref(null)
const isDragging = ref(false)
const updateExisting = ref(false)
const uploading = ref(false)
const downloadingTemplate = ref(false)
const errorMsg = ref('')
const result = ref(null)

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      selectedFile.value = null
      errorMsg.value = ''
      result.value = null
    }
  }
)

function acceptFile(file) {
  errorMsg.value = ''
  result.value = null
  if (!file) return
  const lower = file.name.toLowerCase()
  if (!lower.endsWith('.csv') && !lower.endsWith('.xlsx')) {
    errorMsg.value = 'Please select a .csv or .xlsx spreadsheet file.'
    return
  }
  selectedFile.value = file
}

function handleFileSelect(event) {
  acceptFile(event.target.files?.[0])
  event.target.value = ''
}

function handleDrop(event) {
  isDragging.value = false
  acceptFile(event.dataTransfer?.files?.[0])
}

async function handleDownloadTemplate() {
  downloadingTemplate.value = true
  try {
    await downloadCsv('/api/items/import/template', {}, 'voltstock-import-template.csv')
    toast.success('Downloaded bulk import CSV template.')
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to download template.'))
  } finally {
    downloadingTemplate.value = false
  }
}

async function handleImport() {
  if (uploading.value || !selectedFile.value) return
  uploading.value = true
  errorMsg.value = ''
  result.value = null

  try {
    const fd = new FormData()
    fd.append('file', selectedFile.value)
    fd.append('update_existing', String(updateExisting.value))

    const { data } = await api.post('/api/items/import', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    result.value = data
    toast.success(
      `Bulk import finished: ${data.created_count} created, ${data.updated_count} updated.`
    )
    await inventory.bootstrapLookups()
    emit('imported', data)
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, 'Bulk import failed.')
  } finally {
    uploading.value = false
  }
}
</script>
