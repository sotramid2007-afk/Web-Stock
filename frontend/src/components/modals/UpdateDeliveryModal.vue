<template>
  <ModalDialog
    :model-value="modelValue"
    title="Update Delivery Status"
    :subtitle="sale ? `${sale.invoice_no} · ${sale.customer_name}` : ''"
    size="md"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <form v-if="sale" id="update-delivery-form" class="space-y-4" @submit.prevent="submitUpdate">
      <!-- Current Sale Strip -->
      <div class="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 p-3.5 flex items-center justify-between gap-3">
        <div class="min-w-0">
          <p class="text-xs text-slate-500 dark:text-slate-400">Customer</p>
          <p class="text-sm font-semibold text-slate-900 dark:text-white truncate">{{ sale.customer_name }}</p>
          <p v-if="sale.customer_phone" class="text-xs font-mono text-slate-500">{{ sale.customer_phone }}</p>
        </div>
        <div class="text-right shrink-0">
          <p class="text-xs text-slate-500 dark:text-slate-400 mb-1">Current Status</p>
          <StatusBadge :status="sale.delivery_status || 'pending'" />
        </div>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="form-label">Delivery By *</label>
          <select v-model="form.delivery_by" class="input-field text-xs">
            <option v-for="preset in deliveryPresets" :key="preset" :value="preset">
              {{ preset }}
            </option>
          </select>
        </div>

        <div>
          <label class="form-label">Delivery Status *</label>
          <select v-model="form.delivery_status" class="input-field text-xs">
            <option value="pending">Pending</option>
            <option value="shipped">Shipped</option>
            <option value="delivered">Delivered</option>
            <option value="picked_up">Picked Up</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>
      </div>

      <div v-if="form.delivery_by === 'Other'">
        <label class="form-label">Custom Courier Name</label>
        <input
          v-model="form.custom_delivery_by"
          type="text"
          placeholder="e.g., Kerry Express, Vireak Express..."
          class="input-field text-xs"
        />
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="form-label">
            {{
              form.delivery_by === 'In-House Driver'
                ? 'Driver Name / Phone'
                : form.delivery_by === 'Other'
                  ? 'Custom Courier Name / Contact'
                  : 'Driver / Courier Contact'
            }}
          </label>
          <input
            v-model="form.delivery_contact"
            type="text"
            placeholder="e.g., Dara (012 987 654)"
            class="input-field text-xs"
          />
        </div>

        <div>
          <label class="form-label">Tracking # / Waybill</label>
          <input
            v-model="form.delivery_tracking_no"
            type="text"
            placeholder="e.g., VET-2026-8841"
            class="input-field font-mono text-xs"
          />
        </div>
      </div>

      <div>
        <label class="form-label">Delivery Address</label>
        <textarea
          v-model="form.delivery_address"
          rows="2"
          placeholder="Street, Sangkat, Khan, City / Province..."
          class="input-field text-xs"
        />
      </div>

      <div v-if="form.delivery_status === 'delivered' || form.delivery_status === 'picked_up'">
        <label class="form-label">Delivered / Picked Up Date &amp; Time</label>
        <input
          v-model="form.delivered_at_local"
          type="datetime-local"
          class="input-field font-mono text-xs"
        />
        <p class="text-[11px] text-slate-400 mt-1">
          Leave auto-filled for current time or adjust to actual delivery timestamp.
        </p>
      </div>

      <div
        v-if="errorMsg"
        class="rounded-lg border border-rose-200 dark:border-rose-800 bg-rose-50 dark:bg-rose-500/10 px-3 py-2 text-xs text-rose-700 dark:text-rose-300"
      >
        {{ errorMsg }}
      </div>
    </form>

    <template #footer>
      <button type="button" class="btn-secondary" :disabled="saving" @click="emit('update:modelValue', false)">
        Cancel
      </button>
      <button
        v-if="sale && form.delivery_status !== 'delivered'"
        type="button"
        class="btn-emerald"
        :disabled="saving"
        @click="quickMarkDelivered"
      >
        <CheckCircle2 class="h-4 w-4" />
        Mark Delivered
      </button>
      <button type="submit" form="update-delivery-form" class="btn-primary" :disabled="saving">
        <Loader2 v-if="saving" class="h-4 w-4 animate-spin" />
        <Truck v-else class="h-4 w-4" />
        Save Delivery
      </button>
    </template>
  </ModalDialog>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import { CheckCircle2, Loader2, Truck } from 'lucide-vue-next'
import api from '@/services/api'
import { useToastStore } from '@/stores/toast'
import {
  extractErrorMessage,
  localDateTimeToIso,
  toLocalDateTimeInput,
} from '@/utils/formatters'
import ModalDialog from '@/components/common/ModalDialog.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  sale: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'updated'])

const toast = useToastStore()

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

const saving = ref(false)
const errorMsg = ref('')

const form = reactive({
  delivery_by: 'Self Pickup',
  custom_delivery_by: '',
  delivery_contact: '',
  delivery_tracking_no: '',
  delivery_address: '',
  delivery_status: 'pending',
  delivered_at_local: '',
})

watch(
  () => props.modelValue,
  (open) => {
    if (!open || !props.sale) return
    errorMsg.value = ''
    const existingBy = props.sale.delivery_by || 'Self Pickup'
    if (deliveryPresets.includes(existingBy)) {
      form.delivery_by = existingBy
      form.custom_delivery_by = ''
    } else {
      form.delivery_by = 'Other'
      form.custom_delivery_by = existingBy
    }
    form.delivery_contact = props.sale.delivery_contact || ''
    form.delivery_tracking_no = props.sale.delivery_tracking_no || ''
    form.delivery_address = props.sale.delivery_address || ''
    form.delivery_status = props.sale.delivery_status || 'pending'
    form.delivered_at_local = props.sale.delivered_at
      ? toLocalDateTimeInput(props.sale.delivered_at)
      : toLocalDateTimeInput()
  }
)

watch(
  () => form.delivery_by,
  (nextBy) => {
    if (nextBy === 'Self Pickup') {
      form.delivery_status = 'picked_up'
      if (!form.delivered_at_local) {
        form.delivered_at_local = toLocalDateTimeInput()
      }
    } else if (form.delivery_status === 'picked_up') {
      form.delivery_status = 'pending'
    }
  }
)

watch(
  () => form.delivery_status,
  (nextStatus) => {
    if ((nextStatus === 'delivered' || nextStatus === 'picked_up') && !form.delivered_at_local) {
      form.delivered_at_local = toLocalDateTimeInput()
    }
  }
)

async function quickMarkDelivered() {
  form.delivery_status = 'delivered'
  form.delivered_at_local = toLocalDateTimeInput()
  await submitUpdate()
}

async function submitUpdate() {
  if (saving.value || !props.sale) return
  saving.value = true
  errorMsg.value = ''
  try {
    const effectiveDeliveryBy =
      form.delivery_by === 'Other'
        ? form.custom_delivery_by.trim() || 'Other'
        : form.delivery_by

    const payload = {
      delivery_by: effectiveDeliveryBy,
      delivery_contact: form.delivery_contact.trim() || null,
      delivery_tracking_no: form.delivery_tracking_no.trim() || null,
      delivery_address: form.delivery_address.trim() || null,
      delivery_status: form.delivery_status,
    }
    if (form.delivery_status === 'delivered' || form.delivery_status === 'picked_up') {
      payload.delivered_at = form.delivered_at_local
        ? localDateTimeToIso(form.delivered_at_local)
        : null
    }
    const { data } = await api.patch(`/api/sales/${props.sale.id}/delivery`, payload)
    toast.success(`Updated delivery for ${data.invoice_no} (${data.delivery_by} · ${data.delivery_status}).`)
    emit('updated', data)
    emit('update:modelValue', false)
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, 'Failed to update delivery tracking.')
  } finally {
    saving.value = false
  }
}
</script>
