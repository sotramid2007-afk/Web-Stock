<template>
  <div class="flex h-screen overflow-hidden bg-slate-50 dark:bg-slate-950">
    <AppSidebar
      :collapsed="sidebarCollapsed"
      :mobile-open="mobileMenuOpen"
      @toggle-collapse="toggleCollapse"
      @close-mobile="mobileMenuOpen = false"
    />

    <div class="flex flex-1 flex-col min-w-0 overflow-hidden">
      <AppTopbar @open-mobile="mobileMenuOpen = true" />

      <main class="flex-1 overflow-y-auto px-4 py-6 sm:px-6 lg:px-8">
        <div class="mx-auto max-w-7xl">
          <RouterView />
        </div>
      </main>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import AppSidebar from './AppSidebar.vue'
import AppTopbar from './AppTopbar.vue'
import { useInventoryStore } from '@/stores/inventory'

const sidebarCollapsed = ref(localStorage.getItem('voltstock_sidebar_collapsed') === 'true')
const mobileMenuOpen = ref(false)
const inventory = useInventoryStore()

function toggleCollapse() {
  sidebarCollapsed.value = !sidebarCollapsed.value
  localStorage.setItem('voltstock_sidebar_collapsed', String(sidebarCollapsed.value))
}

onMounted(() => {
  inventory.bootstrapLookups()
})
</script>
