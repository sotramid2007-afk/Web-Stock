<template>
  <div class="space-y-5">
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Suppliers Directory
        </h1>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Store vendor contacts, dispatch emails, phone numbers, and warehouse addresses.
        </p>
      </div>
      <button
        type="button"
        class="btn-primary"
        :disabled="!auth.isAdmin"
        :title="auth.isAdmin ? 'Add Supplier' : 'Admin role required to manage suppliers'"
        @click="openCreate"
      >
        <Plus class="h-4 w-4" />
        Add Supplier
      </button>
    </div>

    <div
      v-if="!auth.isAdmin"
      class="rounded-xl border border-sky-200 dark:border-sky-800/70 bg-sky-50/70 dark:bg-sky-500/10 px-4 py-3 text-xs sm:text-sm text-sky-800 dark:text-sky-200 flex items-center gap-2.5"
    >
      <ShieldAlert class="h-4 w-4 shrink-0" />
      Viewing in Staff mode. Contact an Admin to add, update, or remove suppliers.
    </div>

    <div class="card p-4">
      <div class="relative max-w-md">
        <Search class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
        <input
          v-model="search"
          type="text"
          placeholder="Search supplier name, contact, email, or city..."
          class="input-field pl-9"
        />
      </div>
    </div>

    <div class="card overflow-hidden">
      <LoadingSpinner v-if="loading && suppliers.length === 0" label="Loading suppliers..." />

      <EmptyState
        v-else-if="!loading && suppliers.length === 0"
        title="No suppliers found"
        description="Add hardware vendors and distributors to link them to your stock items."
      />

      <div v-else class="overflow-x-auto">
        <table class="min-w-full divide-y divide-slate-200/80 dark:divide-slate-800 text-sm">
          <thead class="bg-slate-50/80 dark:bg-slate-800/50 text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
            <tr>
              <th class="px-5 py-3 text-left font-semibold">Supplier</th>
              <th class="px-4 py-3 text-left font-semibold">Contact Person</th>
              <th class="px-4 py-3 text-left font-semibold">Phone & Email</th>
              <th class="px-4 py-3 text-left font-semibold">Address</th>
              <th class="px-4 py-3 text-center font-semibold">Linked SKUs</th>
              <th v-if="auth.isAdmin" class="px-5 py-3 text-right font-semibold">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80">
            <tr
              v-for="sup in suppliers"
              :key="sup.id"
              class="hover:bg-slate-50/80 dark:hover:bg-slate-800/40 transition"
            >
              <td class="px-5 py-3.5 font-semibold text-slate-900 dark:text-white whitespace-nowrap">
                <div class="flex items-center gap-2.5">
                  <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-100 dark:bg-slate-800 text-indigo-600 dark:text-indigo-400">
                    <Truck class="h-4 w-4" />
                  </div>
                  {{ sup.name }}
                </div>
              </td>
              <td class="px-4 py-3.5 text-slate-700 dark:text-slate-300 whitespace-nowrap">
                {{ sup.contact_name }}
              </td>
              <td class="px-4 py-3.5 text-xs space-y-1 whitespace-nowrap">
                <p v-if="sup.phone" class="flex items-center gap-1.5 text-slate-700 dark:text-slate-300 font-mono">
                  <Phone class="h-3.5 w-3.5 text-slate-400" />
                  {{ sup.phone }}
                </p>
                <p v-if="sup.email" class="flex items-center gap-1.5 text-indigo-600 dark:text-indigo-400">
                  <Mail class="h-3.5 w-3.5" />
                  {{ sup.email }}
                </p>
              </td>
              <td class="px-4 py-3.5 text-xs text-slate-500 dark:text-slate-400 max-w-xs">
                <span class="inline-flex items-start gap-1.5">
                  <MapPin class="h-3.5 w-3.5 shrink-0 mt-0.5 text-slate-400" />
                  {{ sup.address || '—' }}
                </span>
              </td>
              <td class="px-4 py-3.5 text-center">
                <span class="inline-flex items-center justify-center rounded-full bg-slate-100 dark:bg-slate-800 px-2.5 py-0.5 font-mono text-xs font-semibold text-slate-700 dark:text-slate-300">
                  {{ sup.item_count }}
                </span>
              </td>
              <td v-if="auth.isAdmin" class="px-5 py-3.5 text-right whitespace-nowrap">
                <div class="inline-flex items-center gap-1">
                  <button
                    type="button"
                    class="rounded-lg p-1.5 text-slate-400 hover:text-indigo-600 dark:hover:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-500/15 transition"
                    title="Edit Supplier"
                    @click="openEdit(sup)"
                  >
                    <Pencil class="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    class="rounded-lg p-1.5 text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-500/15 transition"
                    title="Delete Supplier"
                    @click="askDelete(sup)"
                  >
                    <Trash2 class="h-4 w-4" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- Supplier Form Modal -->
    <ModalDialog
      v-model="showModal"
      :title="editing ? 'Edit Supplier' : 'Add Supplier'"
      size="md"
    >
      <form id="supplier-form" class="space-y-4" @submit.prevent="saveSupplier">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label class="form-label">Company Name *</label>
            <input v-model="form.name" type="text" placeholder="e.g., Horizon Tech Supply" class="input-field" required />
          </div>
          <div>
            <label class="form-label">Contact Person *</label>
            <input v-model="form.contact_name" type="text" placeholder="e.g., Clara Jensen" class="input-field" required />
          </div>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label class="form-label">Phone Number</label>
            <input v-model="form.phone" type="text" placeholder="+1 (555) 234-5678" class="input-field" />
          </div>
          <div>
            <label class="form-label">Email Address</label>
            <input v-model="form.email" type="email" placeholder="orders@supplier.com" class="input-field" />
          </div>
        </div>
        <div>
          <label class="form-label">Address</label>
          <textarea v-model="form.address" rows="2" placeholder="Street, City, State, Postal Code" class="input-field" />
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
        <button type="submit" form="supplier-form" class="btn-primary" :disabled="saving">
          <Loader2 v-if="saving" class="h-4 w-4 animate-spin" />
          {{ editing ? 'Save Changes' : 'Create Supplier' }}
        </button>
      </template>
    </ModalDialog>

    <ConfirmModal
      v-model="showDelete"
      title="Delete Supplier"
      :message="`Delete supplier '${deletingSup?.name}'? Suppliers currently linked to stock items cannot be removed.`"
      confirm-label="Delete Supplier"
      :loading="deleting"
      @confirm="executeDelete"
    />
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { Loader2, Mail, MapPin, Pencil, Phone, Plus, Search, ShieldAlert, Trash2, Truck } from 'lucide-vue-next'
import api from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useInventoryStore } from '@/stores/inventory'
import { useToastStore } from '@/stores/toast'
import { extractErrorMessage } from '@/utils/formatters'
import ConfirmModal from '@/components/common/ConfirmModal.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'

const auth = useAuthStore()
const inventory = useInventoryStore()
const toast = useToastStore()

const suppliers = ref([])
const loading = ref(true)
const search = ref('')

const showModal = ref(false)
const editing = ref(null)
const saving = ref(false)
const formError = ref('')
const form = reactive({
  name: '',
  contact_name: '',
  phone: '',
  email: '',
  address: '',
})

const showDelete = ref(false)
const deletingSup = ref(null)
const deleting = ref(false)

async function fetchSuppliers() {
  loading.value = true
  try {
    const params = search.value.trim() ? { search: search.value.trim() } : {}
    const { data } = await api.get('/api/suppliers', { params })
    suppliers.value = data
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load suppliers.'))
  } finally {
    loading.value = false
  }
}

let timer = null
watch(search, () => {
  clearTimeout(timer)
  timer = setTimeout(fetchSuppliers, 220)
})

function openCreate() {
  editing.value = null
  form.name = ''
  form.contact_name = ''
  form.phone = ''
  form.email = ''
  form.address = ''
  formError.value = ''
  showModal.value = true
}

function openEdit(sup) {
  editing.value = sup
  form.name = sup.name
  form.contact_name = sup.contact_name
  form.phone = sup.phone || ''
  form.email = sup.email || ''
  form.address = sup.address || ''
  formError.value = ''
  showModal.value = true
}

async function saveSupplier() {
  if (saving.value) return
  formError.value = ''
  saving.value = true
  try {
    const payload = {
      name: form.name.trim(),
      contact_name: form.contact_name.trim(),
      phone: form.phone.trim() || null,
      email: form.email.trim() || null,
      address: form.address.trim() || null,
    }
    if (editing.value) {
      await api.put(`/api/suppliers/${editing.value.id}`, payload)
      toast.success(`Updated supplier '${payload.name}'.`)
    } else {
      await api.post('/api/suppliers', payload)
      toast.success(`Added supplier '${payload.name}'.`)
    }
    showModal.value = false
    await Promise.all([fetchSuppliers(), inventory.fetchSuppliers()])
  } catch (err) {
    formError.value = extractErrorMessage(err, 'Failed to save supplier.')
  } finally {
    saving.value = false
  }
}

function askDelete(sup) {
  deletingSup.value = sup
  showDelete.value = true
}

async function executeDelete() {
  if (deleting.value || !deletingSup.value) return
  deleting.value = true
  try {
    await api.delete(`/api/suppliers/${deletingSup.value.id}`)
    toast.success(`Deleted supplier '${deletingSup.value.name}'.`)
    showDelete.value = false
    await Promise.all([fetchSuppliers(), inventory.fetchSuppliers()])
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Unable to delete supplier.'))
    showDelete.value = false
  } finally {
    deleting.value = false
  }
}

onMounted(fetchSuppliers)
</script>
