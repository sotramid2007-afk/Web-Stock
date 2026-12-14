import { currencyState } from '../stores/currency.js'

export function formatUsd(value) {
  const num = Number(value ?? 0)
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Number.isFinite(num) ? num : 0)
}

export function usdToKhr(value, rate = currencyState.rate) {
  const num = Number(value ?? 0)
  const effectiveRate = Number.isFinite(Number(rate)) && Number(rate) > 0 ? Number(rate) : 4100
  if (!Number.isFinite(num)) return 0
  return Math.round(num * effectiveRate)
}

export function formatKhr(value, { pdfSafe = false, rate = currencyState.rate } = {}) {
  const riel = usdToKhr(value, rate)
  const formatted = new Intl.NumberFormat('en-US', {
    maximumFractionDigits: 0,
  }).format(riel)
  return pdfSafe ? `KHR ${formatted}` : `${formatted} ៛`
}

export function formatCurrency(value, options = {}) {
  const mode = options.mode || currencyState.mode || 'both'
  const rate = options.rate || currencyState.rate || 4100
  const pdfSafe = Boolean(options.pdfSafe)

  if (mode === 'usd') {
    return formatUsd(value)
  }
  if (mode === 'khr') {
    return formatKhr(value, { pdfSafe, rate })
  }
  const usd = formatUsd(value)
  const khr = formatKhr(value, { pdfSafe, rate })
  return pdfSafe ? `${usd} / ${khr}` : `${usd} (${khr})`
}

export function formatPrimaryCurrency(value, options = {}) {
  const mode = options.mode || currencyState.mode || 'both'
  const rate = options.rate || currencyState.rate || 4100
  const pdfSafe = Boolean(options.pdfSafe)
  if (mode === 'khr') {
    return formatKhr(value, { pdfSafe, rate })
  }
  return formatUsd(value)
}

export function formatSecondaryCurrency(value, options = {}) {
  const mode = options.mode || currencyState.mode || 'both'
  const rate = options.rate || currencyState.rate || 4100
  const pdfSafe = Boolean(options.pdfSafe)
  if (mode === 'both') {
    return formatKhr(value, { pdfSafe, rate })
  }
  return ''
}

export function formatNumber(value) {
  const num = Number(value ?? 0)
  return new Intl.NumberFormat('en-US').format(Number.isFinite(num) ? num : 0)
}

export function formatDateTime(isoString) {
  if (!isoString) return '—'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return '—'
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function formatShortDate(dateStr) {
  if (!dateStr) return ''
  const parts = dateStr.split('-')
  if (parts.length !== 3) return dateStr
  const d = new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]))
  return new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' }).format(d)
}

export function formatRelativeTime(isoString) {
  if (!isoString) return ''
  const date = new Date(isoString)
  const diffSec = Math.round((Date.now() - date.getTime()) / 1000)
  if (diffSec < 60) return 'just now'
  const diffMin = Math.round(diffSec / 60)
  if (diffMin < 60) return `${diffMin}m ago`
  const diffHr = Math.round(diffMin / 60)
  if (diffHr < 24) return `${diffHr}h ago`
  const diffDay = Math.round(diffHr / 24)
  if (diffDay < 30) return `${diffDay}d ago`
  return formatDateTime(isoString)
}

export function resolveImageUrl(url) {
  if (!url) return ''
  if (url.startsWith('http://') || url.startsWith('https://') || url.startsWith('data:')) {
    return url
  }
  const base = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
  return `${base}${url}`
}

export function toLocalDateTimeInput(dateInput = new Date()) {
  const d = dateInput instanceof Date ? dateInput : new Date(dateInput)
  if (Number.isNaN(d.getTime())) return ''
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function localDateTimeToIso(localVal) {
  if (!localVal) return null
  const d = new Date(localVal)
  if (Number.isNaN(d.getTime())) return null
  return d.toISOString()
}

export function extractErrorMessage(error, fallback = 'Something went wrong. Please try again.') {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length > 0) {
    return detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
  }
  return error?.message || fallback
}
