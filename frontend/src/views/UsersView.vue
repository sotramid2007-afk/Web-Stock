<template>
  <div class="space-y-5">
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Team & Access Control
        </h1>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Manage Admin and Staff accounts and role-based permissions.
        </p>
      </div>
      <button type="button" class="btn-primary" @click="openCreate">
        <UserPlus class="h-4 w-4" />
        Add Team Member
      </button>
    </div>

    <div class="card overflow-hidden">
      <LoadingSpinner v-if="loading && users.length === 0" label="Loading team members..." />

      <div v-else class="overflow-x-auto">
        <table class="min-w-full divide-y divide-slate-200/80 dark:divide-slate-800 text-sm">
          <thead class="bg-slate-50/80 dark:bg-slate-800/50 text-xs uppercase tracking-wider text-slate-500">
            <tr>
              <th class="px-5 py-3 text-left font-semibold">User</th>
              <th class="px-4 py-3 text-left font-semibold">Email</th>
              <th class="px-4 py-3 text-left font-semibold">Role</th>
              <th class="px-4 py-3 text-left font-semibold">Created</th>
              <th class="px-5 py-3 text-right font-semibold">Actions</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80">
            <tr v-for="u in users" :key="u.id" class="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
              <td class="px-5 py-3.5 font-semibold text-slate-900 dark:text-white">
                {{ u.username }}
                <span v-if="u.id === auth.user?.id" class="ml-1.5 text-[11px] font-medium text-indigo-600 dark:text-indigo-400">(You)</span>
              </td>
              <td class="px-4 py-3.5 text-slate-600 dark:text-slate-300">{{ u.email }}</td>
              <td class="px-4 py-3.5"><StatusBadge :status="u.role" /></td>
              <td class="px-4 py-3.5 text-xs text-slate-500">{{ formatDateTime(u.created_at) }}</td>
              <td class="px-5 py-3.5 text-right whitespace-nowrap">
                <div class="inline-flex items-center gap-2">
                  <button
                    type="button"
                    class="btn-secondary text-xs py-1 px-2.5"
                    :disabled="u.id === auth.user?.id"
                    @click="toggleRole(u)"
                  >
                    Make {{ u.role === 'admin' ? 'Staff' : 'Admin' }}
                  </button>
                  <button
                    type="button"
                    class="rounded-lg p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-500/15 disabled:opacity-30 disabled:cursor-not-allowed transition"
                    :disabled="u.id === auth.user?.id"
                    title="Delete User"
                    @click="askDelete(u)"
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

    <ModalDialog v-model="showModal" title="Add Team Member" size="sm">
      <form id="user-form" class="space-y-4" @submit.prevent="createUser">
        <div>
          <label class="form-label">Username *</label>
          <input v-model="form.username" type="text" class="input-field" required minlength="3" />
        </div>
        <div>
          <label class="form-label">Email *</label>
          <input v-model="form.email" type="email" class="input-field" required />
        </div>
        <div>
          <label class="form-label">Temporary Password *</label>
          <input v-model="form.password" type="password" class="input-field" required minlength="6" />
        </div>
        <div>
          <label class="form-label">Role *</label>
          <select v-model="form.role" class="input-field">
            <option value="staff">Staff (Inventory & Movements)</option>
            <option value="admin">Admin (Full Control)</option>
          </select>
        </div>
        <div
          v-if="formError"
          class="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300"
        >
          {{ formError }}
        </div>
      </form>
      <template #footer>
        <button type="button" class="btn-secondary" @click="showModal = false">Cancel</button>
        <button type="submit" form="user-form" class="btn-primary" :disabled="saving">
          <Loader2 v-if="saving" class="h-4 w-4 animate-spin" />
          Create Account
        </button>
      </template>
    </ModalDialog>

    <ConfirmModal
      v-model="showDelete"
      title="Delete Team Member"
      :message="`Delete user '${deletingUser?.username}'? Users who have logged stock movements cannot be removed to preserve the audit trail.`"
      confirm-label="Delete User"
      :loading="deleting"
      @confirm="executeDelete"
    />
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { Loader2, Trash2, UserPlus } from 'lucide-vue-next'
import api from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'
import { extractErrorMessage, formatDateTime } from '@/utils/formatters'
import ConfirmModal from '@/components/common/ConfirmModal.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'

const auth = useAuthStore()
const toast = useToastStore()

const users = ref([])
const loading = ref(true)
const showModal = ref(false)
const saving = ref(false)
const formError = ref('')

const form = reactive({
  username: '',
  email: '',
  password: '',
  role: 'staff',
})

const showDelete = ref(false)
const deletingUser = ref(null)
const deleting = ref(false)

async function fetchUsers() {
  loading.value = true
  try {
    const { data } = await api.get('/api/auth/users')
    users.value = data
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load users.'))
  } finally {
    loading.value = false
  }
}

function openCreate() {
  form.username = ''
  form.email = ''
  form.password = ''
  form.role = 'staff'
  formError.value = ''
  showModal.value = true
}

async function createUser() {
  if (saving.value) return
  formError.value = ''
  saving.value = true
  try {
    await api.post('/api/auth/users', { ...form })
    toast.success(`Created user '${form.username}'.`)
    showModal.value = false
    fetchUsers()
  } catch (err) {
    formError.value = extractErrorMessage(err, 'Unable to create user.')
  } finally {
    saving.value = false
  }
}

async function toggleRole(user) {
  const nextRole = user.role === 'admin' ? 'staff' : 'admin'
  try {
    await api.patch(`/api/auth/users/${user.id}/role`, { role: nextRole })
    toast.success(`Updated '${user.username}' role to ${nextRole}.`)
    fetchUsers()
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to update user role.'))
  }
}

function askDelete(user) {
  deletingUser.value = user
  showDelete.value = true
}

async function executeDelete() {
  if (deleting.value || !deletingUser.value) return
  deleting.value = true
  try {
    await api.delete(`/api/auth/users/${deletingUser.value.id}`)
    toast.success(`Deleted user '${deletingUser.value.username}'.`)
    showDelete.value = false
    fetchUsers()
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Unable to delete user.'))
    showDelete.value = false
  } finally {
    deleting.value = false
  }
}

onMounted(fetchUsers)
</script>
