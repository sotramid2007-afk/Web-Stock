<template>
  <ModalDialog
    :model-value="modelValue"
    :title="item ? `Sales & Buyers — ${item.name}` : 'Product Sales & Buyers'"
    :subtitle="item ? `SKU: ${item.sku} · Current Stock: ${item.quantity} ${item.unit}` : ''"
    size="2xl"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <LoadingSpinner v-if="loading" label="Loading product buyer history..." />

    <div v-else-if="history" class="space-y-4">
      <!-- Product Sales KPIs -->
      <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div class="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/50 p-3.5">
          <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Total Units Sold</p>
          <p class="mt-1 text-2xl font-bold font-mono text-slate-900 dark:text-white">
            {{ formatNumber(history.total_units_sold) }}
            <span class="text-xs font-normal text-slate-500">{{ history.item_unit }}</span>
          </p>
        </div>
        <div class="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/50 p-3.5">
          <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Total Orders</p>
          <p class="mt-1 text-2xl font-bold font-mono text-indigo-600 dark:text-indigo-400">
            {{ formatNumber(history.total_sales_count) }}
          </p>
        </div>
        <div class="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/50 p-3.5">
          <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Net Product Revenue</p>
          <p class="mt-1 text-2xl font-bold font-mono text-emerald-600 dark:text-emerald-400">
            {{ formatPrimaryCurrency(history.total_revenue) }}
          </p>
          <p v-if="formatSecondaryCurrency(history.total_revenue)" class="text-xs font-mono text-emerald-600/80 dark:text-emerald-400/80">
            {{ formatSecondaryCurrency(history.total_revenue) }}
          </p>
        </div>
      </div>

      <!-- Empty State -->
      <EmptyState
        v-if="history.sales.length === 0"
        title="No sales recorded for this product yet"
        description="Once this item is sold, every buyer, quantity, payment method, discount, and paid timestamp will appear here."
      >
        <template #action>
          <button
            v-if="item?.is_active && item?.quantity > 0"
            type="button"
            class="btn-emerald text-xs"
            @click="emit('record-sale', item)"
          >
            <ShoppingBag class="h-4 w-4" />
            Record Sale for This Product
          </button>
        </template>
      </EmptyState>

      <!-- Buyers Table -->
      <div v-else class="rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200/80 dark:divide-slate-800 text-sm">
            <thead class="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <tr>
                <th class="px-4 py-3 text-left font-semibold">Invoice #</th>
                <th class="px-4 py-3 text-left font-semibold">Buyer &amp; Phone</th>
                <th class="px-3 py-3 text-right font-semibold">Qty</th>
                <th class="px-3 py-3 text-right font-semibold">Unit Price</th>
                <th class="px-3 py-3 text-left font-semibold">Discount</th>
                <th class="px-3 py-3 text-right font-semibold">Final Paid</th>
                <th class="px-3 py-3 text-left font-semibold">Payment</th>
                <th class="px-3 py-3 text-left font-semibold">Delivery By</th>
                <th class="px-3 py-3 text-left font-semibold">Delivery Status</th>
                <th class="px-4 py-3 text-left font-semibold">Paid At</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80">
              <tr
                v-for="row in history.sales"
                :key="`${row.sale_id}-${row.quantity_sold}-${row.final_paid_amount}`"
                class="hover:bg-slate-50/70 dark:hover:bg-slate-800/40 transition"
              >
                <td class="px-4 py-3 whitespace-nowrap">
                  <p class="font-mono font-bold text-indigo-600 dark:text-indigo-400 text-xs">
                    {{ row.invoice_no }}
                  </p>
                  <p class="text-[11px] text-slate-400">{{ formatDateTime(row.sold_at) }}</p>
                </td>
                <td class="px-4 py-3 whitespace-nowrap">
                  <p class="font-semibold text-slate-900 dark:text-white">{{ row.customer_name }}</p>
                  <p v-if="row.customer_phone" class="text-xs font-mono text-slate-500">
                    {{ row.customer_phone }}
                  </p>
                  <p v-else class="text-[11px] text-slate-400">
                    {{ row.customer_id ? 'No phone' : 'Walk-in' }}
                  </p>
                </td>
                <td class="px-3 py-3 text-right font-mono font-bold text-slate-900 dark:text-white whitespace-nowrap">
                  {{ row.quantity_sold }} {{ history.item_unit }}
                </td>
                <td class="px-3 py-3 text-right font-mono text-slate-600 dark:text-slate-300 whitespace-nowrap">
                  {{ formatPrimaryCurrency(row.unit_price) }}
                </td>
                <td class="px-3 py-3 whitespace-nowrap">
                  <span
                    v-if="row.has_discount"
                    class="inline-flex items-center rounded-full bg-amber-50 dark:bg-amber-500/15 px-2 py-0.5 text-xs font-semibold text-amber-800 dark:text-amber-300 ring-1 ring-inset ring-amber-600/25"
                  >
                    Yes: -{{ formatPrimaryCurrency(row.discount_amount) }}
                    <span v-if="row.discount_type === 'percent'" class="ml-1 opacity-80">
                      ({{ row.discount_value }}%)
                    </span>
                  </span>
                  <span
                    v-else
                    class="inline-flex items-center rounded-full bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-xs font-medium text-slate-500"
                  >
                    No
                  </span>
                </td>
                <td class="px-3 py-3 text-right font-mono whitespace-nowrap">
                  <p
                    class="font-bold"
                    :class="
                      row.payment_status === 'paid'
                        ? 'text-emerald-600 dark:text-emerald-400'
                        : row.payment_status === 'partial'
                          ? 'text-amber-600 dark:text-amber-400'
                          : 'text-rose-600 dark:text-rose-400'
                    "
                  >
                    {{ formatPrimaryCurrency(row.final_paid_amount) }}
                  </p>
                  <p v-if="formatSecondaryCurrency(row.final_paid_amount)" class="text-[10px] text-slate-500 dark:text-slate-400">
                    {{ formatSecondaryCurrency(row.final_paid_amount) }}
                  </p>
                </td>
                <td class="px-3 py-3 whitespace-nowrap">
                  <div class="flex flex-col items-start gap-1">
                    <PaymentMethodBadge :method="row.payment_method" />
                    <StatusBadge :status="row.payment_status" />
                  </div>
                </td>
                <td class="px-3 py-3 whitespace-nowrap text-xs">
                  <p class="font-semibold text-slate-800 dark:text-slate-100">
                    {{ row.delivery_by || 'Self Pickup' }}
                  </p>
                  <p v-if="row.delivery_tracking_no" class="text-[11px] font-mono text-indigo-600 dark:text-indigo-400">
                    #{{ row.delivery_tracking_no }}
                  </p>
                  <p v-else-if="row.delivery_contact" class="text-[11px] text-slate-500">
                    {{ row.delivery_contact }}
                  </p>
                </td>
                <td class="px-3 py-3 whitespace-nowrap text-xs">
                  <StatusBadge :status="row.delivery_status || 'picked_up'" />
                  <p v-if="row.delivered_at" class="text-[10px] text-slate-400 mt-0.5">
                    {{ formatDateTime(row.delivered_at) }}
                  </p>
                </td>
                <td class="px-4 py-3 whitespace-nowrap text-xs">
                  <template v-if="row.paid_at">
                    <p class="font-medium text-slate-800 dark:text-slate-200">{{ formatDateTime(row.paid_at) }}</p>
                    <p v-if="row.payment_reference" class="text-[11px] font-mono text-slate-500">
                      Ref: {{ row.payment_reference }}
                    </p>
                  </template>
                  <span v-else class="text-rose-500 dark:text-rose-400 font-medium">Unpaid</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <template #footer>
      <button type="button" class="btn-secondary" @click="emit('update:modelValue', false)">
        Close
      </button>
      <button
        v-if="item?.is_active && item?.quantity > 0"
        type="button"
        class="btn-emerald"
        @click="emit('record-sale', item)"
      >
        <ShoppingBag class="h-4 w-4" />
        Record Sale
      </button>
    </template>
  </ModalDialog>
</template>

<script setup>
import { ref, watch } from 'vue'
import { ShoppingBag } from 'lucide-vue-next'
import api from '@/services/api'
import { useToastStore } from '@/stores/toast'
import {
  extractErrorMessage,
  formatDateTime,
  formatNumber,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
} from '@/utils/formatters'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import ModalDialog from '@/components/common/ModalDialog.vue'
import PaymentMethodBadge from '@/components/common/PaymentMethodBadge.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  item: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'record-sale'])

const toast = useToastStore()
const loading = ref(false)
const history = ref(null)

async function fetchHistory() {
  if (!props.item?.id) return
  loading.value = true
  history.value = null
  try {
    const { data } = await api.get(`/api/items/${props.item.id}/sales`)
    history.value = data
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load product buyer history.'))
  } finally {
    loading.value = false
  }
}

watch(
  () => [props.modelValue, props.item?.id],
  ([open]) => {
    if (open && props.item?.id) {
      fetchHistory()
    }
  }
)
</script>
