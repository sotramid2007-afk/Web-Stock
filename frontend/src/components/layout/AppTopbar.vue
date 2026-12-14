<template>
  <header class="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-slate-200/80 dark:border-slate-800 bg-white/85 dark:bg-slate-900/85 backdrop-blur-md px-4 sm:px-6 shrink-0">
    <!-- Mobile Sidebar Trigger -->
    <button
      type="button"
      class="lg:hidden rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
      aria-label="Open navigation menu"
      @click="emit('open-mobile')"
    >
      <Menu class="h-5 w-5" />
    </button>

    <!-- Global Quick Search -->
    <div ref="searchContainer" class="relative flex-1 min-w-0 max-w-md">
      <Search class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
      <input
        v-model="query"
        type="text"
        placeholder="Search SKU, item name, supplier..."
        class="w-full rounded-xl border border-slate-200 dark:border-slate-700/80 bg-slate-50 dark:bg-slate-800/80 pl-9 pr-8 py-2 text-sm text-slate-900 dark:text-slate-100 placeholder-slate-400 focus:bg-white dark:focus:bg-slate-800 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none transition"
        @focus="dropdownOpen = results.length > 0"
        @keydown.enter.prevent="goToCatalogSearch"
        @keydown.esc="dropdownOpen = false"
      />
      <button
        v-if="query"
        type="button"
        class="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
        @click="clearSearch"
      >
        <X class="h-3.5 w-3.5" />
      </button>

      <!-- Live Quick Results Dropdown -->
      <div
        v-if="dropdownOpen && (results.length > 0 || searching)"
        class="absolute left-0 right-0 mt-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-xl overflow-hidden z-50"
      >
        <div v-if="searching" class="px-4 py-3 text-xs text-slate-500 flex items-center gap-2">
          <Loader2 class="h-3.5 w-3.5 animate-spin text-indigo-500" />
          Searching inventory...
        </div>
        <ul v-else class="divide-y divide-slate-100 dark:divide-slate-800 max-h-72 overflow-y-auto">
          <li v-for="item in results" :key="item.id">
            <button
              type="button"
              class="flex w-full items-center gap-3 px-3.5 py-2.5 text-left hover:bg-slate-50 dark:hover:bg-slate-800/70 transition"
              @click="selectItem(item)"
            >
              <img
                v-if="item.image_url"
                :src="resolveImageUrl(item.image_url)"
                :alt="item.name"
                class="h-9 w-9 rounded-lg object-cover shrink-0 bg-slate-100 dark:bg-slate-800"
              />
              <div class="min-w-0 flex-1">
                <p class="text-sm font-medium text-slate-900 dark:text-slate-100 truncate">{{ item.name }}</p>
                <p class="text-xs font-mono text-slate-500 dark:text-slate-400">{{ item.sku }} · {{ item.quantity }} {{ item.unit }}</p>
              </div>
              <StatusBadge :status="item.stock_status" />
            </button>
          </li>
        </ul>
        <button
          type="button"
          class="w-full px-3.5 py-2 text-xs font-medium text-indigo-600 dark:text-indigo-400 bg-slate-50 dark:bg-slate-800/60 hover:bg-slate-100 dark:hover:bg-slate-800 text-left border-t border-slate-100 dark:border-slate-800"
          @click="goToCatalogSearch"
        >
          View all results for "{{ query }}" in Stock Catalog →
        </button>
      </div>
    </div>

    <div class="ml-auto flex items-center gap-1.5 sm:gap-2">
      <!-- Low Stock Bell -->
      <RouterLink
        to="/alerts"
        class="relative rounded-xl p-2 text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-slate-900 dark:hover:text-slate-100 transition"
        title="Low-Stock Alerts"
      >
        <Bell class="h-5 w-5" />
        <span
          v-if="inventory.alertCount > 0"
          class="absolute -top-0.5 -right-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white ring-2 ring-white dark:ring-slate-900"
        >
          {{ inventory.alertCount }}
        </span>
      </RouterLink>

      <!-- Currency & KH Riel Rate Switcher -->
      <div ref="currencyContainer" class="relative">
        <button
          type="button"
          class="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 dark:border-slate-700/80 bg-slate-50 dark:bg-slate-800/80 px-2.5 py-1.5 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          title="Switch USD / KH (Riel) & edit exchange rate"
          @click="toggleCurrencyMenu"
        >
          <Coins class="h-3.5 w-3.5 text-amber-500 shrink-0" />
          <span>{{ currencyLabel }}</span>
          <span class="hidden md:inline text-[11px] font-mono text-slate-400">
            {{ formatNumber(currencyState.rate) }}៛
          </span>
        </button>

        <div
          v-if="currencyMenuOpen"
          class="absolute right-0 mt-2 w-72 rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 shadow-xl p-4 space-y-3.5 z-50"
        >
          <div class="flex items-center justify-between">
            <div>
              <p class="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-200">
                Currency &amp; KH (Riel)
              </p>
              <p class="text-[11px] text-slate-500 dark:text-slate-400">
                Change display currency &amp; rate anytime
              </p>
            </div>
            <button
              type="button"
              class="rounded-lg p-1 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              @click="currencyMenuOpen = false"
            >
              <X class="h-4 w-4" />
            </button>
          </div>

          <div>
            <label class="form-label">Display Mode</label>
            <div class="grid grid-cols-3 rounded-lg bg-slate-100 dark:bg-slate-800 p-0.5 text-xs font-semibold">
              <button
                type="button"
                class="rounded-md py-1.5 transition"
                :class="currencyState.mode === 'both' ? 'bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-300 shadow-sm' : 'text-slate-500'"
                @click="setCurrencyMode('both')"
              >
                Both ($+៛)
              </button>
              <button
                type="button"
                class="rounded-md py-1.5 transition"
                :class="currencyState.mode === 'usd' ? 'bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-300 shadow-sm' : 'text-slate-500'"
                @click="setCurrencyMode('usd')"
              >
                USD ($)
              </button>
              <button
                type="button"
                class="rounded-md py-1.5 transition"
                :class="currencyState.mode === 'khr' ? 'bg-white dark:bg-slate-700 text-indigo-600 dark:text-indigo-300 shadow-sm' : 'text-slate-500'"
                @click="setCurrencyMode('khr')"
              >
                KHR (៛)
              </button>
            </div>
          </div>

          <div>
            <label class="form-label">Exchange Rate (1 USD = ? KHR)</label>
            <div class="flex items-center gap-2">
              <input
                v-model.number="rateInput"
                type="number"
                min="100"
                max="100000"
                step="10"
                class="input-field font-mono text-xs flex-1"
                @keydown.enter.prevent="applyRate"
              />
              <button
                type="button"
                class="btn-primary px-3 py-2 text-xs shrink-0"
                @click="applyRate"
              >
                Apply
              </button>
            </div>
            <div class="mt-2 flex flex-wrap gap-1.5">
              <button
                v-for="preset in KHR_RATE_PRESETS"
                :key="preset"
                type="button"
                class="rounded-md px-2 py-0.5 text-[11px] font-mono font-semibold border transition"
                :class="
                  currencyState.rate === preset
                    ? 'border-indigo-500 bg-indigo-50 text-indigo-700 dark:bg-indigo-500/20 dark:text-indigo-300'
                    : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
                "
                @click="selectPresetRate(preset)"
              >
                {{ formatNumber(preset) }}៛
              </button>
            </div>
          </div>

          <div class="rounded-lg bg-slate-50 dark:bg-slate-800/70 px-3 py-2 text-[11px] text-slate-600 dark:text-slate-300 flex items-center justify-between font-mono">
            <span>$1.00 = {{ formatKhr(1) }}</span>
            <span>$10.00 = {{ formatKhr(10) }}</span>
          </div>
        </div>
      </div>

      <!-- Light / Dark Mode Toggle -->
      <button
        type="button"
        class="rounded-xl p-2 text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 hover:text-slate-900 dark:hover:text-slate-100 transition"
        :title="theme.isDark ? 'Switch to light mode' : 'Switch to dark mode'"
        @click="theme.toggle()"
      >
        <Sun v-if="theme.isDark" class="h-5 w-5 text-amber-400" />
        <Moon v-else class="h-5 w-5" />
      </button>

      <!-- Role Pill -->
      <div class="hidden sm:flex items-center pl-2 ml-1 border-l border-slate-200 dark:border-slate-800">
        <StatusBadge :status="auth.user?.role || 'staff'" />
      </div>

      <!-- Logout -->
      <button
        type="button"
        class="btn-ghost px-2.5 py-2 text-xs sm:text-sm"
        title="Sign out"
        @click="handleLogout"
      >
        <LogOut class="h-4 w-4" />
        <span class="hidden md:inline">Sign Out</span>
      </button>
    </div>
  </header>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Bell, Coins, Loader2, LogOut, Menu, Moon, Search, Sun, X } from 'lucide-vue-next'
import api from '@/services/api'
import { useAuthStore } from '@/stores/auth'
import {
  currencyState,
  KHR_RATE_PRESETS,
  setCurrencyMode,
  setKhrRate,
} from '@/stores/currency'
import { useInventoryStore } from '@/stores/inventory'
import { useThemeStore } from '@/stores/theme'
import { useToastStore } from '@/stores/toast'
import { formatKhr, formatNumber, resolveImageUrl } from '@/utils/formatters'
import StatusBadge from '@/components/common/StatusBadge.vue'

const emit = defineEmits(['open-mobile'])

const router = useRouter()
const auth = useAuthStore()
const theme = useThemeStore()
const inventory = useInventoryStore()
const toast = useToastStore()

const query = ref('')
const results = ref([])
const searching = ref(false)
const dropdownOpen = ref(false)
const searchContainer = ref(null)
const currencyMenuOpen = ref(false)
const currencyContainer = ref(null)
const rateInput = ref(currencyState.rate)

const currencyLabel = computed(() => {
  if (currencyState.mode === 'usd') return 'USD ($)'
  if (currencyState.mode === 'khr') return 'KHR (៛)'
  return '$ + ៛'
})

function toggleCurrencyMenu() {
  rateInput.value = currencyState.rate
  currencyMenuOpen.value = !currencyMenuOpen.value
}

function applyRate() {
  if (setKhrRate(rateInput.value)) {
    toast.success(`Exchange rate updated: $1.00 = ${formatNumber(currencyState.rate)} ៛`)
  } else {
    toast.error('Please enter a valid KHR rate (100 – 100,000).')
    rateInput.value = currencyState.rate
  }
}

function selectPresetRate(preset) {
  rateInput.value = preset
  setKhrRate(preset)
  toast.success(`Exchange rate set to ${formatNumber(preset)} ៛ / USD`)
}

let debounceTimer = null

watch(query, (val) => {
  clearTimeout(debounceTimer)
  const trimmed = val.trim()
  if (!trimmed) {
    results.value = []
    dropdownOpen.value = false
    return
  }
  debounceTimer = setTimeout(async () => {
    searching.value = true
    dropdownOpen.value = true
    try {
      const { data } = await api.get('/api/items', { params: { search: trimmed, page_size: 6 } })
      results.value = data.items
    } catch {
      results.value = []
    } finally {
      searching.value = false
    }
  }, 220)
})

function clearSearch() {
  query.value = ''
  results.value = []
  dropdownOpen.value = false
}

function goToCatalogSearch() {
  const q = query.value.trim()
  dropdownOpen.value = false
  router.push({ name: 'items', query: q ? { search: q } : {} })
}

function selectItem(item) {
  dropdownOpen.value = false
  router.push({ name: 'items', query: { search: item.sku } })
}

function handleLogout() {
  auth.logout()
  toast.info('You have been signed out.')
  router.push({ name: 'login' })
}

function handleClickOutside(e) {
  if (searchContainer.value && !searchContainer.value.contains(e.target)) {
    dropdownOpen.value = false
  }
  if (currencyContainer.value && !currencyContainer.value.contains(e.target)) {
    currencyMenuOpen.value = false
  }
}

onMounted(() => document.addEventListener('click', handleClickOutside))
onBeforeUnmount(() => document.removeEventListener('click', handleClickOutside))
</script>
