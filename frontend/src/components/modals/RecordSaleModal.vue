<template>
  <ModalDialog
    :model-value="modelValue"
    title="Record New Sale"
    subtitle="Automatically deducts stock, logs a Stock-Out entry, and tracks customer payment & discounts"
    size="xl"
    :close-on-backdrop="false"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <form id="record-sale-form" class="space-y-5" @submit.prevent="submitSale">
      <!-- 1. Customer Selection + Quick-Add -->
      <div class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 p-4 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <UserCheck class="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
            <h4 class="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
              Customer Information
            </h4>
          </div>
          <button
            type="button"
            class="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-semibold transition"
            :class="
              showQuickAdd
                ? 'bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200'
                : 'bg-indigo-50 dark:bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-100 dark:hover:bg-indigo-500/25'
            "
            @click="showQuickAdd = !showQuickAdd"
          >
            <UserPlus class="h-3.5 w-3.5" />
            {{ showQuickAdd ? 'Cancel Quick-Add' : 'Quick-Add Customer' }}
          </button>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-12 gap-3 items-center">
          <div class="sm:col-span-5">
            <div class="relative">
              <Search class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-slate-400" />
              <input
                v-model="customerSearch"
                type="text"
                placeholder="Filter customers by name or phone..."
                class="input-field pl-8 text-xs"
              />
            </div>
          </div>
          <div class="sm:col-span-7">
            <select v-model="form.customer_id" class="input-field text-sm">
              <option value="">Walk-in Customer (No profile)</option>
              <option
                v-for="cust in filteredCustomers"
                :key="cust.id"
                :value="String(cust.id)"
              >
                {{ cust.name }}{{ cust.phone ? ` · ${cust.phone}` : '' }}
              </option>
            </select>
          </div>
        </div>

        <!-- Inline Quick-Add Customer Form -->
        <div
          v-if="showQuickAdd"
          class="rounded-xl border border-indigo-200 dark:border-indigo-800/70 bg-white dark:bg-slate-900 p-3.5 space-y-3"
        >
          <p class="text-xs font-semibold text-indigo-700 dark:text-indigo-300">
            New Customer Profile
          </p>
          <div class="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <div>
              <label class="form-label">Name *</label>
              <input
                v-model="quickCustomer.name"
                type="text"
                placeholder="e.g., Sokha Dara"
                class="input-field text-xs"
              />
            </div>
            <div>
              <label class="form-label">Phone</label>
              <input
                v-model="quickCustomer.phone"
                type="text"
                placeholder="e.g., 012 345 678"
                class="input-field text-xs"
              />
            </div>
            <div>
              <label class="form-label">Address (Optional)</label>
              <input
                v-model="quickCustomer.address"
                type="text"
                placeholder="Phnom Penh"
                class="input-field text-xs"
              />
            </div>
          </div>
          <div class="flex items-center justify-between gap-2">
            <p v-if="quickCustomerError" class="text-xs text-rose-600 dark:text-rose-400">
              {{ quickCustomerError }}
            </p>
            <span v-else class="text-[11px] text-slate-400">Saved immediately and selected for this sale.</span>
            <button
              type="button"
              class="btn-primary px-3 py-1.5 text-xs"
              :disabled="savingCustomer || !quickCustomer.name.trim()"
              @click="saveQuickCustomer"
            >
              <Loader2 v-if="savingCustomer" class="h-3.5 w-3.5 animate-spin" />
              Save &amp; Select
            </button>
          </div>
        </div>
      </div>

      <!-- 2. Sale Items Builder -->
      <div class="space-y-3">
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <ShoppingBag class="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
            <h4 class="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
              Products Sold
            </h4>
          </div>
          <button
            type="button"
            class="btn-secondary px-2.5 py-1.5 text-xs"
            @click="addLine"
          >
            <Plus class="h-3.5 w-3.5" />
            Add Product
          </button>
        </div>

        <div class="space-y-2.5">
          <div
            v-for="(line, index) in form.lines"
            :key="line._key"
            class="rounded-xl border p-3 transition"
            :class="
              isLineOverStock(line)
                ? 'border-rose-300 dark:border-rose-800 bg-rose-50/40 dark:bg-rose-950/20'
                : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/60'
            "
          >
            <div class="grid grid-cols-1 sm:grid-cols-12 gap-2.5 items-end">
              <div class="sm:col-span-5">
                <label class="form-label">Product *</label>
                <select
                  v-model.number="line.item_id"
                  class="input-field text-xs"
                  required
                  @change="onSelectItem(line)"
                >
                  <option :value="null" disabled>Select a stock item...</option>
                  <option
                    v-for="it in availableItems"
                    :key="it.id"
                    :value="it.id"
                    :disabled="it.quantity <= 0"
                  >
                    [{{ it.sku }}] {{ it.name }} ({{ it.quantity }} {{ it.unit }} left · {{ formatCurrency(it.selling_price) }})
                  </option>
                </select>
              </div>

              <div class="sm:col-span-2">
                <label class="form-label">Qty *</label>
                <input
                  v-model.number="line.quantity"
                  type="number"
                  min="1"
                  :max="getItemById(line.item_id)?.quantity || undefined"
                  step="1"
                  class="input-field font-mono text-xs"
                  :class="{ 'input-error': isLineOverStock(line) }"
                  required
                />
              </div>

              <div class="sm:col-span-2">
                <label class="form-label">Unit Price ($)</label>
                <input
                  v-model.number="line.unit_price"
                  type="number"
                  min="0"
                  step="0.01"
                  class="input-field font-mono text-xs"
                  required
                />
              </div>

              <div class="sm:col-span-2 text-right">
                <label class="form-label">Line Total</label>
                <div class="min-h-[38px] flex flex-col items-end justify-center font-mono">
                  <p class="font-bold text-sm text-slate-900 dark:text-white leading-tight">
                    {{ formatPrimaryCurrency(computeLineTotal(line)) }}
                  </p>
                  <p v-if="formatSecondaryCurrency(computeLineTotal(line))" class="text-[10px] text-slate-500 dark:text-slate-400">
                    {{ formatSecondaryCurrency(computeLineTotal(line)) }}
                  </p>
                </div>
              </div>

              <div class="sm:col-span-1 flex justify-end">
                <button
                  type="button"
                  class="h-[38px] w-[38px] inline-flex items-center justify-center rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-500/15 transition disabled:opacity-30"
                  :disabled="form.lines.length <= 1"
                  title="Remove product line"
                  @click="removeLine(index)"
                >
                  <Trash2 class="h-4 w-4" />
                </button>
              </div>
            </div>

            <!-- Live Stock Availability Strip -->
            <div v-if="getItemById(line.item_id)" class="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px]">
              <span class="text-slate-500 dark:text-slate-400">
                Available stock:
                <strong class="font-mono text-slate-800 dark:text-slate-200">
                  {{ getItemById(line.item_id).quantity }} {{ getItemById(line.item_id).unit }}
                </strong>
                <span v-if="totalRequestedForItem(line.item_id) <= getItemById(line.item_id).quantity" class="ml-2 text-emerald-600 dark:text-emerald-400">
                  → Remaining after sale:
                  <strong class="font-mono">
                    {{ getItemById(line.item_id).quantity - totalRequestedForItem(line.item_id) }}
                    {{ getItemById(line.item_id).unit }}
                  </strong>
                </span>
              </span>
              <span
                v-if="isLineOverStock(line)"
                class="font-semibold text-rose-600 dark:text-rose-400 flex items-center gap-1"
              >
                <AlertCircle class="h-3.5 w-3.5" />
                Exceeds available stock ({{ totalRequestedForItem(line.item_id) }} requested vs {{ getItemById(line.item_id).quantity }} available)
              </span>
            </div>
          </div>
        </div>
      </div>

      <!-- 3. Discount Toggle & Live Calculation -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div class="lg:col-span-7 rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 p-4 space-y-3.5">
          <div class="flex items-center justify-between gap-3">
            <div class="flex items-center gap-2">
              <Percent class="h-4 w-4 text-amber-600 dark:text-amber-400" />
              <div>
                <h4 class="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
                  Has Discount?
                </h4>
                <p class="text-[11px] text-slate-500 dark:text-slate-400">
                  Toggle to apply percentage or fixed discount
                </p>
              </div>
            </div>

            <!-- Yes / No Segmented Toggle -->
            <div class="inline-flex rounded-lg bg-slate-200/80 dark:bg-slate-800 p-0.5 text-xs font-semibold">
              <button
                type="button"
                class="rounded-md px-3 py-1 transition"
                :class="!form.has_discount ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
                @click="toggleDiscount(false)"
              >
                No
              </button>
              <button
                type="button"
                class="rounded-md px-3 py-1 transition"
                :class="form.has_discount ? 'bg-amber-500 text-white shadow-sm' : 'text-slate-500'"
                @click="toggleDiscount(true)"
              >
                Yes
              </button>
            </div>
          </div>

          <div v-if="form.has_discount" class="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
            <div>
              <label class="form-label">Discount Type</label>
              <div class="grid grid-cols-2 rounded-lg bg-slate-200/70 dark:bg-slate-800 p-0.5 text-xs font-semibold">
                <button
                  type="button"
                  class="rounded-md py-1.5 transition"
                  :class="form.discount_type === 'percent' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
                  @click="form.discount_type = 'percent'"
                >
                  Percentage (%)
                </button>
                <button
                  type="button"
                  class="rounded-md py-1.5 transition"
                  :class="form.discount_type === 'fixed' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
                  @click="form.discount_type = 'fixed'"
                >
                  Fixed ($)
                </button>
              </div>
            </div>

            <div>
              <label class="form-label">
                {{ form.discount_type === 'percent' ? 'Discount Percent (0–100%)' : 'Fixed Discount ($)' }}
              </label>
              <input
                v-model.number="form.discount_value"
                type="number"
                min="0"
                :max="form.discount_type === 'percent' ? 100 : undefined"
                step="0.01"
                class="input-field font-mono text-sm"
                :placeholder="form.discount_type === 'percent' ? 'e.g. 10' : 'e.g. 25.00'"
              />
            </div>
          </div>
          <p
            v-if="form.has_discount && rawDiscountExceedsSubtotal"
            class="text-[11px] text-amber-600 dark:text-amber-400"
          >
            Discount exceeds subtotal and is automatically capped so final total never drops below $0.00.
          </p>
        </div>

        <!-- Live Calculation Summary -->
        <div class="lg:col-span-5 rounded-xl border border-indigo-200/80 dark:border-indigo-800/70 bg-indigo-50/50 dark:bg-indigo-950/25 p-4 flex flex-col justify-between space-y-2">
          <div class="space-y-1.5 text-sm">
            <div class="flex items-center justify-between text-slate-600 dark:text-slate-300">
              <span>Subtotal</span>
              <span class="font-mono font-semibold">{{ formatPrimaryCurrency(subtotal) }}</span>
            </div>
            <div class="flex items-center justify-between text-slate-600 dark:text-slate-300">
              <span>
                Discount
                <span v-if="form.has_discount && computedDiscountAmount > 0 && form.discount_type === 'percent'" class="text-xs text-amber-600 dark:text-amber-400 font-semibold">
                  ({{ Math.min(100, Math.max(0, Number(form.discount_value || 0))) }}%)
                </span>
              </span>
              <span
                class="font-mono font-semibold"
                :class="computedDiscountAmount > 0 ? 'text-amber-600 dark:text-amber-400' : 'text-slate-400'"
              >
                -{{ formatPrimaryCurrency(computedDiscountAmount) }}
              </span>
            </div>
            <div class="flex items-center justify-between text-slate-600 dark:text-slate-300">
              <span>
                Delivery Fee
                <span
                  v-if="form.delivery_by !== 'Self Pickup' && form.delivery_fee_paid_by === 'shop_free'"
                  class="ml-1 rounded bg-emerald-100 dark:bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-bold text-emerald-700 dark:text-emerald-300"
                >
                  FREE
                </span>
              </span>
              <span class="font-mono font-semibold">
                <template v-if="form.delivery_by === 'Self Pickup'">
                  <span class="text-slate-400">{{ formatPrimaryCurrency(0) }}</span>
                </template>
                <template v-else-if="form.delivery_fee_paid_by === 'shop_free'">
                  <span class="text-emerald-600 dark:text-emerald-400">Free</span>
                </template>
                <template v-else>
                  +{{ formatPrimaryCurrency(customerDeliveryCharge) }}
                </template>
              </span>
            </div>
          </div>

          <div class="pt-2.5 border-t border-indigo-200/80 dark:border-indigo-800/70 flex items-end justify-between gap-2">
            <div>
              <span class="text-xs font-bold uppercase tracking-wider text-indigo-700 dark:text-indigo-300">
                Grand Total
              </span>
              <p class="text-[10px] font-mono text-slate-500 dark:text-slate-400">
                Rate: $1 = {{ formatKhr(1) }}
              </p>
            </div>
            <div class="text-right">
              <p class="text-2xl font-bold font-mono text-indigo-700 dark:text-indigo-300 leading-tight">
                {{ formatPrimaryCurrency(finalTotal) }}
              </p>
              <p
                v-if="formatSecondaryCurrency(finalTotal)"
                class="text-xs font-mono font-semibold text-indigo-600/80 dark:text-indigo-400 mt-0.5"
              >
                {{ formatSecondaryCurrency(finalTotal) }}
              </p>
            </div>
          </div>
        </div>
      </div>

      <!-- 4. Delivery Tracking ("Delivery By") Section -->
      <div class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 p-4 space-y-3.5">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <Truck class="h-4 w-4 text-sky-600 dark:text-sky-400" />
            <h4 class="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
              Delivery ("Delivery By")
            </h4>
          </div>
          <span
            v-if="form.delivery_by === 'Self Pickup'"
            class="inline-flex items-center gap-1 rounded-full bg-teal-50 dark:bg-teal-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-teal-700 dark:text-teal-300"
          >
            In-Store Pickup · Auto-marked Picked Up
          </span>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-12 gap-3 items-end">
          <div :class="form.delivery_by === 'Self Pickup' ? 'sm:col-span-12' : 'sm:col-span-6'">
            <label class="form-label">Delivery By *</label>
            <select v-model="form.delivery_by" class="input-field text-sm">
              <option v-for="preset in deliveryPresets" :key="preset" :value="preset">
                {{ preset }}
              </option>
            </select>
          </div>

          <div v-if="form.delivery_by !== 'Self Pickup'" class="sm:col-span-6">
            <label class="form-label">Delivery Status</label>
            <select v-model="form.delivery_status" class="input-field text-sm">
              <option value="pending">Pending</option>
              <option value="shipped">Shipped</option>
              <option value="delivered">Delivered</option>
            </select>
          </div>
        </div>

        <!-- Extra Delivery Inputs (shown only when delivery_by != 'Self Pickup') -->
        <div v-if="form.delivery_by !== 'Self Pickup'" class="space-y-3 pt-1">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label class="form-label">
                {{
                  form.delivery_by === 'In-House Driver'
                    ? 'Driver Name / Phone'
                    : form.delivery_by === 'Other'
                      ? 'Custom Courier Name / Contact'
                      : 'Courier Contact / Branch (Optional)'
                }}
              </label>
              <input
                v-model="form.delivery_contact"
                type="text"
                :placeholder="
                  form.delivery_by === 'In-House Driver'
                    ? 'e.g., Sokha · 012 998 877'
                    : form.delivery_by === 'Other'
                      ? 'e.g., Vireak Express · 096 111 222'
                      : 'Optional driver or branch phone...'
                "
                class="input-field text-xs"
              />
            </div>

            <div>
              <label class="form-label">Tracking # / Waybill</label>
              <input
                v-model="form.delivery_tracking_no"
                type="text"
                placeholder="e.g., VET-2026-99401"
                class="input-field font-mono text-xs"
              />
            </div>
          </div>

          <div>
            <label class="form-label">Delivery Address</label>
            <textarea
              v-model="form.delivery_address"
              rows="2"
              placeholder="Auto-filled from customer address if available; editable per sale..."
              class="input-field text-xs"
              @input="addressManuallyEdited = true"
            />
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 items-end">
            <div>
              <label class="form-label">
                Delivery Fee (USD)
                <span v-if="Number(form.delivery_fee) > 0" class="normal-case font-mono text-slate-400 ml-1">
                  ≈ {{ formatKhr(form.delivery_fee) }}
                </span>
              </label>
              <input
                v-model.number="form.delivery_fee"
                type="number"
                min="0"
                step="0.01"
                placeholder="0.00"
                class="input-field font-mono text-sm"
              />
            </div>

            <div>
              <label class="form-label">Delivery Fee Paid By</label>
              <div class="grid grid-cols-2 rounded-lg bg-slate-200/70 dark:bg-slate-800 p-0.5 text-xs font-semibold h-[38px]">
                <button
                  type="button"
                  class="rounded-md transition"
                  :class="form.delivery_fee_paid_by === 'customer' ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-white shadow-sm' : 'text-slate-500'"
                  @click="form.delivery_fee_paid_by = 'customer'"
                >
                  Customer (+Total)
                </button>
                <button
                  type="button"
                  class="rounded-md transition"
                  :class="form.delivery_fee_paid_by === 'shop_free' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-500'"
                  @click="form.delivery_fee_paid_by = 'shop_free'"
                >
                  Free Delivery
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 5. Payment Details Section -->
      <div class="rounded-xl border border-slate-200/80 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-800/40 p-4 space-y-4">
        <div class="flex items-center gap-2">
          <CreditCard class="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
          <h4 class="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
            Payment Details
          </h4>
        </div>

        <!-- Payment Method Quick Buttons -->
        <div>
          <label class="form-label">Payment Method *</label>
          <div class="grid grid-cols-3 sm:grid-cols-6 gap-2">
            <button
              v-for="pm in paymentMethods"
              :key="pm.value"
              type="button"
              class="rounded-xl border py-2 px-2 text-xs font-bold transition text-center"
              :class="
                form.payment_method_choice === pm.value
                  ? pm.activeClass
                  : 'border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800'
              "
              @click="form.payment_method_choice = pm.value"
            >
              {{ pm.label }}
            </button>
          </div>
          <div v-if="form.payment_method_choice === 'Other'" class="mt-2.5">
            <input
              v-model="form.custom_payment_method"
              type="text"
              placeholder="Specify payment method (e.g., Sathapana, Prince Bank, Bank Transfer)..."
              class="input-field text-xs"
            />
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <!-- Payment Status -->
          <div>
            <label class="form-label">Payment Status *</label>
            <select v-model="form.payment_status" class="input-field text-sm">
              <option value="paid">Paid</option>
              <option value="unpaid">Unpaid</option>
              <option value="partial">Partial</option>
            </select>
          </div>

          <!-- Paid Date & Time -->
          <div>
            <label class="form-label">
              Paid Date &amp; Time
              <span v-if="form.payment_status === 'paid'" class="text-emerald-600 normal-case">(auto-filled)</span>
            </label>
            <input
              v-model="form.paid_at_local"
              type="datetime-local"
              class="input-field font-mono text-xs"
              :disabled="form.payment_status === 'unpaid'"
            />
          </div>

          <!-- Payment Reference / Slip ID -->
          <div>
            <label class="form-label">Transfer Ref / Slip ID</label>
            <input
              v-model="form.payment_reference"
              type="text"
              placeholder="e.g., ABA-8849201"
              class="input-field font-mono text-xs"
            />
          </div>
        </div>

        <!-- Note -->
        <div>
          <label class="form-label">Order / Delivery Note (Optional)</label>
          <textarea
            v-model="form.note"
            rows="2"
            placeholder="Delivery address, warranty terms, or transfer remarks..."
            class="input-field text-xs"
          />
        </div>
      </div>

      <div
        v-if="formError"
        class="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300"
      >
        {{ formError }}
      </div>
    </form>

    <template #footer>
      <button
        type="button"
        class="btn-secondary"
        :disabled="submitting"
        @click="emit('update:modelValue', false)"
      >
        Cancel
      </button>
      <button
        type="submit"
        form="record-sale-form"
        class="btn-emerald"
        :disabled="submitting || hasStockError || !hasValidLines"
      >
        <Loader2 v-if="submitting" class="h-4 w-4 animate-spin" />
        <CheckCircle2 v-else class="h-4 w-4" />
        Complete Sale ({{ formatCurrency(finalTotal) }})
      </button>
    </template>
  </ModalDialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import {
  AlertCircle,
  CheckCircle2,
  CreditCard,
  Loader2,
  Percent,
  Plus,
  Search,
  ShoppingBag,
  Trash2,
  Truck,
  UserCheck,
  UserPlus,
} from 'lucide-vue-next'
import api from '@/services/api'
import { useInventoryStore } from '@/stores/inventory'
import { useToastStore } from '@/stores/toast'
import {
  extractErrorMessage,
  formatCurrency,
  formatKhr,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
  localDateTimeToIso,
  toLocalDateTimeInput,
} from '@/utils/formatters'
import ModalDialog from '@/components/common/ModalDialog.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  preselectedItem: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'saved'])

const inventory = useInventoryStore()
const toast = useToastStore()

const customers = ref([])
const availableItems = ref([])
const customerSearch = ref('')
const submitting = ref(false)
const formError = ref('')

const showQuickAdd = ref(false)
const savingCustomer = ref(false)
const quickCustomerError = ref('')
const quickCustomer = reactive({
  name: '',
  phone: '',
  address: '',
})

let lineKeySeq = 1
function createLine(item = null) {
  return {
    _key: lineKeySeq++,
    item_id: item?.id ?? null,
    quantity: 1,
    unit_price: item ? Number(item.selling_price) : 0,
  }
}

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

const form = reactive({
  customer_id: '',
  lines: [createLine()],
  has_discount: false,
  discount_type: 'percent',
  discount_value: 0,
  delivery_by: 'Self Pickup',
  delivery_contact: '',
  delivery_tracking_no: '',
  delivery_address: '',
  delivery_fee: 0,
  delivery_fee_paid_by: 'customer',
  delivery_status: 'picked_up',
  payment_method_choice: 'ABA',
  custom_payment_method: '',
  payment_status: 'paid',
  paid_at_local: toLocalDateTimeInput(),
  payment_reference: '',
  note: '',
})
const addressManuallyEdited = ref(false)

const paymentMethods = [
  {
    value: 'ABA',
    label: 'ABA',
    activeClass: 'border-sky-500 bg-sky-50 text-sky-800 dark:bg-sky-500/20 dark:text-sky-300 ring-1 ring-sky-500',
  },
  {
    value: 'Wing',
    label: 'Wing',
    activeClass: 'border-lime-500 bg-lime-50 text-lime-800 dark:bg-lime-500/20 dark:text-lime-300 ring-1 ring-lime-500',
  },
  {
    value: 'ACLEDA',
    label: 'ACLEDA',
    activeClass: 'border-amber-500 bg-amber-50 text-amber-800 dark:bg-amber-500/20 dark:text-amber-300 ring-1 ring-amber-500',
  },
  {
    value: 'KHQR',
    label: 'KHQR',
    activeClass: 'border-rose-500 bg-rose-50 text-rose-800 dark:bg-rose-500/20 dark:text-rose-300 ring-1 ring-rose-500',
  },
  {
    value: 'Cash',
    label: 'Cash',
    activeClass: 'border-emerald-500 bg-emerald-50 text-emerald-800 dark:bg-emerald-500/20 dark:text-emerald-300 ring-1 ring-emerald-500',
  },
  {
    value: 'Other',
    label: 'Other',
    activeClass: 'border-violet-500 bg-violet-50 text-violet-800 dark:bg-violet-500/20 dark:text-violet-300 ring-1 ring-violet-500',
  },
]

const filteredCustomers = computed(() => {
  const q = customerSearch.value.trim().toLowerCase()
  if (!q) return customers.value
  return customers.value.filter(
    (c) =>
      c.name.toLowerCase().includes(q) ||
      (c.phone && c.phone.toLowerCase().includes(q))
  )
})

function getItemById(id) {
  return availableItems.value.find((i) => i.id === id) || null
}

function onSelectItem(line) {
  const item = getItemById(line.item_id)
  if (item) {
    line.unit_price = Number(item.selling_price)
    if (!line.quantity || line.quantity < 1) {
      line.quantity = 1
    }
  }
}

function addLine() {
  form.lines.push(createLine())
}

function removeLine(idx) {
  if (form.lines.length > 1) {
    form.lines.splice(idx, 1)
  }
}

function totalRequestedForItem(itemId) {
  if (!itemId) return 0
  return form.lines
    .filter((l) => l.item_id === itemId)
    .reduce((sum, l) => sum + Math.max(0, Number(l.quantity || 0)), 0)
}

function isLineOverStock(line) {
  const item = getItemById(line.item_id)
  if (!item) return false
  return totalRequestedForItem(line.item_id) > item.quantity
}

function computeLineTotal(line) {
  const qty = Math.max(0, Number(line.quantity || 0))
  const price = Math.max(0, Number(line.unit_price || 0))
  return Math.round(qty * price * 100) / 100
}

const subtotal = computed(() =>
  Math.round(form.lines.reduce((acc, line) => acc + computeLineTotal(line), 0) * 100) / 100
)

const rawDiscountAmount = computed(() => {
  if (!form.has_discount) return 0
  const val = Math.max(0, Number(form.discount_value || 0))
  if (form.discount_type === 'percent') {
    const pct = Math.min(100, val)
    return Math.round(subtotal.value * (pct / 100) * 100) / 100
  }
  return Math.round(val * 100) / 100
})

const rawDiscountExceedsSubtotal = computed(
  () => form.has_discount && form.discount_type === 'fixed' && Number(form.discount_value || 0) > subtotal.value
)

const computedDiscountAmount = computed(() =>
  Math.min(rawDiscountAmount.value, subtotal.value)
)

const customerDeliveryCharge = computed(() => {
  if (form.delivery_by === 'Self Pickup' || form.delivery_fee_paid_by === 'shop_free') {
    return 0
  }
  return Math.max(0, Math.round(Number(form.delivery_fee || 0) * 100) / 100)
})

const finalTotal = computed(() =>
  Math.max(
    0,
    Math.round((subtotal.value - computedDiscountAmount.value + customerDeliveryCharge.value) * 100) / 100
  )
)

const hasStockError = computed(() => form.lines.some((l) => isLineOverStock(l)))

const hasValidLines = computed(
  () =>
    form.lines.length > 0 &&
    form.lines.every(
      (l) => l.item_id && Number.isInteger(Number(l.quantity)) && Number(l.quantity) > 0 && Number(l.unit_price) >= 0
    )
)

function toggleDiscount(enabled) {
  form.has_discount = enabled
  if (!enabled) {
    form.discount_value = 0
  } else if (!form.discount_type || form.discount_type === 'none') {
    form.discount_type = 'percent'
  }
}

watch(
  () => form.payment_status,
  (status) => {
    if (status === 'paid' && !form.paid_at_local) {
      form.paid_at_local = toLocalDateTimeInput()
    } else if (status === 'unpaid') {
      form.paid_at_local = ''
    }
  }
)

watch(
  () => form.customer_id,
  (custId) => {
    if (addressManuallyEdited.value) return
    if (!custId) {
      form.delivery_address = ''
      return
    }
    const match = customers.value.find((c) => String(c.id) === String(custId))
    form.delivery_address = match?.address || ''
  }
)

watch(
  () => form.delivery_by,
  (method) => {
    if (method === 'Self Pickup') {
      form.delivery_fee = 0
      form.delivery_fee_paid_by = 'customer'
      form.delivery_status = 'picked_up'
    } else {
      if (form.delivery_status === 'picked_up' || !form.delivery_status) {
        form.delivery_status = 'pending'
      }
      if (!form.delivery_address && form.customer_id) {
        const match = customers.value.find((c) => String(c.id) === String(form.customer_id))
        if (match?.address) {
          form.delivery_address = match.address
        }
      }
    }
  }
)

async function loadOptions() {
  try {
    const [custRes, itemsRes] = await Promise.all([
      api.get('/api/customers'),
      api.get('/api/items', { params: { page_size: 200, sort_by: 'name', sort_dir: 'asc' } }),
    ])
    customers.value = custRes.data
    availableItems.value = itemsRes.data.items
  } catch (err) {
    toast.error(extractErrorMessage(err, 'Failed to load customers or stock items.'))
  }
}

watch(
  () => props.modelValue,
  async (open) => {
    if (!open) return
    formError.value = ''
    customerSearch.value = ''
    showQuickAdd.value = false
    quickCustomer.name = ''
    quickCustomer.phone = ''
    quickCustomer.address = ''
    quickCustomerError.value = ''

    form.customer_id = ''
    form.has_discount = false
    form.discount_type = 'percent'
    form.discount_value = 0
    form.delivery_by = 'Self Pickup'
    form.delivery_contact = ''
    form.delivery_tracking_no = ''
    form.delivery_address = ''
    addressManuallyEdited.value = false
    form.delivery_fee = 0
    form.delivery_fee_paid_by = 'customer'
    form.delivery_status = 'picked_up'
    form.payment_method_choice = 'ABA'
    form.custom_payment_method = ''
    form.payment_status = 'paid'
    form.paid_at_local = toLocalDateTimeInput()
    form.payment_reference = ''
    form.note = ''

    await loadOptions()

    if (props.preselectedItem) {
      const fresh = getItemById(props.preselectedItem.id) || props.preselectedItem
      form.lines = [createLine(fresh)]
    } else {
      const firstInStock = availableItems.value.find((i) => i.quantity > 0)
      form.lines = [createLine(firstInStock || null)]
    }
  }
)

async function saveQuickCustomer() {
  if (savingCustomer.value || !quickCustomer.name.trim()) return
  quickCustomerError.value = ''
  savingCustomer.value = true
  try {
    const { data } = await api.post('/api/customers', {
      name: quickCustomer.name.trim(),
      phone: quickCustomer.phone.trim() || null,
      address: quickCustomer.address.trim() || null,
    })
    customers.value = [data, ...customers.value]
    addressManuallyEdited.value = false
    form.customer_id = String(data.id)
    form.delivery_address = data.address || ''
    showQuickAdd.value = false
    quickCustomer.name = ''
    quickCustomer.phone = ''
    quickCustomer.address = ''
    toast.success(`Customer '${data.name}' added and selected.`)
  } catch (err) {
    quickCustomerError.value = extractErrorMessage(err, 'Failed to add customer.')
  } finally {
    savingCustomer.value = false
  }
}

async function submitSale() {
  if (submitting.value) return
  formError.value = ''

  if (!hasValidLines.value) {
    formError.value = 'Please select at least one product with a valid quantity.'
    return
  }
  if (hasStockError.value) {
    formError.value = 'One or more products exceed available stock.'
    return
  }

  const effectiveMethod =
    form.payment_method_choice === 'Other'
      ? form.custom_payment_method.trim() || 'Other'
      : form.payment_method_choice

  submitting.value = true
  try {
    const payload = {
      customer_id: form.customer_id ? Number(form.customer_id) : null,
      items: form.lines.map((l) => ({
        item_id: Number(l.item_id),
        quantity: Number(l.quantity),
        unit_price: Number(l.unit_price).toFixed(2),
      })),
      has_discount: form.has_discount,
      discount_type: form.has_discount ? form.discount_type : 'none',
      discount_value: form.has_discount ? Number(form.discount_value || 0).toFixed(2) : '0.00',
      payment_method: effectiveMethod,
      payment_status: form.payment_status,
      paid_at: form.payment_status !== 'unpaid' && form.paid_at_local
        ? localDateTimeToIso(form.paid_at_local)
        : null,
      payment_reference: form.payment_reference.trim() || null,
      delivery_by: form.delivery_by,
      delivery_contact: form.delivery_by !== 'Self Pickup' ? (form.delivery_contact.trim() || null) : null,
      delivery_tracking_no: form.delivery_by !== 'Self Pickup' ? (form.delivery_tracking_no.trim() || null) : null,
      delivery_address: form.delivery_by !== 'Self Pickup' ? (form.delivery_address.trim() || null) : null,
      delivery_fee: form.delivery_by !== 'Self Pickup' ? Number(form.delivery_fee || 0).toFixed(2) : '0.00',
      delivery_fee_paid_by: form.delivery_by !== 'Self Pickup' ? form.delivery_fee_paid_by : 'customer',
      delivery_status: form.delivery_by === 'Self Pickup' ? 'picked_up' : form.delivery_status,
      note: form.note.trim() || null,
    }

    const { data } = await api.post('/api/sales', payload)
    toast.success(`Sale ${data.invoice_no} recorded (${formatCurrency(data.total_amount)} via ${data.payment_method}).`)
    inventory.fetchAlertBadge()
    emit('saved', data)
    emit('update:modelValue', false)
  } catch (err) {
    formError.value = extractErrorMessage(err, 'Failed to record sale.')
  } finally {
    submitting.value = false
  }
}
</script>
