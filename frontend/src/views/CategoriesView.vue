<template>
  <div class="space-y-5">
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Categories Management
        </h1>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Organize inventory lines and monitor unit count & cost valuation per category.
        </p>
      </div>
      <div class="flex items-center gap-2">
        <button
          type="button"
          class="btn-primary"
          :disabled="!auth.isAdmin"
          :title="auth.isAdmin ? 'Add Category' : 'Admin role required to manage categories'"
          @click="openCreate"
        >
          <Plus class="h-4 w-4" />
          Add Category
        </button>
      </div>
    </div>

    <div
      v-if="!auth.isAdmin"
      class="rounded-xl border border-sky-200 dark:border-sky-800/70 bg-sky-50/70 dark:bg-sky-500/10 px-4 py-3 text-xs sm:text-sm text-sky-800 dark:text-sky-200 flex items-center gap-2.5"
    >
      <ShieldAlert class="h-4 w-4 shrink-0" />
      Viewing in Staff mode. Contact an Admin to create, rename, or remove product categories.
    </div>

    <div class="card p-4">
      <div class="relative max-w-md">
        <Search class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
        <input
          v-model="search"
          type="text"
          placeholder="Filter categories by name or description..."
          class="input-field pl-9"
        />
      </div>
    </div>

    <LoadingSpinner v-if="loading && categories.length === 0" label="Loading categories..." />

    <EmptyState
      v-else-if="!loading && categories.length === 0"
      title="No categories found"
      description="Create your first product category to organize stock items."
    />

    <div v-else class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
      <div
        v-for="cat in categories"
        :key="cat.id"
        class="card p-5 flex flex-col justify-between gap-4 hover:border-indigo-300 dark:hover:border-indigo-700/80 transition"
      >
        <div>
          <div class="flex items-start justify-between gap-2">
            <div class="flex items-center gap-2.5 min-w-0">
              <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-50 dark:bg-indigo-500/15 text-indigo-600 dark:text-indigo-400">
                <FolderKanban class="h-5 w-5" />
              </div>
              <h3 class="text-base font-semibold text-slate-900 dark:text-white truncate">
                {{ cat.name }}
              </h3>
            </div>
            <div v-if="auth.isAdmin" class="flex items-center gap-1 shrink-0">
              <button
                type="button"
                class="rounded-lg p-1.5 text-slate-400 hover:text-indigo-600 dark:hover:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-500/15 transition"
                title="Edit Category"
                @click="openEdit(cat)"
              >
                <Pencil class="h-4 w-4" />
              </button>
              <button
                type="button"
                class="rounded-lg p-1.5 text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-500/15 transition"
                title="Delete Category"
                @click="askDelete(cat)"
              >
                <Trash2 class="h-4 w-4" />
              </button>
            </div>
          </div>

          <p class="text-sm text-slate-500 dark:text-slate-400 mt-2.5 line-clamp-2 min-h-[2.5rem]">
            {{ cat.description || 'No description provided.' }}
          </p>
        </div>

        <div class="grid grid-cols-3 gap-2 pt-3.5 border-t border-slate-100 dark:border-slate-800 text-center">
          <div class="rounded-lg bg-slate-50 dark:bg-slate-800/70 py-2 px-1">
            <p class="text-[11px] text-slate-500">SKUs</p>
            <p class="font-mono text-sm font-bold text-slate-900 dark:text-white">{{ cat.item_count }}</p>
          </div>
          <div class="rounded-lg bg-slate-50 dark:bg-slate-800/70 py-2 px-1">
            <p class="text-[11px] text-slate-500">Units</p>
            <p class="font-mono text-sm font-bold text-slate-900 dark:text-white">{{ formatNumber(cat.total_units) }}</p>
          </div>
          <div class="rounded-lg bg-slate-50 dark:bg-slate-800/70 py-2 px-1">
            <p class="text-[11px] text-slate-500">Cost Val.</p>
            <p class="font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400 truncate">
              {{ formatPrimaryCurrency(cat.total_value) }}
            </p>
            <p
              v-if="formatSecondaryCurrency(cat.total_value)"
              class="font-mono text-[10px] text-emerald-600/75 dark:text-emerald-400/75 truncate"
            >
              {{ formatSecondaryCurrency(cat.total_value) }}
            </p>
          </div>
        </div>
      </div>
    </div>

    <!-- Create/Edit Modal -->
    <ModalDialog
      v-model="showModal"
      :title="editing ? 'Edit Category' : 'Add Category'"
      size="sm"
    >
      <form id="category-form" class="space-y-4" @submit.prevent="saveCategory">
        <div>
          <label class="form-label">Category Name *</label>
          <input
            v-model="form.name"
            type="text"
            placeholder="e.g., Smart Home & IoT"
            class="input-field"
            required
          />
        </div>
        <div>
          <label class="form-label">Description</label>
          <textarea
            v-model="form.description"
            rows="3"
            placeholder="Optional summary of products in this category..."
            class="input-field"
          />
        </div>
        <div
          v-if="formError"
          class="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300"
        >
          {{ formError }}
        </div>
      </form>
      <template #footer>
        <button type="button" class="btn-secondary" :disabled="saving" @click="showModal = false">Cancel</button>
        <button type="submit" form="category-form" class="btn-primary" :disabled="saving">
          <Loader2 v-if="saving" class="h-4 w-4 animate-spin" />
          {{ editing ? 'Save Changes' : 'Create Category' }}
        </button>
      </template>
    </ModalDialog>

    <ConfirmModal
      v-model="showDelete"
      title="Delete Category"
      :message="`Delete category '${deletingCat?.name}'? Categories with assigned items cannot be deleted until items are reassigned.`"
      confirm-label="Delete Category"
      :loading="deleting"
      @confirm="executeDelete"
    />
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { FolderKanban, Loader2, Pencil, Plus, Search, ShieldAlert, Trash2 } from 'lucide-vue-next'
import api from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useInventoryStore } from '@/stores/inventory'
import { useToastStore } from '@/stores/toast'
import {
  extractErrorMessage,
  formatNumber,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
} from '@/utils/formatters'
import ConfirmModal from '@/components/common/ConfirmModal.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'

const auth = useAuthStore()
const inventory = useInventoryStore()
const toast = useToastStore()

const categories = ref([])
const loading = ref(true)
const search = ref('')

const showModal = ref(false)
const editing = ref(null)
const saving = ref(false)
const formError = ref('')
const form = reactive({ name: '', description: '' })

const showDelete = ref(false)
const deletingCat = ref(null)
const deleting = ref(false)

async function fetchCategories() {
  loading.value = true
  try {
    const params = search.value.trim() ? { search: search.value.trim() } : {}
    const { data } = await api.get('/api/categories', { params })
    categories.value = data
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load categories.'))
  } finally {
    loading.value = false
  }
}

let timer = null
watch(search, () => {
  clearTimeout(timer)
  timer = setTimeout(fetchCategories, 220)
})

function openCreate() {
  editing.value = null
  form.name = ''
  form.description = ''
  formError.value = ''
  showModal.value = true
}

function openEdit(cat) {
  editing.value = cat
  form.name = cat.name
  form.description = cat.description || ''
  formError.value = ''
  showModal.value = true
}

async function saveCategory() {
  if (saving.value) return
  formError.value = ''
  saving.value = true
  try {
    const payload = {
      name: form.name.trim(),
      description: form.description.trim() || null,
    }
    if (editing.value) {
      await api.put(`/api/categories/${editing.value.id}`, payload)
      toast.success(`Updated category '${payload.name}'.`)
    } else {
      await api.post('/api/categories', payload)
      toast.success(`Created category '${payload.name}'.`)
    }
    showModal.value = false
    await Promise.all([fetchCategories(), inventory.fetchCategories()])
  } catch (err) {
    formError.value = extractErrorMessage(err, 'Failed to save category.')
  } finally {
    saving.value = false
  }
}

function askDelete(cat) {
  deletingCat.value = cat
  showDelete.value = true
}

async function executeDelete() {
  if (deleting.value || !deletingCat.value) return
  deleting.value = true
  try {
    await api.delete(`/api/categories/${deletingCat.value.id}`)
    toast.success(`Deleted category '${deletingCat.value.name}'.`)
    showDelete.value = false
    await Promise.all([fetchCategories(), inventory.fetchCategories()])
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Unable to delete category.'))
    showDelete.value = false
  } finally {
    deleting.value = false
  }
}

onMounted(fetchCategories)
</script>
