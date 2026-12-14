<template>
  <div class="space-y-5">
    <!-- Page Header -->
    <div class="flex flex-col xl:flex-row xl:items-center xl:justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Sales &amp; Payment Tracking
        </h1>
        <p class="text-sm text-slate-500 dark:text-slate-400 mt-0.5">
          Track buyers, invoices, payment methods (ABA, Wing, ACLEDA, KHQR, Cash), discounts, and paid timestamps.
        </p>
      </div>

      <div class="flex flex-wrap items-center gap-2 shrink-0">
        <button
          type="button"
          class="btn-secondary px-3 py-2 text-xs whitespace-nowrap"
          :disabled="exportingPdf"
          @click="exportSalesPdf"
        >
          <Loader2 v-if="exportingPdf" class="h-4 w-4 animate-spin" />
          <FileDown v-else class="h-4 w-4" />
          Export Sales &amp; Payment Report (PDF)
        </button>
        <button
          type="button"
          class="btn-secondary px-3 py-2 text-xs whitespace-nowrap"
          :disabled="exportingCsv"
          @click="exportSalesCsv"
        >
          <Download class="h-4 w-4" />
          Export CSV
        </button>
        <button
          type="button"
          class="btn-emerald px-3.5 py-2 text-xs whitespace-nowrap"
          @click="showRecordModal = true"
        >
          <Plus class="h-4 w-4" />
          Record Sale
        </button>
      </div>
    </div>

    <!-- Filtered Summary KPI Cards + Payment Method Breakdown -->
    <div v-if="summary" class="space-y-3">
      <div class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div class="card p-4">
          <p class="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Total Paid Revenue
          </p>
          <p class="mt-2 text-2xl font-bold font-mono text-emerald-600 dark:text-emerald-400">
            {{ formatPrimaryCurrency(summary.total_paid_revenue) }}
          </p>
          <p v-if="formatSecondaryCurrency(summary.total_paid_revenue)" class="text-xs font-mono font-semibold text-emerald-600/80 dark:text-emerald-400/80">
            {{ formatSecondaryCurrency(summary.total_paid_revenue) }}
          </p>
          <p class="mt-1 text-xs text-slate-500 dark:text-slate-400">
            {{ formatNumber(summary.paid_sales_count) }} paid of {{ formatNumber(summary.total_sales_count) }} order(s)
          </p>
        </div>

        <div class="card p-4">
          <p class="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Unpaid / Partial Balance
          </p>
          <p
            class="mt-2 text-2xl font-bold font-mono"
            :class="summary.total_unpaid_amount > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-slate-900 dark:text-white'"
          >
            {{ formatPrimaryCurrency(summary.total_unpaid_amount) }}
          </p>
          <p v-if="formatSecondaryCurrency(summary.total_unpaid_amount)" class="text-xs font-mono font-semibold text-slate-500 dark:text-slate-400">
            {{ formatSecondaryCurrency(summary.total_unpaid_amount) }}
          </p>
          <p class="mt-1 text-xs text-slate-500 dark:text-slate-400">
            {{ formatNumber(summary.unpaid_sales_count) }} unpaid · {{ formatNumber(summary.partial_sales_count) }} partial
          </p>
        </div>

        <div class="card p-4">
          <p class="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Total Discounts Given
          </p>
          <p class="mt-2 text-2xl font-bold font-mono text-amber-600 dark:text-amber-400">
            {{ formatPrimaryCurrency(summary.total_discounts_given) }}
          </p>
          <p v-if="formatSecondaryCurrency(summary.total_discounts_given)" class="text-xs font-mono font-semibold text-amber-600/80 dark:text-amber-400/80">
            {{ formatSecondaryCurrency(summary.total_discounts_given) }}
          </p>
          <p class="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Across {{ formatNumber(summary.discounted_sales_count) }} discounted sale(s)
          </p>
        </div>

        <div class="card p-4">
          <p class="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Total Billed Sales
          </p>
          <p class="mt-2 text-2xl font-bold font-mono text-indigo-600 dark:text-indigo-400">
            {{ formatPrimaryCurrency(summary.total_revenue) }}
          </p>
          <p v-if="formatSecondaryCurrency(summary.total_revenue)" class="text-xs font-mono font-semibold text-indigo-600/80 dark:text-indigo-400/80">
            {{ formatSecondaryCurrency(summary.total_revenue) }}
          </p>
          <p class="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Delivery fees: <span class="font-mono font-semibold">{{ formatPrimaryCurrency(summary.total_delivery_fees || 0) }}</span>
          </p>
        </div>
      </div>

      <!-- Payment Method Breakdown Pills -->
      <div class="card p-3.5">
        <div class="flex items-center justify-between gap-2 mb-2.5">
          <p class="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Sales Breakdown by Payment Method
          </p>
          <span class="text-[11px] text-slate-400">Click a method to filter</span>
        </div>
        <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
          <button
            v-for="row in visiblePaymentBuckets"
            :key="row.payment_method"
            type="button"
            class="rounded-xl border p-2.5 text-left transition hover:border-indigo-300 dark:hover:border-indigo-700"
            :class="
              isMethodFilterActive(row.payment_method)
                ? 'border-indigo-500 bg-indigo-50/70 dark:bg-indigo-500/15 ring-1 ring-indigo-500'
                : 'border-slate-200/80 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/50'
            "
            @click="toggleMethodFilter(row.payment_method)"
          >
            <div class="flex items-center justify-between gap-1">
              <PaymentMethodBadge :method="row.payment_method" />
              <span class="text-[11px] font-mono text-slate-500">{{ row.sales_count }}x</span>
            </div>
            <p class="mt-2 text-sm font-bold font-mono text-slate-900 dark:text-white">
              {{ formatPrimaryCurrency(row.total_amount) }}
            </p>
            <p v-if="formatSecondaryCurrency(row.total_amount)" class="text-[10px] font-mono text-slate-500 dark:text-slate-400">
              {{ formatSecondaryCurrency(row.total_amount) }}
            </p>
            <p class="text-[10px] text-slate-500 dark:text-slate-400">
              Paid: {{ formatPrimaryCurrency(row.paid_amount) }}
            </p>
          </button>
        </div>
      </div>
    </div>

    <!-- Filter Bar -->
    <div class="card p-4 space-y-3">
      <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-3 items-end">
        <div class="sm:col-span-2 lg:col-span-4">
          <label class="form-label">Search</label>
          <div class="relative flex items-center">
            <Search class="pointer-events-none absolute left-3 h-4 w-4 text-slate-400" />
            <input
              v-model="filters.search"
              type="text"
              placeholder="Invoice #, buyer, ref, product..."
              class="input-field pl-9 text-xs"
            />
          </div>
        </div>

        <div class="lg:col-span-2">
          <label class="form-label">Customer</label>
          <select v-model="filters.customer_id" class="input-field text-xs">
            <option value="">All Customers</option>
            <option value="0">Walk-in Customers</option>
            <option v-for="c in customers" :key="c.id" :value="String(c.id)">
              {{ c.name }}{{ c.phone ? ` (${c.phone})` : '' }}
            </option>
          </select>
        </div>

        <div class="lg:col-span-2">
          <label class="form-label">Payment Method</label>
          <select v-model="filters.payment_method" class="input-field text-xs">
            <option value="">All Methods</option>
            <option value="ABA">ABA</option>
            <option value="Wing">Wing</option>
            <option value="ACLEDA">ACLEDA</option>
            <option value="KHQR">KHQR</option>
            <option value="Cash">Cash</option>
            <option value="Other">Other</option>
          </select>
        </div>

        <div class="lg:col-span-2">
          <label class="form-label">Discount</label>
          <select v-model="filters.has_discount" class="input-field text-xs">
            <option value="">All Sales</option>
            <option value="true">Has Discount</option>
            <option value="false">No Discount</option>
          </select>
        </div>

        <div class="lg:col-span-2">
          <label class="form-label">Payment Status</label>
          <select v-model="filters.payment_status" class="input-field text-xs">
            <option value="">All Statuses</option>
            <option value="paid">Paid</option>
            <option value="unpaid">Unpaid</option>
            <option value="partial">Partial</option>
          </select>
        </div>
      </div>

      <div class="flex flex-wrap items-end justify-between gap-3 pt-1">
        <div class="flex flex-wrap items-end gap-3">
          <div class="w-44">
            <label class="form-label">Delivery By</label>
            <select v-model="filters.delivery_by" class="input-field text-xs">
              <option value="">All Delivery</option>
              <option v-for="preset in deliveryPresets" :key="preset" :value="preset">
                {{ preset }}
              </option>
            </select>
          </div>
          <div class="w-40">
            <label class="form-label">Delivery Status</label>
            <select v-model="filters.delivery_status" class="input-field text-xs">
              <option value="">All Delivery Statuses</option>
              <option value="picked_up">Picked Up</option>
              <option value="pending">Pending</option>
              <option value="shipped">Shipped</option>
              <option value="delivered">Delivered</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </div>
          <div class="w-36">
            <label class="form-label">Sold From</label>
            <input v-model="filters.date_from" type="date" class="input-field text-xs" />
          </div>
          <div class="w-36">
            <label class="form-label">Sold To</label>
            <input v-model="filters.date_to" type="date" class="input-field text-xs" />
          </div>
        </div>

        <div v-if="hasActiveFilters" class="flex items-center gap-3 text-xs text-slate-500">
          <span>{{ formatNumber(total) }} matching sale(s)</span>
          <button
            type="button"
            class="font-semibold text-indigo-600 dark:text-indigo-400 hover:underline"
            @click="resetFilters"
          >
            Clear all filters
          </button>
        </div>
      </div>
    </div>

    <!-- Sales History Table -->
    <div class="card overflow-hidden">
      <LoadingSpinner v-if="loading && sales.length === 0" label="Loading sales history..." />

      <EmptyState
        v-else-if="!loading && sales.length === 0"
        title="No sales recorded yet"
        description="Record your first sale to track who bought each product, payment methods, discounts, and paid timestamps."
      >
        <template #action>
          <button v-if="hasActiveFilters" type="button" class="btn-secondary mr-2" @click="resetFilters">
            Reset Filters
          </button>
          <button type="button" class="btn-emerald" @click="showRecordModal = true">
            <Plus class="h-4 w-4" />
            Record Sale
          </button>
        </template>
      </EmptyState>

      <div v-else class="overflow-x-auto">
        <table class="min-w-full divide-y divide-slate-200/80 dark:divide-slate-800 text-sm">
          <thead class="bg-slate-50/80 dark:bg-slate-800/50 text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400">
            <tr>
              <th class="px-4 py-3 text-left font-semibold">Invoice # &amp; Date</th>
              <th class="px-4 py-3 text-left font-semibold">Customer</th>
              <th class="px-4 py-3 text-left font-semibold">Product(s) &amp; Qty</th>
              <th class="px-4 py-3 text-left font-semibold">Discount</th>
              <th class="px-4 py-3 text-right font-semibold">Grand Total</th>
              <th class="px-4 py-3 text-left font-semibold">Payment Method</th>
              <th class="px-4 py-3 text-left font-semibold">Delivery By</th>
              <th class="px-4 py-3 text-left font-semibold">Delivery Status</th>
              <th class="px-4 py-3 text-left font-semibold">Paid At</th>
              <th class="px-4 py-3 text-right font-semibold">Actions</th>
            </tr>
          </thead>

          <tbody class="divide-y divide-slate-100 dark:divide-slate-800/80">
            <tr
              v-for="sale in sales"
              :key="sale.id"
              class="hover:bg-slate-50/80 dark:hover:bg-slate-800/40 transition"
            >
              <!-- Invoice # & Sold Date -->
              <td class="px-4 py-3.5 whitespace-nowrap">
                <button
                  type="button"
                  class="font-mono font-bold text-indigo-600 dark:text-indigo-400 hover:underline text-left"
                  @click="openDetail(sale)"
                >
                  {{ sale.invoice_no }}
                </button>
                <p class="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                  {{ formatDateTime(sale.created_at) }}
                </p>
              </td>

              <!-- Customer -->
              <td class="px-4 py-3.5 whitespace-nowrap">
                <p class="font-semibold text-slate-900 dark:text-slate-100">
                  {{ sale.customer_name }}
                </p>
                <p v-if="sale.customer_phone" class="text-xs font-mono text-slate-500 dark:text-slate-400">
                  {{ sale.customer_phone }}
                </p>
                <span
                  v-else-if="!sale.customer_id"
                  class="inline-flex items-center rounded bg-slate-100 dark:bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-500"
                >
                  Walk-in
                </span>
              </td>

              <!-- Products & Qty -->
              <td class="px-4 py-3.5 max-w-[260px]">
                <ul class="space-y-0.5 text-xs">
                  <li
                    v-for="si in sale.items.slice(0, 2)"
                    :key="si.id"
                    class="flex items-center justify-between gap-2 text-slate-700 dark:text-slate-300"
                  >
                    <span class="truncate" :title="si.item_name">{{ si.item_name }}</span>
                    <span class="font-mono font-semibold text-slate-900 dark:text-white shrink-0">
                      ×{{ si.quantity }}
                    </span>
                  </li>
                  <li v-if="sale.items.length > 2" class="text-[11px] text-indigo-600 dark:text-indigo-400 font-medium">
                    +{{ sale.items.length - 2 }} more item(s)
                  </li>
                </ul>
              </td>

              <!-- Discount Badge -->
              <td class="px-4 py-3.5 whitespace-nowrap">
                <span
                  v-if="sale.has_discount"
                  class="inline-flex items-center gap-1 rounded-full bg-amber-50 dark:bg-amber-500/15 px-2.5 py-0.5 text-xs font-semibold text-amber-800 dark:text-amber-300 ring-1 ring-inset ring-amber-600/25"
                >
                  Yes: -{{ formatPrimaryCurrency(sale.discount_amount) }}
                  <span v-if="sale.discount_type === 'percent'" class="opacity-80">
                    ({{ sale.discount_value }}%)
                  </span>
                </span>
                <span
                  v-else
                  class="inline-flex items-center rounded-full bg-slate-100 dark:bg-slate-800 px-2.5 py-0.5 text-xs font-medium text-slate-500 dark:text-slate-400"
                >
                  No
                </span>
              </td>

              <!-- Grand Total -->
              <td class="px-4 py-3.5 text-right whitespace-nowrap font-mono">
                <p class="font-bold text-slate-900 dark:text-white">
                  {{ formatPrimaryCurrency(sale.total_amount) }}
                </p>
                <p v-if="formatSecondaryCurrency(sale.total_amount)" class="text-[11px] text-slate-500 dark:text-slate-400">
                  {{ formatSecondaryCurrency(sale.total_amount) }}
                </p>
                <p v-if="sale.has_discount" class="text-[10px] text-slate-400 line-through">
                  {{ formatPrimaryCurrency(sale.subtotal) }}
                </p>
              </td>

              <!-- Payment Method + Status -->
              <td class="px-4 py-3.5 whitespace-nowrap">
                <div class="flex flex-col items-start gap-1">
                  <PaymentMethodBadge :method="sale.payment_method" />
                  <StatusBadge :status="sale.payment_status" />
                </div>
              </td>

              <!-- Delivery By -->
              <td class="px-4 py-3.5 whitespace-nowrap text-xs">
                <p class="font-semibold text-slate-800 dark:text-slate-100 flex items-center gap-1.5">
                  <Truck class="h-3.5 w-3.5 text-sky-500 shrink-0" />
                  {{ sale.delivery_by || 'Self Pickup' }}
                </p>
                <p v-if="sale.delivery_tracking_no" class="text-[11px] font-mono text-indigo-600 dark:text-indigo-400 mt-0.5">
                  #{{ sale.delivery_tracking_no }}
                </p>
                <p v-else-if="sale.delivery_contact" class="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 truncate max-w-[160px]" :title="sale.delivery_contact">
                  {{ sale.delivery_contact }}
                </p>
                <p v-if="sale.delivery_by !== 'Self Pickup'" class="text-[10px] mt-0.5">
                  <span
                    v-if="sale.delivery_fee_paid_by === 'shop_free'"
                    class="rounded bg-emerald-50 dark:bg-emerald-500/15 px-1.5 py-0.5 font-semibold text-emerald-700 dark:text-emerald-300"
                  >
                    Free Delivery
                  </span>
                  <span v-else-if="Number(sale.delivery_fee) > 0" class="font-mono text-slate-500">
                    Fee: {{ formatPrimaryCurrency(sale.delivery_fee) }}
                  </span>
                </p>
              </td>

              <!-- Delivery Status -->
              <td class="px-4 py-3.5 whitespace-nowrap text-xs">
                <StatusBadge :status="sale.delivery_status || 'picked_up'" />
                <p v-if="sale.delivered_at" class="text-[10px] text-slate-400 mt-1">
                  {{ formatDateTime(sale.delivered_at) }}
                </p>
              </td>

              <!-- Paid At Timestamp -->
              <td class="px-4 py-3.5 whitespace-nowrap text-xs">
                <template v-if="sale.paid_at">
                  <p class="font-medium text-slate-800 dark:text-slate-200">
                    {{ formatDateTime(sale.paid_at) }}
                  </p>
                  <p v-if="sale.payment_reference" class="text-[11px] font-mono text-slate-500">
                    Ref: {{ sale.payment_reference }}
                  </p>
                </template>
                <span v-else class="text-rose-500 dark:text-rose-400 font-medium">
                  Awaiting payment
                </span>
              </td>

              <!-- Actions -->
              <td class="px-4 py-3.5 text-right whitespace-nowrap">
                <div class="inline-flex items-center gap-1.5">
                  <button
                    v-if="sale.delivery_status === 'pending' || sale.delivery_status === 'shipped'"
                    type="button"
                    class="inline-flex items-center gap-1 rounded-lg bg-sky-50 dark:bg-sky-500/15 px-2.5 py-1.5 text-xs font-semibold text-sky-700 dark:text-sky-300 hover:bg-sky-100 dark:hover:bg-sky-500/25 transition"
                    title="Update tracking number or mark delivered"
                    @click="openUpdateDelivery(sale)"
                  >
                    <Truck class="h-3.5 w-3.5" />
                    Update Delivery
                  </button>
                  <button
                    v-if="sale.payment_status !== 'paid'"
                    type="button"
                    class="inline-flex items-center gap-1 rounded-lg bg-emerald-50 dark:bg-emerald-500/15 px-2.5 py-1.5 text-xs font-semibold text-emerald-700 dark:text-emerald-300 hover:bg-emerald-100 dark:hover:bg-emerald-500/25 transition"
                    title="Mark order as paid"
                    @click="openMarkPaid(sale)"
                  >
                    <CheckCircle2 class="h-3.5 w-3.5" />
                    Mark Paid
                  </button>
                  <button
                    type="button"
                    class="rounded-lg p-1.5 text-slate-500 hover:text-indigo-600 dark:hover:text-indigo-400 hover:bg-indigo-50 dark:hover:bg-indigo-500/15 transition"
                    title="Print / Download Invoice PDF"
                    @click="downloadInvoicePdf(sale)"
                  >
                    <FileDown class="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    class="rounded-lg p-1.5 text-slate-500 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                    title="View Invoice Details"
                    @click="openDetail(sale)"
                  >
                    <Eye class="h-4 w-4" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Pagination Footer -->
      <div
        v-if="sales.length > 0"
        class="flex flex-col md:flex-row items-center justify-between gap-3 px-5 py-3.5 border-t border-slate-200/80 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-900/60 text-xs text-slate-600 dark:text-slate-400"
      >
        <div class="flex flex-wrap items-center gap-3">
          <p>
            Showing
            <span class="font-semibold text-slate-900 dark:text-slate-200">{{ rangeStart }}–{{ rangeEnd }}</span>
            of
            <span class="font-semibold text-slate-900 dark:text-slate-200">{{ formatNumber(total) }}</span>
            sales
          </p>
          <div class="flex items-center gap-1.5">
            <label for="sales-page-size" class="text-slate-500">Rows per page:</label>
            <select
              id="sales-page-size"
              v-model.number="pageSize"
              class="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 px-2 py-1 text-xs font-semibold text-slate-800 dark:text-slate-100 focus:outline-none focus:border-indigo-500"
            >
              <option :value="20">20</option>
              <option :value="50">50</option>
              <option :value="100">100</option>
            </select>
          </div>
        </div>

        <div class="flex items-center gap-1.5">
          <span class="mr-2 font-medium">Page {{ page }} of {{ totalPages }}</span>
          <button type="button" class="btn-secondary px-2.5 py-1.5 text-xs" :disabled="page <= 1" @click="changePage(1)">
            First
          </button>
          <button type="button" class="btn-secondary px-3 py-1.5 text-xs" :disabled="page <= 1" @click="changePage(page - 1)">
            Previous
          </button>
          <button type="button" class="btn-secondary px-3 py-1.5 text-xs" :disabled="page >= totalPages" @click="changePage(page + 1)">
            Next
          </button>
          <button type="button" class="btn-secondary px-2.5 py-1.5 text-xs" :disabled="page >= totalPages" @click="changePage(totalPages)">
            Last
          </button>
        </div>
      </div>
    </div>

    <!-- Modals -->
    <RecordSaleModal v-model="showRecordModal" @saved="onSaleSaved" />
    <MarkPaidModal v-model="showMarkPaidModal" :sale="selectedSale" @paid="onSaleUpdated" />
    <UpdateDeliveryModal v-model="showDeliveryModal" :sale="selectedSale" @updated="onSaleUpdated" />
    <SaleDetailModal
      v-model="showDetailModal"
      :sale="selectedSale"
      @mark-paid="handleDetailMarkPaid"
      @update-delivery="handleDetailUpdateDelivery"
    />
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { CheckCircle2, Download, Eye, FileDown, Loader2, Plus, Search, Truck } from 'lucide-vue-next'
import api, { downloadCsv } from '@/services/api'
import { useToastStore } from '@/stores/toast'
import {
  extractErrorMessage,
  formatDateTime,
  formatNumber,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
} from '@/utils/formatters'
import { generateSaleInvoicePdf, generateSalesReportPdf } from '@/utils/pdfExport'
import EmptyState from '@/components/common/EmptyState.vue'
import LoadingSpinner from '@/components/common/LoadingSpinner.vue'
import PaymentMethodBadge from '@/components/common/PaymentMethodBadge.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import MarkPaidModal from '@/components/modals/MarkPaidModal.vue'
import RecordSaleModal from '@/components/modals/RecordSaleModal.vue'
import SaleDetailModal from '@/components/modals/SaleDetailModal.vue'
import UpdateDeliveryModal from '@/components/modals/UpdateDeliveryModal.vue'

const route = useRoute()
const toast = useToastStore()

const sales = ref([])
const customers = ref([])
const summary = ref(null)
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const totalPages = ref(1)
const loading = ref(true)
const exportingPdf = ref(false)
const exportingCsv = ref(false)

const showRecordModal = ref(false)
const showMarkPaidModal = ref(false)
const showDeliveryModal = ref(false)
const showDetailModal = ref(false)
const selectedSale = ref(null)

const deliveryPresets = [
  'Self Pickup',
  'In-House Driver',
  'Virak Buntham (VET)',
  'J&T Express',
  'GrabExpress',
  'Nham24',
  'CE Express',
  'Larryta',
  'Other',
]

const filters = reactive({
  search: '',
  customer_id: '',
  payment_method: '',
  has_discount: '',
  payment_status: '',
  delivery_by: '',
  delivery_status: '',
  date_from: '',
  date_to: '',
})

const hasActiveFilters = computed(() =>
  Boolean(
    filters.search ||
      filters.customer_id !== '' ||
      filters.payment_method ||
      filters.has_discount !== '' ||
      filters.payment_status ||
      filters.delivery_by ||
      filters.delivery_status ||
      filters.date_from ||
      filters.date_to
  )
)

const rangeStart = computed(() => (total.value === 0 ? 0 : (page.value - 1) * pageSize.value + 1))
const rangeEnd = computed(() => Math.min(page.value * pageSize.value, total.value))

const visiblePaymentBuckets = computed(() => {
  if (!summary.value?.by_payment_method) return []
  return summary.value.by_payment_method
})

function buildQueryParams(includePagination = true) {
  const params = {}
  if (includePagination) {
    params.page = page.value
    params.limit = pageSize.value
  }
  if (filters.search.trim()) params.search = filters.search.trim()
  if (filters.customer_id !== '') params.customer_id = Number(filters.customer_id)
  if (filters.payment_method) params.payment_method = filters.payment_method
  if (filters.has_discount === 'true') params.has_discount = true
  if (filters.has_discount === 'false') params.has_discount = false
  if (filters.payment_status) params.payment_status = filters.payment_status
  if (filters.delivery_by) params.delivery_by = filters.delivery_by
  if (filters.delivery_status) params.delivery_status = filters.delivery_status
  if (filters.date_from) params.date_from = filters.date_from
  if (filters.date_to) params.date_to = filters.date_to
  return params
}

async function fetchCustomers() {
  try {
    const { data } = await api.get('/api/customers')
    customers.value = data
  } catch {
    customers.value = []
  }
}

async function fetchSales() {
  loading.value = true
  try {
    const { data } = await api.get('/api/sales', { params: buildQueryParams(true) })
    sales.value = data.sales
    total.value = data.total
    totalPages.value = data.total_pages
    summary.value = data.summary
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load sales history.'))
  } finally {
    loading.value = false
  }
}

let searchDebounce = null
watch(
  () => filters.search,
  () => {
    clearTimeout(searchDebounce)
    searchDebounce = setTimeout(() => {
      page.value = 1
      fetchSales()
    }, 240)
  }
)

const initialized = ref(false)

watch(
  () => [
    filters.customer_id,
    filters.payment_method,
    filters.has_discount,
    filters.payment_status,
    filters.delivery_by,
    filters.delivery_status,
    filters.date_from,
    filters.date_to,
    pageSize.value,
  ],
  () => {
    if (!initialized.value) return
    page.value = 1
    fetchSales()
  }
)

watch(
  () => route.query,
  (q) => {
    if (!initialized.value) return
    if (typeof q.customer_id === 'string') filters.customer_id = q.customer_id
    if (typeof q.payment_method === 'string') filters.payment_method = q.payment_method
    if (q.new === '1') showRecordModal.value = true
  }
)

const standardPaymentMethods = ['ABA', 'Wing', 'ACLEDA', 'KHQR', 'Cash', 'Other']

function isMethodFilterActive(method) {
  if (!filters.payment_method) return false
  if (filters.payment_method === method) return true
  return !standardPaymentMethods.includes(method) && filters.payment_method === 'Other'
}

function toggleMethodFilter(method) {
  const targetValue = standardPaymentMethods.includes(method) ? method : 'Other'
  if (filters.payment_method === targetValue) {
    filters.payment_method = ''
  } else {
    filters.payment_method = targetValue
  }
}

function changePage(next) {
  page.value = next
  fetchSales()
}

function resetFilters() {
  filters.search = ''
  filters.customer_id = ''
  filters.payment_method = ''
  filters.has_discount = ''
  filters.payment_status = ''
  filters.delivery_by = ''
  filters.delivery_status = ''
  filters.date_from = ''
  filters.date_to = ''
  page.value = 1
  fetchSales()
}

function openMarkPaid(sale) {
  selectedSale.value = sale
  showMarkPaidModal.value = true
}

function openUpdateDelivery(sale) {
  selectedSale.value = sale
  showDeliveryModal.value = true
}

function openDetail(sale) {
  selectedSale.value = sale
  showDetailModal.value = true
}

function handleDetailMarkPaid(sale) {
  showDetailModal.value = false
  openMarkPaid(sale)
}

function handleDetailUpdateDelivery(sale) {
  showDetailModal.value = false
  openUpdateDelivery(sale)
}

function downloadInvoicePdf(sale) {
  generateSaleInvoicePdf(sale)
  toast.success(`Downloaded invoice ${sale.invoice_no}.pdf`)
}

async function exportSalesPdf() {
  if (exportingPdf.value) return
  exportingPdf.value = true
  try {
    const { data } = await api.get('/api/sales/report-data', { params: buildQueryParams(false) })
    const stamp = new Date().toISOString().slice(0, 10)
    generateSalesReportPdf({
      generatedAt: data.generated_at,
      appliedFilters: data.applied_filters,
      summary: data.summary,
      sales: data.sales,
      filename: `doudi-sales-payment-report-${stamp}.pdf`,
    })
    toast.success('Exported A4 Sales & Payment Report PDF.')
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to export Sales PDF report.'))
  } finally {
    exportingPdf.value = false
  }
}

async function exportSalesCsv() {
  if (exportingCsv.value) return
  exportingCsv.value = true
  try {
    const stamp = new Date().toISOString().slice(0, 10)
    await downloadCsv(
      '/api/reports/sales/csv',
      buildQueryParams(false),
      `doudi-sales-report-${stamp}.csv`
    )
    toast.success('Exported sales report to CSV.')
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to export sales CSV.'))
  } finally {
    exportingCsv.value = false
  }
}

function onSaleSaved() {
  fetchCustomers()
  fetchSales()
}

function onSaleUpdated() {
  fetchSales()
}

onMounted(async () => {
  if (typeof route.query.customer_id === 'string') {
    filters.customer_id = route.query.customer_id
  }
  if (typeof route.query.payment_method === 'string') {
    filters.payment_method = route.query.payment_method
  }
  if (route.query.new === '1') {
    showRecordModal.value = true
  }
  initialized.value = true
  await Promise.all([fetchCustomers(), fetchSales()])
})
</script>
