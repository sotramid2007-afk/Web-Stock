import { reactive } from 'vue'
import { defineStore } from 'pinia'

const STORAGE_MODE_KEY = 'doudi_currency_mode'
const STORAGE_RATE_KEY = 'doudi_khr_rate'

export const DEFAULT_CURRENCY_MODE = 'both' // 'both' | 'usd' | 'khr'
export const DEFAULT_KHR_RATE = 4100
export const KHR_RATE_PRESETS = [4000, 4050, 4100, 4150, 4200]

function readStoredMode() {
  try {
    if (typeof localStorage === 'undefined') return DEFAULT_CURRENCY_MODE
    const saved = localStorage.getItem(STORAGE_MODE_KEY)
    if (saved === 'both' || saved === 'usd' || saved === 'khr') return saved
  } catch {
    // Ignore storage read errors in restricted environments
  }
  return DEFAULT_CURRENCY_MODE
}

function readStoredRate() {
  try {
    if (typeof localStorage === 'undefined') return DEFAULT_KHR_RATE
    const raw = Number(localStorage.getItem(STORAGE_RATE_KEY))
    if (Number.isFinite(raw) && raw >= 100 && raw <= 100000) {
      return Math.round(raw)
    }
  } catch {
    // Ignore storage read errors
  }
  return DEFAULT_KHR_RATE
}

// Shared reactive state read directly by formatters.js so every template updates instantaneously
export const currencyState = reactive({
  mode: readStoredMode(),
  rate: readStoredRate(),
})

export function setCurrencyMode(nextMode) {
  if (!['both', 'usd', 'khr'].includes(nextMode)) return
  currencyState.mode = nextMode
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(STORAGE_MODE_KEY, nextMode)
    }
  } catch {
    // Ignore storage write errors
  }
}

export function setKhrRate(nextRate) {
  const parsed = Math.round(Number(nextRate))
  if (!Number.isFinite(parsed) || parsed < 100 || parsed > 100000) return false
  currencyState.rate = parsed
  try {
    if (typeof localStorage !== 'undefined') {
      localStorage.setItem(STORAGE_RATE_KEY, String(parsed))
    }
  } catch {
    // Ignore storage write errors
  }
  return true
}

export const useCurrencyStore = defineStore('currency', () => {
  return {
    state: currencyState,
    presets: KHR_RATE_PRESETS,
    setMode: setCurrencyMode,
    setRate: setKhrRate,
    resetDefaults() {
      setCurrencyMode(DEFAULT_CURRENCY_MODE)
      setKhrRate(DEFAULT_KHR_RATE)
    },
  }
})
