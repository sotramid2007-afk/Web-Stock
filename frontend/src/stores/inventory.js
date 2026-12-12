import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '@/services/api'

export const useInventoryStore = defineStore('inventory', () => {
  const categories = ref([])
  const suppliers = ref([])
  const alertCount = ref(0)
  const outOfStockCount = ref(0)

  async function fetchCategories() {
    const { data } = await api.get('/api/categories')
    categories.value = data
    return data
  }

  async function fetchSuppliers() {
    const { data } = await api.get('/api/suppliers')
    suppliers.value = data
    return data
  }

  async function fetchAlertBadge() {
    try {
      const { data } = await api.get('/api/reports/alerts')
      alertCount.value = data.total_alerts
      outOfStockCount.value = data.out_of_stock_count
    } catch {
      // Ignore badge fetch errors during unauthenticated transitions
    }
  }

  async function bootstrapLookups() {
    await Promise.all([fetchCategories(), fetchSuppliers(), fetchAlertBadge()])
  }

  return {
    categories,
    suppliers,
    alertCount,
    outOfStockCount,
    fetchCategories,
    fetchSuppliers,
    fetchAlertBadge,
    bootstrapLookups,
  }
})
