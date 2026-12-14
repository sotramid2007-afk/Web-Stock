<template>
  <ModalDialog
    :model-value="modelValue"
    title="Mark Sale as Paid"
    :subtitle="sale ? `${sale.invoice_no} · ${sale.customer_name}` : ''"
    size="md"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <form v-if="sale" id="mark-paid-form" class="space-y-4" @submit.prevent="submitMarkPaid">
      <!-- Sale Summary Banner -->
      <div class="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 p-3.5 flex items-center justify-between">
        <div>
          <p class="text-xs text-slate-500 dark:text-slate-400">Customer</p>
          <p class="text-sm font-semibold text-slate-900 dark:text-white">{{ sale.customer_name }}</p>
          <p v-if="sale.customer_phone" class="text-xs font-mono text-slate-500">{{ sale.customer_phone }}</p>
        </div>
        <div class="text-right">
          <p class="text-xs text-slate-500 dark:text-slate-400">Amount Due</p>
          <p class="text-xl font-bold font-mono text-emerald-600 dark:text-emerald-400">
            {{ formatPrimaryCurrency(sale.total_amount) }}
          </p>
          <p
            v-if="formatSecondaryCurrency(sale.total_amount)"
            class="text-xs font-mono font-semibold text-emerald-600/80 dark:text-emerald-400/80"
          >
            {{ formatSecondaryCurrency(sale.total_amount) }}
          </p>
        </div>
      </div>

      <!-- Payment Method -->
      <div>
        <label class="form-label">Payment Method *</label>
        <div class="grid grid-cols-3 gap-2">
          <button
            v-for="pm in paymentMethods"
            :key="pm"
            type="button"
            class="rounded-xl border py-2 text-xs font-bold transition"
            :class="
              form.payment_method_choice === pm
                ? 'border-emerald-500 bg-emerald-50 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300 ring-1 ring-emerald-500'
                : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800'
            "
            @click="form.payment_method_choice = pm"
          >
            {{ pm }}
          </button>
        </div>
        <input
          v-if="form.payment_method_choice === 'Other'"
          v-model="form.custom_payment_method"
          type="text"
          placeholder="Custom bank or method..."
          class="input-field mt-2 text-xs"
        />
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label class="form-label">Paid Date &amp; Time *</label>
          <input
            v-model="form.paid_at_local"
            type="datetime-local"
            class="input-field font-mono text-xs"
            required
          />
        </div>
        <div>
          <label class="form-label">Transfer Ref / Slip ID</label>
          <input
            v-model="form.payment_reference"
            type="text"
            placeholder="e.g., ABA-992014"
            class="input-field font-mono text-xs"
          />
        </div>
      </div>

      <div>
        <label class="form-label">Payment Note (Optional)</label>
        <input
          v-model="form.note"
          type="text"
          placeholder="Optional payment confirmation note..."
          class="input-field text-xs"
        />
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
      <button type="submit" form="mark-paid-form" class="btn-emerald" :disabled="saving">
        <Loader2 v-if="saving" class="h-4 w-4 animate-spin" />
        <CheckCircle2 v-else class="h-4 w-4" />
        Confirm Payment
      </button>
    </template>
  </ModalDialog>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import { CheckCircle2, Loader2 } from 'lucide-vue-next'
import api from '@/services/api'
import { useToastStore } from '@/stores/toast'
import {
  extractErrorMessage,
  formatPrimaryCurrency,
  formatSecondaryCurrency,
  localDateTimeToIso,
  toLocalDateTimeInput,
} from '@/utils/formatters'
import ModalDialog from '@/components/common/ModalDialog.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  sale: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'paid'])

const toast = useToastStore()
const paymentMethods = ['ABA', 'Wing', 'ACLEDA', 'KHQR', 'Cash', 'Other']

const saving = ref(false)
const errorMsg = ref('')

const form = reactive({
  payment_method_choice: 'ABA',
  custom_payment_method: '',
  paid_at_local: toLocalDateTimeInput(),
  payment_reference: '',
  note: '',
})

watch(
  () => props.modelValue,
  (open) => {
    if (!open || !props.sale) return
    errorMsg.value = ''
    const existing = props.sale.payment_method || 'ABA'
    if (paymentMethods.includes(existing)) {
      form.payment_method_choice = existing
      form.custom_payment_method = ''
    } else {
      form.payment_method_choice = 'Other'
      form.custom_payment_method = existing
    }
    form.paid_at_local = toLocalDateTimeInput()
    form.payment_reference = props.sale.payment_reference || ''
    form.note = props.sale.note || ''
  }
)

async function submitMarkPaid() {
  if (saving.value || !props.sale) return
  saving.value = true
  errorMsg.value = ''
  try {
    const method =
      form.payment_method_choice === 'Other'
        ? form.custom_payment_method.trim() || 'Other'
        : form.payment_method_choice

    const { data } = await api.patch(`/api/sales/${props.sale.id}/pay`, {
      payment_method: method,
      payment_reference: form.payment_reference.trim() || null,
      paid_at: localDateTimeToIso(form.paid_at_local),
      payment_status: 'paid',
      note: form.note.trim() || null,
    })
    toast.success(`Invoice ${data.invoice_no} marked as Paid via ${data.payment_method}.`)
    emit('paid', data)
    emit('update:modelValue', false)
  } catch (err) {
    errorMsg.value = extractErrorMessage(err, 'Failed to update payment status.')
  } finally {
    saving.value = false
  }
}
</script>
