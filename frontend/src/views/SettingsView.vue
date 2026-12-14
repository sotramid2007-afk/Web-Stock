<template>
  <div class="space-y-6">
    <!-- Header & Settings Tabs -->
    <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Settings
        </h1>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Manage passkey sign-in security{{ auth.isAdmin ? ' and workspace data controls.' : ' for your account.' }}
        </p>
      </div>

      <div class="inline-flex rounded-xl bg-slate-200/70 dark:bg-slate-800 p-1 text-sm font-semibold self-start sm:self-auto">
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-lg px-4 py-1.5 transition"
          :class="activeTab === 'security' ? 'bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-sm' : 'text-slate-600 dark:text-slate-400'"
          @click="activeTab = 'security'"
        >
          <Fingerprint class="h-4 w-4" />
          Security
        </button>
        <button
          v-if="auth.isAdmin"
          type="button"
          class="inline-flex items-center gap-2 rounded-lg px-4 py-1.5 transition"
          :class="activeTab === 'data' ? 'bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-sm' : 'text-slate-600 dark:text-slate-400'"
          @click="switchToDataTab"
        >
          <Database class="h-4 w-4" />
          Data Management
        </button>
      </div>
    </div>

    <!-- SECURITY & PREFERENCES TAB (Available to ALL logged-in users) -->
    <div v-if="activeTab === 'security'" class="space-y-6">
      <!-- Currency & KH (Riel) Exchange Rate Card -->
      <div class="card p-6 space-y-4">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div class="flex items-start gap-3">
            <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-amber-50 dark:bg-amber-500/15 text-amber-600 dark:text-amber-400">
              <Coins class="h-5 w-5" />
            </div>
            <div>
              <h2 class="text-base font-semibold text-slate-900 dark:text-white">
                Currency &amp; KH (Riel) Exchange Rate
              </h2>
              <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Choose whether prices display in Both (USD + ៛), USD only, or KH Riel only, and adjust your shop's USD → KHR rate anytime.
              </p>
            </div>
          </div>
          <span class="rounded-lg bg-slate-100 dark:bg-slate-800 px-3 py-1.5 text-xs font-mono font-semibold text-slate-700 dark:text-slate-200 self-start sm:self-auto">
            $1.00 = {{ formatKhr(1) }}
          </span>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-2 gap-4 pt-1">
          <div>
            <label class="form-label">Display Currency Mode</label>
            <div class="grid grid-cols-3 rounded-xl bg-slate-100 dark:bg-slate-800 p-1 text-xs font-semibold">
              <button
                type="button"
                class="rounded-lg py-2 transition"
                :class="currencyState.mode === 'both' ? 'bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-300 shadow-sm' : 'text-slate-500'"
                @click="setCurrencyMode('both')"
              >
                Both ($ + ៛)
              </button>
              <button
                type="button"
                class="rounded-lg py-2 transition"
                :class="currencyState.mode === 'usd' ? 'bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-300 shadow-sm' : 'text-slate-500'"
                @click="setCurrencyMode('usd')"
              >
                USD ($)
              </button>
              <button
                type="button"
                class="rounded-lg py-2 transition"
                :class="currencyState.mode === 'khr' ? 'bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-300 shadow-sm' : 'text-slate-500'"
                @click="setCurrencyMode('khr')"
              >
                KHR (៛)
              </button>
            </div>
          </div>

          <div>
            <label class="form-label">USD to KHR Exchange Rate</label>
            <div class="flex items-center gap-2">
              <input
                v-model.number="settingsRateInput"
                type="number"
                min="100"
                max="100000"
                step="10"
                class="input-field font-mono text-sm flex-1"
                @keydown.enter.prevent="saveSettingsRate"
              />
              <button type="button" class="btn-primary text-xs shrink-0" @click="saveSettingsRate">
                Save Rate
              </button>
            </div>
            <div class="mt-2 flex flex-wrap gap-1.5">
              <button
                v-for="preset in KHR_RATE_PRESETS"
                :key="preset"
                type="button"
                class="rounded-md px-2.5 py-1 text-xs font-mono font-semibold border transition"
                :class="
                  currencyState.rate === preset
                    ? 'border-indigo-500 bg-indigo-50 text-indigo-700 dark:bg-indigo-500/20 dark:text-indigo-300'
                    : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                "
                @click="pickSettingsPreset(preset)"
              >
                {{ formatNumber(preset) }} ៛
              </button>
            </div>
          </div>
        </div>
      </div>

      <PasskeySecurityPanel />
    </div>

    <!-- DATA MANAGEMENT TAB (Admin Only) -->
    <template v-else-if="activeTab === 'data' && auth.isAdmin">
      <div class="flex justify-end">
        <button type="button" class="btn-secondary text-xs" :disabled="loading" @click="fetchSummary">
          <RefreshCw class="h-4 w-4" :class="{ 'animate-spin': loading }" />
          Refresh Counts
        </button>
      </div>

      <LoadingSpinner v-if="loading && !summary" label="Inspecting workspace database..." />

      <template v-else-if="summary">
        <!-- Ready for Real Data Banner -->
        <div
          v-if="summary.is_empty"
          class="rounded-2xl border border-emerald-200 dark:border-emerald-800/70 bg-emerald-50/80 dark:bg-emerald-500/10 p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
        >
          <div class="flex items-start gap-3.5">
            <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-100 dark:bg-emerald-500/20 text-emerald-700 dark:text-emerald-300">
              <CheckCircle2 class="h-5 w-5" />
            </div>
            <div>
              <h2 class="text-sm font-bold text-emerald-900 dark:text-emerald-200">
                Clean Slate — Ready for Real Inventory Data
              </h2>
              <p class="text-xs sm:text-sm text-emerald-800/90 dark:text-emerald-300/80 mt-0.5">
                All sample items, stock movements, categories, and suppliers have been cleared with IDs reset to 1. Start by importing a spreadsheet or creating your first categories and suppliers.
              </p>
            </div>
          </div>
          <div class="flex flex-wrap items-center gap-2 shrink-0">
            <button type="button" class="btn-emerald text-xs" @click="showBulkImport = true">
              <FileSpreadsheet class="h-4 w-4" />
              Bulk Import CSV / Excel
            </button>
            <RouterLink to="/categories" class="btn-secondary text-xs">
              Add Categories
            </RouterLink>
            <RouterLink to="/suppliers" class="btn-secondary text-xs">
              Add Suppliers
            </RouterLink>
          </div>
        </div>

        <!-- Live Database Record Counts -->
        <div class="card p-6 space-y-4">
          <div class="flex items-center gap-2.5">
            <Database class="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
            <div>
              <h2 class="text-base font-semibold text-slate-900 dark:text-white">
                Current Database Snapshot
              </h2>
              <p class="text-xs text-slate-500 dark:text-slate-400">
                Live record counts across inventory tables and user accounts
              </p>
            </div>
          </div>

          <div class="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-5 gap-3">
            <div class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 p-3.5">
              <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Active SKUs</p>
              <p class="mt-1.5 text-2xl font-bold font-mono text-slate-900 dark:text-white">
                {{ formatNumber(summary.items_count) }}
              </p>
            </div>
            <div class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 p-3.5">
              <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Archived SKUs</p>
              <p class="mt-1.5 text-2xl font-bold font-mono text-slate-600 dark:text-slate-300">
                {{ formatNumber(summary.archived_items_count || 0) }}
              </p>
            </div>
            <div class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 p-3.5">
              <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Movements</p>
              <p class="mt-1.5 text-2xl font-bold font-mono text-slate-900 dark:text-white">
                {{ formatNumber(summary.movements_count) }}
              </p>
            </div>
            <div class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 p-3.5">
              <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Sales Orders</p>
              <p class="mt-1.5 text-2xl font-bold font-mono text-indigo-600 dark:text-indigo-400">
                {{ formatNumber(summary.sales_count || 0) }}
              </p>
              <p class="text-[10px] text-slate-400 mt-0.5">{{ formatNumber(summary.sale_items_count || 0) }} line item(s)</p>
            </div>
            <div class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 p-3.5">
              <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Customers</p>
              <p class="mt-1.5 text-2xl font-bold font-mono text-slate-900 dark:text-white">
                {{ formatNumber(summary.customers_count || 0) }}
              </p>
            </div>
            <div class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 p-3.5">
              <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Categories</p>
              <p class="mt-1.5 text-2xl font-bold font-mono text-slate-900 dark:text-white">
                {{ formatNumber(summary.categories_count) }}
              </p>
            </div>
            <div class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 p-3.5">
              <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Suppliers</p>
              <p class="mt-1.5 text-2xl font-bold font-mono text-slate-900 dark:text-white">
                {{ formatNumber(summary.suppliers_count) }}
              </p>
            </div>
            <div class="rounded-xl border border-emerald-200/80 dark:border-emerald-800/60 bg-emerald-50/60 dark:bg-emerald-500/10 p-3.5">
              <div class="flex items-center justify-between gap-1">
                <p class="text-[11px] font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-300">Admins</p>
                <ShieldCheck class="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
              </div>
              <p class="mt-1.5 text-2xl font-bold font-mono text-emerald-700 dark:text-emerald-300">
                {{ formatNumber(summary.admin_users_count) }}
              </p>
              <p class="text-[10px] text-emerald-700/80 dark:text-emerald-400 mt-0.5">Always preserved</p>
            </div>
            <div class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 p-3.5">
              <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Staff Users</p>
              <p class="mt-1.5 text-2xl font-bold font-mono text-slate-900 dark:text-white">
                {{ formatNumber(summary.staff_users_count) }}
              </p>
            </div>
          </div>
        </div>

        <!-- Full Backup & Restore Card (Admin Only) -->
        <div class="card p-6 space-y-4">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div class="flex items-start gap-3">
              <div class="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-50 dark:bg-indigo-500/15 text-indigo-600 dark:text-indigo-400">
                <HardDriveDownload class="h-5 w-5" />
              </div>
              <div>
                <h2 class="text-base font-semibold text-slate-900 dark:text-white">
                  Full Backup &amp; Restore
                </h2>
                <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Export a complete snapshot of all categories, suppliers, active &amp; archived items, customers, sales, sale items, and stock movements in JSON or multi-table CSV format (passwords and passkeys are excluded).
                </p>
              </div>
            </div>
          </div>

          <div class="flex flex-wrap items-center gap-2.5 pt-1">
            <button
              type="button"
              class="btn-primary text-xs"
              :disabled="downloadingJson"
              @click="handleDownloadBackupJson"
            >
              <Loader2 v-if="downloadingJson" class="h-4 w-4 animate-spin" />
              <Download v-else class="h-4 w-4" />
              Download Full Backup (JSON)
            </button>

            <button
              type="button"
              class="btn-secondary text-xs"
              :disabled="downloadingCsv"
              @click="handleDownloadBackupCsv"
            >
              <Loader2 v-if="downloadingCsv" class="h-4 w-4 animate-spin" />
              <FileArchive v-else class="h-4 w-4" />
              Download Full Backup (CSV)
            </button>

            <label class="btn-secondary text-xs cursor-pointer">
              <Upload class="h-4 w-4" />
              Restore from JSON Backup
              <input
                type="file"
                accept=".json"
                class="hidden"
                :disabled="restoring"
                @change="onRestoreFileSelected"
              />
            </label>
          </div>
        </div>

        <!-- Danger Zone: Clear Beta / Sample Data -->
        <div class="card border-rose-200/90 dark:border-rose-900/70 overflow-hidden">
          <div class="px-6 py-4 bg-rose-50/70 dark:bg-rose-950/30 border-b border-rose-200/80 dark:border-rose-900/60 flex items-center gap-2.5">
            <AlertTriangle class="h-5 w-5 text-rose-600 dark:text-rose-400 shrink-0" />
            <div>
              <h2 class="text-base font-semibold text-rose-900 dark:text-rose-200">
                Data Management — Switch to Real Production Data
              </h2>
              <p class="text-xs text-rose-700/90 dark:text-rose-300/80">
                Irreversible wipe of sample/beta inventory tables with clean auto-increment ID reset
              </p>
            </div>
          </div>

          <div class="p-6 space-y-5">
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
              <div class="rounded-xl border border-rose-200/70 dark:border-rose-900/50 bg-rose-50/40 dark:bg-rose-950/20 p-4 space-y-2">
                <p class="text-xs font-bold uppercase tracking-wider text-rose-700 dark:text-rose-400">
                  Will Be Permanently Deleted
                </p>
                <ul class="space-y-1.5 text-xs sm:text-sm text-slate-700 dark:text-slate-300">
                  <li class="flex items-center gap-2">
                    <Trash2 class="h-3.5 w-3.5 text-rose-500 shrink-0" />
                    All <strong>{{ formatNumber(summary.items_count) }}</strong> stock items &amp; uploaded images
                  </li>
                  <li class="flex items-center gap-2">
                    <Trash2 class="h-3.5 w-3.5 text-rose-500 shrink-0" />
                    All <strong>{{ formatNumber(summary.movements_count) }}</strong> stock movement audit logs
                  </li>
                  <li class="flex items-center gap-2">
                    <Trash2 class="h-3.5 w-3.5 text-rose-500 shrink-0" />
                    All <strong>{{ formatNumber(summary.sales_count || 0) }}</strong> sales orders, <strong>{{ formatNumber(summary.sale_items_count || 0) }}</strong> sale items &amp; <strong>{{ formatNumber(summary.customers_count || 0) }}</strong> customers
                  </li>
                  <li class="flex items-center gap-2">
                    <Trash2 class="h-3.5 w-3.5 text-rose-500 shrink-0" />
                    All <strong>{{ formatNumber(summary.categories_count) }}</strong> product categories
                  </li>
                  <li class="flex items-center gap-2">
                    <Trash2 class="h-3.5 w-3.5 text-rose-500 shrink-0" />
                    All <strong>{{ formatNumber(summary.suppliers_count) }}</strong> supplier records
                  </li>
                </ul>
              </div>

              <div class="rounded-xl border border-emerald-200/70 dark:border-emerald-900/50 bg-emerald-50/40 dark:bg-emerald-950/20 p-4 space-y-2">
                <p class="text-xs font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                  Kept Intact &amp; Reset Cleanly
                </p>
                <ul class="space-y-1.5 text-xs sm:text-sm text-slate-700 dark:text-slate-300">
                  <li class="flex items-center gap-2">
                    <ShieldCheck class="h-3.5 w-3.5 text-emerald-500 shrink-0" />
                    All <strong>{{ formatNumber(summary.admin_users_count) }}</strong> Admin accounts &amp; their passkeys stay active
                  </li>
                  <li class="flex items-center gap-2">
                    <CheckCircle2 class="h-3.5 w-3.5 text-emerald-500 shrink-0" />
                    Auto-increment IDs reset cleanly to <code class="font-mono text-xs">1</code>
                  </li>
                  <li class="flex items-center gap-2">
                    <CheckCircle2 class="h-3.5 w-3.5 text-emerald-500 shrink-0" />
                    Empty states ready for manual entry or Bulk CSV/Excel Import
                  </li>
                </ul>
              </div>
            </div>

            <label class="flex items-start gap-3 rounded-xl border border-slate-200 dark:border-slate-800 p-3.5 cursor-pointer select-none">
              <input
                v-model="removeStaffUsers"
                type="checkbox"
                class="mt-0.5 h-4 w-4 rounded border-slate-300 text-rose-600 focus:ring-rose-500"
              />
              <div class="text-xs sm:text-sm">
                <p class="font-semibold text-slate-900 dark:text-slate-100">
                  Also remove non-admin Staff user accounts ({{ summary.staff_users_count }})
                </p>
                <p class="text-slate-500 dark:text-slate-400">
                  Optional: check this if you also want to remove sample staff logins before adding your real team. Admin accounts are never deleted.
                </p>
              </div>
            </label>

            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-2 border-t border-slate-200/80 dark:border-slate-800">
              <p class="text-xs text-slate-500 dark:text-slate-400">
                Tip: Export a backup CSV or PDF from the Stock Catalog before clearing if you want an archive copy.
              </p>
              <button
                type="button"
                class="btn-danger shrink-0"
                :disabled="summary.is_empty && !(removeStaffUsers && summary.staff_users_count > 0)"
                @click="openClearModal"
              >
                <Trash2 class="h-4 w-4" />
                Clear Beta / Sample Data
              </button>
            </div>
          </div>
        </div>

        <!-- Optional Testing Seed Reference -->
        <div class="card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div class="space-y-1">
            <h3 class="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
              <Terminal class="h-4 w-4 text-slate-400" />
              Optional Developer Seed Script (Testing Only)
            </h3>
            <p class="text-xs text-slate-500 dark:text-slate-400">
              No sample items are hardcoded in the frontend or database migrations. To load test data in a staging environment, run the optional CLI seed script:
            </p>
            <code class="inline-block mt-1 rounded-lg bg-slate-100 dark:bg-slate-800 px-3 py-1.5 text-xs font-mono text-slate-800 dark:text-slate-200">
              python seed.py --reset
            </code>
          </div>
          <button type="button" class="btn-secondary shrink-0 text-xs" @click="showBulkImport = true">
            <FileSpreadsheet class="h-4 w-4" />
            Import Real Inventory (CSV / Excel)
          </button>
        </div>
      </template>
    </template>

    <!-- Strict 'CLEAR' Confirmation Modal -->
    <ModalDialog
      v-model="showClearModal"
      title="Confirm: Clear Beta / Sample Data"
      subtitle="This permanently deletes all inventory items, stock movements, categories, and suppliers."
      size="sm"
    >
      <div class="space-y-4">
        <div class="rounded-xl border border-rose-200 dark:border-rose-800/70 bg-rose-50 dark:bg-rose-500/10 p-3.5 text-xs sm:text-sm text-rose-800 dark:text-rose-200 leading-relaxed">
          All inventory records will be wiped and auto-increment IDs will reset to <strong>1</strong>. Your Admin user account will remain intact.
        </div>

        <div>
          <label class="form-label">
            Type <span class="font-mono text-rose-600 dark:text-rose-400">CLEAR</span> to confirm *
          </label>
          <input
            v-model="confirmText"
            type="text"
            autocomplete="off"
            placeholder="Type CLEAR in uppercase"
            class="input-field font-mono"
            :class="{ 'input-error': confirmText.length > 0 && confirmText !== 'CLEAR' }"
            @keydown.enter.prevent="canConfirmClear && executeClearData()"
          />
          <p class="text-[11px] text-slate-500 mt-1">
            Exact uppercase match required to prevent accidental deletion.
          </p>
        </div>

        <div
          v-if="clearError"
          class="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 px-3 py-2 text-xs text-rose-700 dark:text-rose-300"
        >
          {{ clearError }}
        </div>
      </div>

      <template #footer>
        <button type="button" class="btn-secondary" :disabled="clearing" @click="showClearModal = false">
          Cancel
        </button>
        <button
          type="button"
          class="btn-danger"
          :disabled="!canConfirmClear || clearing"
          @click="executeClearData"
        >
          <Loader2 v-if="clearing" class="h-4 w-4 animate-spin" />
          Permanently Clear Data
        </button>
      </template>
    </ModalDialog>

    <BulkImportModal v-model="showBulkImport" @imported="onRealDataImported" />

    <ConfirmModal
      v-model="showRestoreModal"
      title="Restore Inventory from JSON Backup"
      :message="`Restore inventory tables from '${pendingRestoreFile?.name}'? This replaces current categories, suppliers, items, and stock movements with the backup snapshot while preserving all Admin accounts and passkeys.`"
      confirm-label="Restore Backup"
      :loading="restoring"
      @confirm="executeRestoreJson"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import {
  AlertTriangle,
  CheckCircle2,
  Coins,
  Database,
  Download,
  FileArchive,
  FileSpreadsheet,
  Fingerprint,
  HardDriveDownload,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Terminal,
  Trash2,
  Upload,
} from 'lucide-vue-next'
import api, { downloadFile } from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import {
  currencyState,
  KHR_RATE_PRESETS,
  setCurrencyMode,
  setKhrRate,
} from '@/stores/currency'
import { useInventoryStore } from '@/stores/inventory'
import { useToastStore } from '@/stores/toast'
import { extractErrorMessage, formatKhr, formatNumber } from '@/utils/formatters'
import ConfirmModal from '@/components/common/ConfirmModal.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'
import BulkImportModal from '@/components/modals/BulkImportModal.vue'
import PasskeySecurityPanel from '@/components/settings/PasskeySecurityPanel.vue'

const auth = useAuthStore()
const inventory = useInventoryStore()
const toast = useToastStore()

const activeTab = ref('security')
const settingsRateInput = ref(currencyState.rate)
const loading = ref(false)

function saveSettingsRate() {
  if (setKhrRate(settingsRateInput.value)) {
    toast.success(`Saved exchange rate: $1.00 = ${formatNumber(currencyState.rate)} ៛`)
  } else {
    toast.error('Please enter a valid KHR rate (100 – 100,000).')
    settingsRateInput.value = currencyState.rate
  }
}

function pickSettingsPreset(preset) {
  settingsRateInput.value = preset
  setKhrRate(preset)
  toast.success(`Exchange rate updated to ${formatNumber(preset)} ៛ / USD`)
}
const summary = ref(null)
const removeStaffUsers = ref(false)

const downloadingJson = ref(false)
const downloadingCsv = ref(false)
const showRestoreModal = ref(false)
const pendingRestoreFile = ref(null)
const restoring = ref(false)

const showClearModal = ref(false)
const confirmText = ref('')
const clearing = ref(false)
const clearError = ref('')

const showBulkImport = ref(false)

const canConfirmClear = computed(() => confirmText.value === 'CLEAR')

async function fetchSummary() {
  if (!auth.isAdmin) return
  loading.value = true
  try {
    const { data } = await api.get('/api/settings/data-summary')
    summary.value = data
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load data summary.'))
  } finally {
    loading.value = false
  }
}

function switchToDataTab() {
  activeTab.value = 'data'
  if (!summary.value) {
    fetchSummary()
  }
}

function openClearModal() {
  confirmText.value = ''
  clearError.value = ''
  showClearModal.value = true
}

async function executeClearData() {
  if (clearing.value || !canConfirmClear.value) return
  clearing.value = true
  clearError.value = ''
  try {
    const { data } = await api.post('/api/settings/clear-data', {
      confirmation: confirmText.value,
      remove_staff_users: removeStaffUsers.value,
    })
    showClearModal.value = false
    removeStaffUsers.value = false
    toast.success(
      `Cleared ${data.deleted_items} items, ${data.deleted_sales} sales, ${data.deleted_customers} customers, ${data.deleted_movements} movements, ${data.deleted_categories} categories, and ${data.deleted_suppliers} suppliers.`
    )
    await Promise.all([fetchSummary(), inventory.bootstrapLookups()])
  } catch (err) {
    clearError.value = extractErrorMessage(err, 'Failed to clear sample data.')
  } finally {
    clearing.value = false
  }
}

async function onRealDataImported() {
  await Promise.all([fetchSummary(), inventory.bootstrapLookups()])
}

async function handleDownloadBackupJson() {
  if (downloadingJson.value) return
  downloadingJson.value = true
  try {
    const stamp = new Date().toISOString().slice(0, 10)
    await downloadFile(
      '/api/settings/backup/json',
      {},
      `doudi-backup-${stamp}.json`,
      'application/json'
    )
    toast.success('Full JSON backup downloaded.')
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to download JSON backup.'))
  } finally {
    downloadingJson.value = false
  }
}

async function handleDownloadBackupCsv() {
  if (downloadingCsv.value) return
  downloadingCsv.value = true
  try {
    const stamp = new Date().toISOString().slice(0, 10)
    await downloadFile(
      '/api/settings/backup/csv',
      {},
      `doudi-backup-csv-${stamp}.zip`,
      'application/zip'
    )
    toast.success('Full CSV backup archive (.zip) downloaded.')
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to download CSV backup archive.'))
  } finally {
    downloadingCsv.value = false
  }
}

function onRestoreFileSelected(event) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  pendingRestoreFile.value = file
  showRestoreModal.value = true
}

async function executeRestoreJson() {
  if (restoring.value || !pendingRestoreFile.value) return
  restoring.value = true
  try {
    const fd = new FormData()
    fd.append('file', pendingRestoreFile.value)
    const { data } = await api.post('/api/settings/restore/json', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    showRestoreModal.value = false
    pendingRestoreFile.value = null
    toast.success(
      `Restored ${data.restored_items} items, ${data.restored_sales} sales, ${data.restored_customers} customers, ${data.restored_movements} movements, ${data.restored_categories} categories, and ${data.restored_suppliers} suppliers.`
    )
    await Promise.all([fetchSummary(), inventory.bootstrapLookups()])
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to restore JSON backup.'))
  } finally {
    restoring.value = false
  }
}

onMounted(() => {
  if (auth.isAdmin) {
    fetchSummary()
  }
})
</script>
