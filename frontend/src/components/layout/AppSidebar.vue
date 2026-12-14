<template>
  <!-- Mobile Backdrop -->
  <Transition name="fade">
    <div
      v-if="mobileOpen"
      class="fixed inset-0 z-40 bg-slate-950/60 backdrop-blur-sm lg:hidden"
      @click="emit('close-mobile')"
    />
  </Transition>

  <aside
    class="fixed inset-y-0 left-0 z-50 flex flex-col border-r border-slate-200/80 dark:border-slate-800 bg-white dark:bg-slate-900 transition-all duration-200 ease-out lg:static lg:translate-x-0"
    :class="[
      collapsed ? 'lg:w-[76px]' : 'lg:w-64',
      mobileOpen ? 'translate-x-0 w-64' : '-translate-x-full w-64',
    ]"
  >
    <!-- Brand -->
    <div class="flex h-16 items-center justify-between px-4 border-b border-slate-200/80 dark:border-slate-800 shrink-0">
      <RouterLink to="/" class="flex items-center gap-2.5 min-w-0" @click="emit('close-mobile')">
        <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-violet-600 text-white shadow-sm">
          <Zap class="h-5 w-5" />
        </div>
        <div v-if="!collapsed || mobileOpen" class="min-w-0">
          <p class="text-sm font-bold tracking-tight text-slate-900 dark:text-white truncate">DouDi</p>
          <p class="text-[11px] text-slate-500 dark:text-slate-400 truncate">Electronics Inventory</p>
        </div>
      </RouterLink>

      <button
        type="button"
        class="hidden lg:inline-flex items-center justify-center rounded-lg p-1.5 text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
        :title="collapsed ? 'Expand sidebar' : 'Collapse sidebar'"
        @click="emit('toggle-collapse')"
      >
        <PanelLeftOpen v-if="collapsed" class="h-4 w-4" />
        <PanelLeftClose v-else class="h-4 w-4" />
      </button>

      <button
        type="button"
        class="lg:hidden rounded-lg p-1.5 text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
        aria-label="Close navigation menu"
        @click="emit('close-mobile')"
      >
        <X class="h-5 w-5" />
      </button>
    </div>

    <!-- Navigation -->
    <nav class="flex-1 overflow-y-auto px-3 py-4 space-y-1">
      <RouterLink
        v-for="item in navItems"
        :key="item.to"
        :to="item.to"
        class="group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all"
        :class="
          isActive(item.to)
            ? 'bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300'
            : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/70 hover:text-slate-900 dark:hover:text-slate-100'
        "
        :title="collapsed ? item.label : ''"
        @click="emit('close-mobile')"
      >
        <component
          :is="item.icon"
          class="h-5 w-5 shrink-0 transition-colors"
          :class="
            isActive(item.to)
              ? 'text-indigo-600 dark:text-indigo-400'
              : 'text-slate-400 group-hover:text-slate-600 dark:group-hover:text-slate-300'
          "
        />
        <span v-if="!collapsed || mobileOpen" class="truncate flex-1">{{ item.label }}</span>
        <span
          v-if="item.badge && item.badge > 0 && (!collapsed || mobileOpen)"
          class="ml-auto inline-flex items-center justify-center rounded-full px-2 py-0.5 text-[11px] font-bold bg-rose-100 text-rose-700 dark:bg-rose-500/20 dark:text-rose-300"
        >
          {{ item.badge }}
        </span>
        <span
          v-else-if="item.badge && item.badge > 0 && collapsed"
          class="absolute top-2 right-2 h-2 w-2 rounded-full bg-rose-500 ring-2 ring-white dark:ring-slate-900"
        />
      </RouterLink>
    </nav>

    <!-- User Footer -->
    <div class="p-3 border-t border-slate-200/80 dark:border-slate-800 shrink-0">
      <div
        class="flex items-center gap-2.5 rounded-xl bg-slate-50 dark:bg-slate-800/60 p-2.5"
        :class="collapsed && !mobileOpen ? 'justify-center' : ''"
      >
        <div class="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold text-white uppercase">
          {{ initials }}
        </div>
        <div v-if="!collapsed || mobileOpen" class="min-w-0 flex-1">
          <p class="text-xs font-semibold text-slate-900 dark:text-slate-100 truncate">
            {{ auth.user?.username }}
          </p>
          <p class="text-[11px] text-slate-500 dark:text-slate-400 capitalize truncate">
            {{ auth.user?.role }} Account
          </p>
        </div>
      </div>
    </div>
  </aside>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import {
  AlertTriangle,
  ArrowLeftRight,
  BarChart3,
  Boxes,
  FolderKanban,
  LayoutDashboard,
  PanelLeftClose,
  PanelLeftOpen,
  Receipt,
  Settings,
  ShieldCheck,
  Truck,
  Users,
  X,
  Zap,
} from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useInventoryStore } from '@/stores/inventory'

defineProps({
  collapsed: { type: Boolean, default: false },
  mobileOpen: { type: Boolean, default: false },
})

const emit = defineEmits(['toggle-collapse', 'close-mobile'])

const route = useRoute()
const auth = useAuthStore()
const inventory = useInventoryStore()

const navItems = computed(() => {
  const base = [
    { label: 'Dashboard', to: '/', icon: LayoutDashboard },
    { label: 'Stock Catalog', to: '/items', icon: Boxes },
    { label: 'Sales & Payments', to: '/sales', icon: Receipt },
    { label: 'Customers', to: '/customers', icon: Users },
    { label: 'Stock Movements', to: '/movements', icon: ArrowLeftRight },
    { label: 'Low-Stock Alerts', to: '/alerts', icon: AlertTriangle, badge: inventory.alertCount },
    { label: 'Categories', to: '/categories', icon: FolderKanban },
    { label: 'Suppliers', to: '/suppliers', icon: Truck },
    { label: 'Reports', to: '/reports', icon: BarChart3 },
  ]
  if (auth.isAdmin) {
    base.push({ label: 'Team & Access', to: '/users', icon: ShieldCheck })
  }
  base.push({ label: 'Settings', to: '/settings', icon: Settings })
  return base
})

const initials = computed(() => {
  const name = auth.user?.username || 'U'
  return name.slice(0, 2).toUpperCase()
})

function isActive(path) {
  if (path === '/') return route.path === '/'
  return route.path.startsWith(path)
}
</script>

<style scoped>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
