<template>
  <div class="space-y-5">
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Customers Directory
        </h1>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Manage customer profiles, phone numbers, delivery addresses, and purchase totals.
        </p>
      </div>
      <button type="button" class="btn-primary" @click="openCreate">
        <UserPlus class="h-4 w-4" />
        Add Customer
      </button>
    </div>

    <div class="card p-4">
      <div class="relative max-w-md">
        <Search class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
        <input
          v-model="search"
          type="text"
          placeholder="Search customer by name or phone..."
          class="input-field pl-9"
        />
      </div>
    </div>

    <div class="card overflow-hidden">
      <LoadingSpinner v-if="loading && customers.length === 0" label="Loading customers..." />

      <EmptyState
        v-else-if="!loading && customers.length === 0"
        title="No customers found"
        description="Add regular buyers here or quick-add them while recording a sale."
      >
        <template #action>
          <button type="button" class="btn-primary" @click="openCreate">
            <UserPlus class="h-4 w-4" />
            Add Customer
          </button>
        </template>
      </EmptyState>

      <div v-else class="overflow-x-auto">
        <table class="min-w-full divide-y divide-slate-200/80 dark:divide-slate-800 text-sm">
          <thead class="bg-slate-50/80 dark:bg-slate-800/50 text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
            <tr>
              <th class="px-5 py-3 text-left font-semibold">Customer</th>
              <th class="px-4 py-3 text-left font-semibold">Phone</th>
              <th class="px-4 py-3 text-left font-semibold">Address &amp; Note</th>
              <th class="px-4 py-3 text-center font-semibold">Orders</th>
              <th class="px-4 py-3 text-right font-semibold">Total Spent</th>
              <th class="px-5 py-3 text-right font-semibold">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80">
            <tr
              v-for="cust in customers"
              :key="cust.id"
              class="hover:bg-slate-50/80 dark:hover:bg-slate-800/40 transition"
            >
              <td class="px-5 py-3.5 whitespace-nowrap">
                <div class="flex items-center gap-2.5">
                  <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 dark:bg-indigo-500/15 text-indigo-600 dark:text-indigo-400 font-bold text-xs uppercase">
                    {{ cust.name.slice(0, 2) }}
                  </div>
                  <div>
                    <p class="font-semibold text-slate-900 dark:text-white">{{ cust.name }}</p>
                    <p class="text-[11px] text-slate-400">Added {{ formatDateTime(cust.created_at) }}</p>
                  </div>
                </div>
              </td>
              <td class="px-4 py-3.5 whitespace-nowrap font-mono text-xs text-slate-700 dark:text-slate-300">
                <span v-if="cust.phone" class="inline-flex items-center gap-1.5">
                  <Phone class="h-3.5 w-3.5 text-slate-400" />
                  {{ cust.phone }}
                </span>
                <span v-else class="text-slate-400">—</span>
              </td>
              <td class="px-4 py-3.5 text-xs text-slate-600 dark:text-slate-300 max-w-xs">
                <p v-if="cust.address" class="truncate" :title="cust.address">{{ cust.address }}</p>
                <p v-if="cust.note" class="text-[11px] text-slate-400 truncate mt-0.5" :title="cust.note">
                  {{ cust.note }}
                </p>
                <span v-if="!cust.address && !cust.note" class="text-slate-400">—</span>
              </td>
              <td class="px-4 py-3.5 text-center whitespace-nowrap">
                <RouterLink
                  :to="{ name: 'sales', query: { customer_id: String(cust.id) } }"
                  class="inline-flex items-center gap-1 rounded-full bg-indigo-50 dark:bg-indigo-500/15 px-2.5 py-0.5 font-mono text-xs font-semibold text-indigo-700 dark:text-indigo-300 hover:bg-indigo-100 dark:hover:bg-indigo-500/25 transition"
                  title="View customer's sales history"
                >
                  {{ cust.sales_count }} order(s)
                </RouterLink>
              </td>
              <td class="px-4 py-3.5 text-right whitespace-nowrap font-mono">
                <p class="font-semibold text-slate-900 dark:text-white">{{ formatPrimaryCurrency(cust.total_spent) }}</p>
                <p v-if="formatSecondaryCurrency(cust.total_spent)" class="text-[11px] text-slate-500 dark:text-slate-400">
                  {{ formatSecondaryCurrency(cust.total_spent) }}
                </p>
              </td>
              <td class="px-5 py-3.5 text-right whitespace-nowrap">
                <div class="inline-flex items-center gap-1">
                  <button
                    type="button"
                    class="rounded-lg p-1.5 text-slate-400 hover:text-indigo-600 dark:hover:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-500/15 transition"
                    title="Edit Customer"
                    @click="openEdit(cust)"
                  >
                    <Pencil class="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    class="rounded-lg p-1.5 transition"
                    :class="
                      auth.isAdmin
                        ? 'text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-500/15'
                        : 'text-slate-300 dark:text-slate-700 cursor-not-allowed'
                    "
                    :disabled="!auth.isAdmin"
                    :title="auth.isAdmin ? 'Delete Customer' : 'Admin role required to delete customers'"
                    @click="askDelete(cust)"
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

    <!-- Customer Form Modal -->
    <ModalDialog
      v-model="showModal"
      :title="editing ? 'Edit Customer' : 'Add Customer'"
      size="md"
    >
      <form id="customer-form" class="space-y-4" @submit.prevent="saveCustomer">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label class="form-label">Full Name *</label>
            <input
              v-model="form.name"
              type="text"
              placeholder="e.g., Sokha Dara"
              class="input-field"
              required
            />
          </div>
          <div>
            <label class="form-label">Phone Number</label>
            <input
              v-model="form.phone"
              type="text"
              placeholder="e.g., 012 345 678"
              class="input-field font-mono"
            />
          </div>
        </div>

        <div>
          <label class="form-label">Address</label>
          <textarea
            v-model="form.address"
            rows="2"
            placeholder="Delivery address, street, district..."
            class="input-field"
          />
        </div>

        <div>
          <label class="form-label">Customer Note</label>
          <textarea
            v-model="form.note"
            rows="2"
            placeholder="VIP discount tier, preferred payment channel (e.g. ABA), remarks..."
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
        <button type="submit" form="customer-form" class="btn-primary" :disabled="saving">
          <Loader2 v-if="saving" class="h-4 w-4 animate-spin" />
          {{ editing ? 'Save Changes' : 'Create Customer' }}
        </button>
      </template>
    </ModalDialog>

    <ConfirmModal
      v-model="showDelete"
      title="Delete Customer"
      :message="`Delete customer '${deletingCustomer?.name}'? Customers with existing sales records cannot be deleted to preserve buyer history.`"
      confirm-label="Delete Customer"
      :loading="deleting"
      @confirm="executeDelete"
    />
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { Loader2, Pencil, Phone, Search, Trash2, UserPlus } from 'lucide-vue-next'
import api from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'
import {
  extractErrorMessage,
  formatDateTime,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
} from '@/utils/formatters'
import ConfirmModal from '@/components/common/ConfirmModal.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'

const auth = useAuthStore()
const toast = useToastStore()

const customers = ref([])
const loading = ref(true)
const search = ref('')

const showModal = ref(false)
const editing = ref(null)
const saving = ref(false)
const formError = ref('')
const form = reactive({
  name: '',
  phone: '',
  address: '',
  note: '',
})

const showDelete = ref(false)
const deletingCustomer = ref(null)
const deleting = ref(false)

async function fetchCustomers() {
  loading.value = true
  try {
    const params = search.value.trim() ? { search: search.value.trim() } : {}
    const { data } = await api.get('/api/customers', { params })
    customers.value = data
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load customers.'))
  } finally {
    loading.value = false
  }
}

let timer = null
watch(search, () => {
  clearTimeout(timer)
  timer = setTimeout(fetchCustomers, 220)
})

function openCreate() {
  editing.value = null
  form.name = ''
  form.phone = ''
  form.address = ''
  form.note = ''
  formError.value = ''
  showModal.value = true
}

function openEdit(cust) {
  editing.value = cust
  form.name = cust.name
  form.phone = cust.phone || ''
  form.address = cust.address || ''
  form.note = cust.note || ''
  formError.value = ''
  showModal.value = true
}

async function saveCustomer() {
  if (saving.value) return
  formError.value = ''
  saving.value = true
  try {
    const payload = {
      name: form.name.trim(),
      phone: form.phone.trim() || null,
      address: form.address.trim() || null,
      note: form.note.trim() || null,
    }
    if (editing.value) {
      await api.put(`/api/customers/${editing.value.id}`, payload)
      toast.success(`Updated customer '${payload.name}'.`)
    } else {
      await api.post('/api/customers', payload)
      toast.success(`Added customer '${payload.name}'.`)
    }
    showModal.value = false
    await fetchCustomers()
  } catch (err) {
    formError.value = extractErrorMessage(err, 'Failed to save customer.')
  } finally {
    saving.value = false
  }
}

function askDelete(cust) {
  if (!auth.isAdmin) return
  deletingCustomer.value = cust
  showDelete.value = true
}

async function executeDelete() {
  if (deleting.value || !deletingCustomer.value) return
  deleting.value = true
  try {
    await api.delete(`/api/customers/${deletingCustomer.value.id}`)
    toast.success(`Deleted customer '${deletingCustomer.value.name}'.`)
    showDelete.value = false
    await fetchCustomers()
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Unable to delete customer.'))
    showDelete.value = false
  } finally {
    deleting.value = false
  }
}

onMounted(fetchCustomers)
</script>
