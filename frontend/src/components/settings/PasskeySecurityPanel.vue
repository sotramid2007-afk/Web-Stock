<template>
  <div class="space-y-5">
    <!-- Security Overview & Add Passkey Card -->
    <div class="card p-6 space-y-5">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div class="flex items-start gap-3.5">
          <div class="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-indigo-50 dark:bg-indigo-500/15 text-indigo-600 dark:text-indigo-400">
            <Fingerprint class="h-6 w-6" />
          </div>
          <div>
            <h2 class="text-base font-semibold text-slate-900 dark:text-white">
              Passkeys (WebAuthn / FIDO2)
            </h2>
            <p class="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-0.5 max-w-2xl">
              Sign in faster and more securely using Face ID, Touch ID, Windows Hello, Android fingerprint, or a hardware security key — while keeping password login available as a fallback.
            </p>
          </div>
        </div>

        <button
          type="button"
          class="btn-primary shrink-0"
          :disabled="!webauthnSupported"
          @click="openAddModal"
        >
          <Plus class="h-4 w-4" />
          Add a Passkey
        </button>
      </div>

      <!-- Browser Capability Banner -->
      <div
        v-if="!webauthnSupported"
        class="rounded-xl border border-amber-200 dark:border-amber-800/70 bg-amber-50 dark:bg-amber-500/10 px-4 py-3 text-xs sm:text-sm text-amber-800 dark:text-amber-200 flex items-center gap-2.5"
      >
        <AlertTriangle class="h-4 w-4 shrink-0" />
        This browser or connection does not support WebAuthn Passkeys. Passkeys require a modern browser on <code class="font-mono">localhost</code> or an HTTPS domain.
      </div>
      <div
        v-else
        class="rounded-xl border border-emerald-200/80 dark:border-emerald-800/60 bg-emerald-50/70 dark:bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-800 dark:text-emerald-200 flex items-center gap-2"
      >
        <ShieldCheck class="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
        WebAuthn / FIDO2 passkeys are supported on this browser and device.
      </div>
    </div>

    <!-- Registered Passkeys List -->
    <div class="card overflow-hidden">
      <div class="px-6 py-4 border-b border-slate-200/80 dark:border-slate-800 flex items-center justify-between">
        <div>
          <h3 class="text-sm font-semibold text-slate-900 dark:text-white">
            Registered Passkey Devices ({{ passkeys.length }})
          </h3>
          <p class="text-xs text-slate-500 dark:text-slate-400">
            Signed in as <span class="font-medium text-slate-700 dark:text-slate-200">{{ auth.user?.email }}</span>
          </p>
        </div>
        <button type="button" class="btn-ghost text-xs" :disabled="loading" @click="fetchPasskeys">
          <RefreshCw class="h-3.5 w-3.5" :class="{ 'animate-spin': loading }" />
          Refresh
        </button>
      </div>

      <LoadingSpinner v-if="loading && passkeys.length === 0" label="Loading registered passkeys..." />

      <EmptyState
        v-else-if="!loading && passkeys.length === 0"
        :icon="KeyRound"
        title="No passkeys registered yet"
        description="Click 'Add a Passkey' to register Face ID, Touch ID, Windows Hello, or your Android biometric device."
      >
        <template #action>
          <button
            type="button"
            class="btn-primary"
            :disabled="!webauthnSupported"
            @click="openAddModal"
          >
            <Fingerprint class="h-4 w-4" />
            Add Your First Passkey
          </button>
        </template>
      </EmptyState>

      <ul v-else class="divide-y divide-slate-200/80 dark:divide-slate-800">
        <li
          v-for="pk in passkeys"
          :key="pk.id"
          class="px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:bg-slate-50/70 dark:hover:bg-slate-800/40 transition"
        >
          <div class="flex items-start gap-3.5 min-w-0">
            <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-slate-100 dark:bg-slate-800 text-indigo-600 dark:text-indigo-400">
              <Smartphone v-if="isMobileLabel(pk.device_name)" class="h-5 w-5" />
              <Laptop v-else class="h-5 w-5" />
            </div>
            <div class="min-w-0">
              <p class="text-sm font-semibold text-slate-900 dark:text-white truncate">
                {{ pk.device_name }}
              </p>
              <div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500 dark:text-slate-400 mt-1">
                <span>Added {{ formatDateTime(pk.created_at) }}</span>
                <span>·</span>
                <span class="font-mono">Sign count: {{ pk.sign_count }}</span>
                <span>·</span>
                <span class="font-mono text-[11px] text-slate-400" :title="pk.credential_id">
                  ID: {{ pk.credential_id.slice(0, 14) }}…
                </span>
              </div>
            </div>
          </div>

          <button
            type="button"
            class="btn-secondary text-xs text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-500/15 hover:border-rose-200 dark:hover:border-rose-800 shrink-0"
            @click="askRemove(pk)"
          >
            <Trash2 class="h-3.5 w-3.5" />
            Remove Device
          </button>
        </li>
      </ul>
    </div>

    <!-- Add Passkey Modal -->
    <ModalDialog
      v-model="showAddModal"
      title="Add a Passkey"
      subtitle="Label this device, then complete your browser's biometric or PIN prompt"
      size="sm"
    >
      <form id="add-passkey-form" class="space-y-4" @submit.prevent="registerPasskey">
        <div>
          <label class="form-label">Device Label *</label>
          <input
            v-model="deviceName"
            type="text"
            maxlength="120"
            placeholder="e.g., My iPhone, MacBook Touch ID, Office PC"
            class="input-field"
            required
          />
          <p class="text-[11px] text-slate-500 mt-1">
            Helps you identify and revoke devices later from Settings → Security.
          </p>
        </div>

        <div class="rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200/80 dark:border-slate-700/70 p-3.5 text-xs text-slate-600 dark:text-slate-300 flex items-start gap-2.5">
          <Fingerprint class="h-4 w-4 text-indigo-500 shrink-0 mt-0.5" />
          <p>
            After clicking <strong>Continue to Biometric Prompt</strong>, confirm using Face ID, Touch ID, Windows Hello, Android fingerprint, or a USB security key.
          </p>
        </div>

        <div
          v-if="addError"
          class="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 px-3.5 py-2.5 text-xs sm:text-sm text-rose-700 dark:text-rose-300"
        >
          {{ addError }}
        </div>
      </form>

      <template #footer>
        <button type="button" class="btn-secondary" :disabled="registering" @click="showAddModal = false">
          Cancel
        </button>
        <button type="submit" form="add-passkey-form" class="btn-primary" :disabled="registering || !deviceName.trim()">
          <Loader2 v-if="registering" class="h-4 w-4 animate-spin" />
          <Fingerprint v-else class="h-4 w-4" />
          {{ registering ? 'Waiting for Device...' : 'Continue to Biometric Prompt' }}
        </button>
      </template>
    </ModalDialog>

    <ConfirmModal
      v-model="showRemoveModal"
      title="Remove Passkey Device"
      :message="`Remove passkey '${removingPasskey?.device_name}'? You will no longer be able to sign in with this passkey until you re-register it.`"
      confirm-label="Remove Passkey"
      :loading="removing"
      @confirm="executeRemove"
    />
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { browserSupportsWebAuthn, startRegistration } from '@simplewebauthn/browser'
import {
  AlertTriangle,
  Fingerprint,
  KeyRound,
  Laptop,
  Loader2,
  Plus,
  RefreshCw,
  ShieldCheck,
  Smartphone,
  Trash2,
} from 'lucide-vue-next'
import api from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import { useToastStore } from '@/stores/toast'
import { extractErrorMessage, formatDateTime } from '@/utils/formatters'
import ConfirmModal from '@/components/common/ConfirmModal.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'

const auth = useAuthStore()
const toast = useToastStore()

const webauthnSupported = browserSupportsWebAuthn()
const passkeys = ref([])
const loading = ref(true)

const showAddModal = ref(false)
const deviceName = ref('')
const registering = ref(false)
const addError = ref('')

const showRemoveModal = ref(false)
const removingPasskey = ref(null)
const removing = ref(false)

function suggestDeviceName() {
  const ua = navigator.userAgent || ''
  if (/iPhone/i.test(ua)) return 'My iPhone (Face ID)'
  if (/iPad/i.test(ua)) return 'My iPad'
  if (/Android/i.test(ua)) return 'Android Device'
  if (/Macintosh|Mac OS X/i.test(ua)) return 'MacBook (Touch ID)'
  if (/Windows/i.test(ua)) return 'Office PC (Windows Hello)'
  if (/Linux/i.test(ua)) return 'Linux Workstation'
  return 'My Passkey Device'
}

function isMobileLabel(name) {
  return /iphone|ipad|android|phone|mobile|pixel|galaxy/i.test(name || '')
}

async function fetchPasskeys() {
  loading.value = true
  try {
    const { data } = await api.get('/api/auth/passkeys')
    passkeys.value = data
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Unable to load registered passkeys.'))
  } finally {
    loading.value = false
  }
}

function openAddModal() {
  deviceName.value = suggestDeviceName()
  addError.value = ''
  showAddModal.value = true
}

async function registerPasskey() {
  if (registering.value || !deviceName.value.trim()) return
  registering.value = true
  addError.value = ''

  try {
    const { data: optsData } = await api.post('/api/auth/passkeys/register/options')

    let attestation
    try {
      attestation = await startRegistration({ optionsJSON: optsData.options })
    } catch (err) {
      if (err?.name === 'InvalidStateError') {
        throw new Error('This device already has a passkey registered for your account.')
      }
      if (err?.name === 'NotAllowedError' || err?.name === 'AbortError') {
        throw new Error('Passkey registration was cancelled or timed out.')
      }
      throw new Error(err?.message || 'Browser passkey registration failed.')
    }

    const { data: created } = await api.post('/api/auth/passkeys/register/verify', {
      challenge_id: optsData.challenge_id,
      device_name: deviceName.value.trim(),
      credential: attestation,
    })

    showAddModal.value = false
    toast.success(`Passkey '${created.device_name}' registered successfully.`)
    await fetchPasskeys()
  } catch (err) {
    addError.value = extractErrorMessage(err, 'Failed to register passkey.')
  } finally {
    registering.value = false
  }
}

function askRemove(pk) {
  removingPasskey.value = pk
  showRemoveModal.value = true
}

async function executeRemove() {
  if (removing.value || !removingPasskey.value) return
  removing.value = true
  try {
    await api.delete(`/api/auth/passkeys/${removingPasskey.value.id}`)
    toast.success(`Removed passkey '${removingPasskey.value.device_name}'.`)
    showRemoveModal.value = false
    await fetchPasskeys()
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to remove passkey.'))
  } finally {
    removing.value = false
  }
}

onMounted(fetchPasskeys)
</script>
