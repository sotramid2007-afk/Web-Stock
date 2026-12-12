<template>
  <div class="min-h-screen grid lg:grid-cols-2 bg-slate-50 dark:bg-slate-950">
    <!-- Brand Showcase Panel -->
    <div class="hidden lg:flex flex-col justify-between p-12 bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 text-white relative overflow-hidden">
      <div class="absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(99,102,241,0.28),transparent_50%),radial-gradient(circle_at_bottom_left,rgba(16,185,129,0.16),transparent_45%)]" />

      <div class="relative z-10 flex items-center gap-3">
        <div class="flex h-11 w-11 items-center justify-center rounded-2xl bg-indigo-500/20 ring-1 ring-indigo-400/40 backdrop-blur">
          <Zap class="h-6 w-6 text-indigo-300" />
        </div>
        <div>
          <span class="text-xl font-bold tracking-tight">VoltStock</span>
          <p class="text-xs text-indigo-200/80">Electronics Retail Inventory OS</p>
        </div>
      </div>

      <div class="relative z-10 max-w-md space-y-6">
        <h1 class="text-4xl font-bold tracking-tight leading-tight">
          Real-time inventory control with zero blind spots.
        </h1>
        <p class="text-slate-300 leading-relaxed">
          Track SKUs, automate low-stock reorder alerts, audit every stock movement, and monitor live inventory valuation across categories and suppliers.
        </p>

        <div class="grid grid-cols-2 gap-4 pt-4">
          <div class="rounded-2xl bg-white/5 border border-white/10 p-4 backdrop-blur-sm">
            <ShieldCheck class="h-5 w-5 text-emerald-400 mb-2" />
            <p class="text-sm font-semibold">JWT Role-Based Access</p>
            <p class="text-xs text-slate-400 mt-1">Granular Admin and Staff permissions enforced end-to-end.</p>
          </div>
          <div class="rounded-2xl bg-white/5 border border-white/10 p-4 backdrop-blur-sm">
            <Activity class="h-5 w-5 text-indigo-400 mb-2" />
            <p class="text-sm font-semibold">Immutable Stock Ledger</p>
            <p class="text-xs text-slate-400 mt-1">Every Stock In, Out, and Adjustment logged with user & note.</p>
          </div>
        </div>
      </div>

      <p class="relative z-10 text-xs text-slate-400">
        VoltStock · Vue 3 + FastAPI + SQLAlchemy Inventory Suite
      </p>
    </div>

    <!-- Auth Form Panel -->
    <div class="flex flex-col justify-center items-center p-6 sm:p-10 relative">
      <button
        type="button"
        class="absolute top-5 right-5 rounded-xl p-2 text-slate-500 hover:bg-slate-200/70 dark:hover:bg-slate-800 transition"
        :title="theme.isDark ? 'Switch to light mode' : 'Switch to dark mode'"
        @click="theme.toggle()"
      >
        <Sun v-if="theme.isDark" class="h-5 w-5 text-amber-400" />
        <Moon v-else class="h-5 w-5" />
      </button>

      <div class="w-full max-w-md space-y-6">
        <!-- Mobile Brand -->
        <div class="flex lg:hidden items-center gap-2.5 justify-center">
          <div class="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white">
            <Zap class="h-5 w-5" />
          </div>
          <span class="text-xl font-bold text-slate-900 dark:text-white">VoltStock</span>
        </div>

        <div class="card p-7 sm:p-8 space-y-6">
          <!-- Mode Toggle -->
          <div class="grid grid-cols-2 rounded-xl bg-slate-100 dark:bg-slate-800 p-1">
            <button
              type="button"
              class="rounded-lg py-2 text-sm font-semibold transition"
              :class="mode === 'login' ? 'bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500 dark:text-slate-400'"
              @click="switchMode('login')"
            >
              Sign In
            </button>
            <button
              type="button"
              class="rounded-lg py-2 text-sm font-semibold transition"
              :class="mode === 'register' ? 'bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500 dark:text-slate-400'"
              @click="switchMode('register')"
            >
              Staff Sign Up
            </button>
          </div>

          <div>
            <h2 class="text-xl font-bold text-slate-900 dark:text-white">
              {{ mode === 'login' ? 'Welcome back' : 'Create a staff account' }}
            </h2>
            <p class="text-sm text-slate-500 dark:text-slate-400 mt-1">
              {{
                mode === 'login'
                  ? 'Sign in with your username or email to access your inventory.'
                  : 'Register a new staff operator account to manage stock movements.'
              }}
            </p>
          </div>

          <!-- Session Expired Notice -->
          <div
            v-if="sessionExpired"
            class="rounded-xl border border-amber-200 dark:border-amber-800/70 bg-amber-50 dark:bg-amber-500/10 px-3.5 py-2.5 text-xs sm:text-sm text-amber-800 dark:text-amber-200"
          >
            Your previous session expired. Sign in again to continue — all saved stock records remain safely stored.
          </div>

          <form class="space-y-4" @submit.prevent="handleSubmit">
            <template v-if="mode === 'login'">
              <div>
                <label class="form-label">Username or Email</label>
                <input
                  v-model="loginForm.identifier"
                  type="text"
                  autocomplete="username"
                  placeholder="admin@voltstock.io"
                  class="input-field"
                  required
                />
              </div>
              <div>
                <label class="form-label">Password</label>
                <input
                  v-model="loginForm.password"
                  type="password"
                  autocomplete="current-password"
                  placeholder="••••••••"
                  class="input-field"
                  required
                />
              </div>
            </template>

            <template v-else>
              <div>
                <label class="form-label">Username</label>
                <input
                  v-model="registerForm.username"
                  type="text"
                  placeholder="alex_warehouse"
                  class="input-field"
                  required
                />
              </div>
              <div>
                <label class="form-label">Email Address</label>
                <input
                  v-model="registerForm.email"
                  type="email"
                  placeholder="alex@voltstock.io"
                  class="input-field"
                  required
                />
              </div>
              <div>
                <label class="form-label">Password (min 6 chars)</label>
                <input
                  v-model="registerForm.password"
                  type="password"
                  placeholder="••••••••"
                  class="input-field"
                  minlength="6"
                  required
                />
              </div>
            </template>

            <div
              v-if="errorMsg"
              class="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300"
            >
              {{ errorMsg }}
            </div>

            <button type="submit" class="btn-primary w-full py-2.5" :disabled="loading || passkeyLoading">
              <Loader2 v-if="loading" class="h-4 w-4 animate-spin" />
              {{ mode === 'login' ? 'Sign In with Password' : 'Create Staff Account' }}
            </button>
          </form>

          <!-- Passkey Sign-In Option (WebAuthn / FIDO2) -->
          <div v-if="mode === 'login'" class="space-y-3">
            <div class="relative flex items-center">
              <div class="flex-grow border-t border-slate-200 dark:border-slate-800" />
              <span class="mx-3 shrink text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Or passwordless
              </span>
              <div class="flex-grow border-t border-slate-200 dark:border-slate-800" />
            </div>

            <button
              type="button"
              class="btn-secondary w-full py-2.5 border-indigo-200 dark:border-indigo-800/80 hover:border-indigo-400 dark:hover:border-indigo-600"
              :disabled="loading || passkeyLoading || !webauthnSupported"
              @click="handlePasskeyLogin"
            >
              <Loader2 v-if="passkeyLoading" class="h-4 w-4 animate-spin text-indigo-600" />
              <Fingerprint v-else class="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
              {{ passkeyLoading ? 'Verifying Passkey...' : 'Sign in with Passkey' }}
            </button>
            <p v-if="!webauthnSupported" class="text-[11px] text-center text-slate-400">
              Passkeys require a WebAuthn-compatible browser on localhost or HTTPS.
            </p>
          </div>

          <!-- Quick Demo Credentials -->
          <div v-if="mode === 'login'" class="pt-4 border-t border-slate-200 dark:border-slate-800 space-y-2.5">
            <p class="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Demo Credentials (One-Click Fill)
            </p>
            <div class="grid grid-cols-2 gap-2.5">
              <button
                type="button"
                class="rounded-xl border border-indigo-200 dark:border-indigo-800/70 bg-indigo-50/70 dark:bg-indigo-500/10 p-2.5 text-left hover:bg-indigo-100/70 dark:hover:bg-indigo-500/20 transition"
                @click="fillDemo('admin@voltstock.io', 'Admin123!')"
              >
                <p class="text-xs font-bold text-indigo-700 dark:text-indigo-300">Admin Role</p>
                <p class="text-[11px] font-mono text-slate-600 dark:text-slate-400 truncate mt-0.5">admin@voltstock.io</p>
              </button>
              <button
                type="button"
                class="rounded-xl border border-sky-200 dark:border-sky-800/70 bg-sky-50/70 dark:bg-sky-500/10 p-2.5 text-left hover:bg-sky-100/70 dark:hover:bg-sky-500/20 transition"
                @click="fillDemo('staff@voltstock.io', 'Staff123!')"
              >
                <p class="text-xs font-bold text-sky-700 dark:text-sky-300">Staff Role</p>
                <p class="text-[11px] font-mono text-slate-600 dark:text-slate-400 truncate mt-0.5">staff@voltstock.io</p>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { browserSupportsWebAuthn } from '@simplewebauthn/browser'
import { Activity, Fingerprint, Loader2, Moon, ShieldCheck, Sun, Zap } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useThemeStore } from '@/stores/theme'
import { useToastStore } from '@/stores/toast'
import { extractErrorMessage } from '@/utils/formatters'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const theme = useThemeStore()
const toast = useToastStore()

const mode = ref('login')
const loading = ref(false)
const passkeyLoading = ref(false)
const webauthnSupported = browserSupportsWebAuthn()
const sessionExpired = ref(route.query.expired === '1')
const errorMsg = ref('')

const loginForm = reactive({
  identifier: '',
  password: '',
})

const registerForm = reactive({
  username: '',
  email: '',
  password: '',
})

function switchMode(next) {
  mode.value = next
  errorMsg.value = ''
}

function fillDemo(identifier, password) {
  loginForm.identifier = identifier
  loginForm.password = password
  errorMsg.value = ''
}

async function handleSubmit() {
  if (loading.value || passkeyLoading.value) return
  loading.value = true
  errorMsg.value = ''
  try {
    if (mode.value === 'login') {
      const user = await auth.login(loginForm.identifier, loginForm.password)
      toast.success(`Welcome back, ${user.username}!`)
    } else {
      const user = await auth.register(registerForm)
      toast.success(`Account created! Signed in as ${user.username}.`)
    }
    const rawRedirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
    const redirect = rawRedirect.startsWith('/') && !rawRedirect.startsWith('//') ? rawRedirect : '/'
    router.push(redirect)
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, 'Authentication failed.')
  } finally {
    loading.value = false
  }
}

async function handlePasskeyLogin() {
  if (loading.value || passkeyLoading.value) return
  passkeyLoading.value = true
  errorMsg.value = ''
  try {
    const user = await auth.loginWithPasskey(loginForm.identifier)
    toast.success(`Signed in with Passkey as ${user.username}!`)
    const rawRedirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
    const redirect = rawRedirect.startsWith('/') && !rawRedirect.startsWith('//') ? rawRedirect : '/'
    router.push(redirect)
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, 'Passkey sign-in failed.')
  } finally {
    passkeyLoading.value = false
  }
}
</script>
