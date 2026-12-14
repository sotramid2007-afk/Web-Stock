<template>
  <ModalDialog
    :model-value="modelValue"
    :title="sale ? `Invoice ${sale.invoice_no}` : 'Sale Details'"
    :subtitle="sale ? `Recorded ${formatDateTime(sale.created_at)} by ${sale.username}` : ''"
    size="lg"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="sale" class="space-y-5">
      <!-- Customer & Payment Info Cards -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div class="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/50 p-4 space-y-1.5">
          <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500">Customer</p>
          <p class="text-sm font-bold text-slate-900 dark:text-white">{{ sale.customer_name }}</p>
          <p v-if="sale.customer_phone" class="text-xs font-mono text-slate-600 dark:text-slate-300">
            {{ sale.customer_phone }}
          </p>
          <p v-else class="text-xs text-slate-400">
            {{ sale.customer_id ? 'No phone on file' : 'Walk-in Transaction' }}
          </p>
        </div>

        <div class="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/50 p-4 space-y-2">
          <div class="flex items-center justify-between">
            <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500">Payment</p>
            <StatusBadge :status="sale.payment_status" />
          </div>
          <div class="flex flex-wrap items-center gap-2">
            <PaymentMethodBadge :method="sale.payment_method" />
            <span v-if="sale.payment_reference" class="text-xs font-mono text-slate-600 dark:text-slate-300">
              Ref: {{ sale.payment_reference }}
            </span>
          </div>
          <p class="text-xs text-slate-500 dark:text-slate-400">
            Paid At:
            <strong class="text-slate-800 dark:text-slate-200">
              {{ sale.paid_at ? formatDateTime(sale.paid_at) : 'Not yet paid' }}
            </strong>
          </p>
        </div>
      </div>

      <!-- Delivery Information Card -->
      <div class="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/50 p-4 space-y-2">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <Truck class="h-4 w-4 text-sky-600 dark:text-sky-400" />
            <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500">Delivery Tracking</p>
          </div>
          <StatusBadge :status="sale.delivery_status || 'picked_up'" />
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
          <div>
            <span class="text-slate-500">Delivery By:</span>
            <strong class="ml-1.5 text-slate-900 dark:text-white">{{ sale.delivery_by || 'Self Pickup' }}</strong>
            <span v-if="sale.delivery_contact" class="ml-1.5 text-slate-500">({{ sale.delivery_contact }})</span>
          </div>
          <div>
            <span class="text-slate-500">Tracking #:</span>
            <strong class="ml-1.5 font-mono text-slate-900 dark:text-white">{{ sale.delivery_tracking_no || '—' }}</strong>
          </div>
          <div v-if="sale.delivery_address" class="sm:col-span-2">
            <span class="text-slate-500">Address:</span>
            <span class="ml-1.5 text-slate-800 dark:text-slate-200">{{ sale.delivery_address }}</span>
          </div>
          <div>
            <span class="text-slate-500">Delivery Fee:</span>
            <strong
              v-if="sale.delivery_by !== 'Self Pickup' && sale.delivery_fee_paid_by === 'shop_free'"
              class="ml-1.5 text-emerald-600 dark:text-emerald-400"
            >
              Free Delivery ({{ formatCurrency(sale.delivery_fee) }} shop absorbed)
            </strong>
            <strong v-else class="ml-1.5 font-mono text-slate-900 dark:text-white">
              {{ formatCurrency(sale.delivery_fee || 0) }}
            </strong>
          </div>
          <div>
            <span class="text-slate-500">Delivered At:</span>
            <strong class="ml-1.5 text-slate-800 dark:text-slate-200">
              {{ sale.delivered_at ? formatDateTime(sale.delivered_at) : 'Not yet delivered' }}
            </strong>
          </div>
        </div>
      </div>

      <!-- Line Items -->
      <div class="rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
        <div class="overflow-x-auto">
          <table class="min-w-full divide-y divide-slate-200 dark:divide-slate-800 text-sm">
            <thead class="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase tracking-wider text-slate-500">
              <tr>
                <th class="px-4 py-2.5 text-left font-semibold">Product</th>
                <th class="px-3 py-2.5 text-right font-semibold">Qty</th>
                <th class="px-3 py-2.5 text-right font-semibold">Unit Price</th>
                <th class="px-4 py-2.5 text-right font-semibold">Line Total</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80">
              <tr v-for="si in sale.items" :key="si.id">
                <td class="px-4 py-2.5">
                  <p class="font-medium text-slate-900 dark:text-slate-100">{{ si.item_name }}</p>
                  <p class="text-xs font-mono text-slate-500">{{ si.item_sku }}</p>
                </td>
                <td class="px-3 py-2.5 text-right font-mono">{{ si.quantity }} {{ si.item_unit }}</td>
                <td class="px-3 py-2.5 text-right font-mono">{{ formatPrimaryCurrency(si.unit_price) }}</td>
                <td class="px-4 py-2.5 text-right font-mono font-semibold text-slate-900 dark:text-white">
                  {{ formatPrimaryCurrency(si.line_total) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Totals & Note -->
      <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div class="text-xs text-slate-600 dark:text-slate-300 max-w-sm">
          <p v-if="sale.note" class="rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-800 p-3">
            <span class="font-semibold text-slate-700 dark:text-slate-200">Note:</span> {{ sale.note }}
          </p>
        </div>

        <div class="w-full sm:w-72 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-800/50 p-3.5 space-y-1.5 text-sm">
          <div class="flex justify-between text-slate-600 dark:text-slate-300">
            <span>Subtotal</span>
            <span class="font-mono">{{ formatPrimaryCurrency(sale.subtotal) }}</span>
          </div>
          <div class="flex justify-between text-slate-600 dark:text-slate-300">
            <span>
              Discount
              <span v-if="sale.has_discount && sale.discount_type === 'percent'" class="text-xs text-amber-600">
                ({{ sale.discount_value }}%)
              </span>
            </span>
            <span class="font-mono" :class="sale.has_discount ? 'text-amber-600 dark:text-amber-400 font-semibold' : 'text-slate-400'">
              {{ sale.has_discount ? `-${formatPrimaryCurrency(sale.discount_amount)}` : formatPrimaryCurrency(0) }}
            </span>
          </div>
          <div class="flex justify-between text-slate-600 dark:text-slate-300">
            <span>Delivery Fee</span>
            <span
              v-if="sale.delivery_by !== 'Self Pickup' && sale.delivery_fee_paid_by === 'shop_free'"
              class="font-semibold text-emerald-600 dark:text-emerald-400"
            >
              Free Delivery
            </span>
            <span v-else class="font-mono">
              {{ formatPrimaryCurrency(sale.delivery_fee || 0) }}
            </span>
          </div>
          <div class="pt-2 border-t border-slate-200 dark:border-slate-700 flex items-start justify-between font-bold text-base text-slate-900 dark:text-white">
            <span>Grand Total</span>
            <div class="text-right font-mono">
              <p class="text-indigo-600 dark:text-indigo-400">{{ formatPrimaryCurrency(sale.total_amount) }}</p>
              <p v-if="formatSecondaryCurrency(sale.total_amount)" class="text-xs font-semibold text-indigo-500/80 dark:text-indigo-400/80">
                {{ formatSecondaryCurrency(sale.total_amount) }}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <button type="button" class="btn-secondary" @click="emit('update:modelValue', false)">
        Close
      </button>
      <button
        v-if="sale && sale.delivery_status !== 'cancelled'"
        type="button"
        class="btn-secondary"
        @click="emit('update-delivery', sale)"
      >
        <Truck class="h-4 w-4" />
        Update Delivery
      </button>
      <button
        v-if="sale && sale.payment_status !== 'paid'"
        type="button"
        class="btn-emerald"
        @click="emit('mark-paid', sale)"
      >
        <CheckCircle2 class="h-4 w-4" />
        Mark as Paid
      </button>
      <button
        v-if="sale"
        type="button"
        class="btn-primary"
        @click="handleDownloadPdf"
      >
        <FileDown class="h-4 w-4" />
        Download Invoice PDF
      </button>
    </template>
  </ModalDialog>
</template>

<script setup>
import { CheckCircle2, FileDown, Truck } from 'lucide-vue-next'
import {
  formatCurrency,
  formatDateTime,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
} from '@/utils/formatters'
import { generateSaleInvoicePdf } from '@/utils/pdfExport'
import ModalDialog from '@/components/common/ModalDialog.vue'
import PaymentMethodBadge from '@/components/common/PaymentMethodBadge.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  sale: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'mark-paid', 'update-delivery'])

function handleDownloadPdf() {
  if (!props.sale) return
  generateSaleInvoicePdf(props.sale)
}
</script>
