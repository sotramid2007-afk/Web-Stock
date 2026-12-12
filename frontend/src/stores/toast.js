import { defineStore } from 'pinia'
import { ref } from 'vue'

let nextToastId = 1

export const useToastStore = defineStore('toast', () => {
  const toasts = ref([])

  function push({ type = 'info', title = '', message = '', duration = 4000 }) {
    const id = nextToastId++
    toasts.value.push({ id, type, title, message })
    if (duration > 0) {
      setTimeout(() => remove(id), duration)
    }
    return id
  }

  function remove(id) {
    toasts.value = toasts.value.filter((t) => t.id !== id)
  }

  function success(message, title = 'Success') {
    return push({ type: 'success', title, message })
  }

  function error(message, title = 'Error') {
    return push({ type: 'error', title, message, duration: 5500 })
  }

  function warning(message, title = 'Notice') {
    return push({ type: 'warning', title, message, duration: 4800 })
  }

  function info(message, title = 'Info') {
    return push({ type: 'info', title, message })
  }

  return { toasts, push, remove, success, error, warning, info }
})
