import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useThemeStore = defineStore('theme', () => {
  const isDark = ref(false)

  function applyTheme(dark) {
    isDark.value = dark
    document.documentElement.classList.toggle('dark', dark)
    localStorage.setItem('voltstock_theme', dark ? 'dark' : 'light')
  }

  function init() {
    const saved = localStorage.getItem('voltstock_theme')
    if (saved === 'dark' || saved === 'light') {
      applyTheme(saved === 'dark')
    } else {
      const prefersDark = window.matchMedia?.('(prefers-color-scheme: dark)').matches
      applyTheme(Boolean(prefersDark))
    }
  }

  function toggle() {
    applyTheme(!isDark.value)
  }

  return { isDark, init, toggle, applyTheme }
})
