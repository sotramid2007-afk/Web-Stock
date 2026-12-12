import axios from 'axios'

const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '')

const api = axios.create({
  baseURL: apiBaseUrl,
  timeout: 20000,
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('voltstock_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

let isRedirecting401 = false

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status
    const url = error?.config?.url || ''
    if (
      status === 401 &&
      !url.includes('/api/auth/login') &&
      !url.includes('/api/auth/register') &&
      !url.includes('/api/auth/passkeys/login')
    ) {
      localStorage.removeItem('voltstock_token')
      localStorage.removeItem('voltstock_user')
      if (window.location.pathname !== '/login' && !isRedirecting401) {
        isRedirecting401 = true
        const nextPath = encodeURIComponent(window.location.pathname + window.location.search)
        window.location.href = `/login?expired=1&redirect=${nextPath}`
      }
    }
    return Promise.reject(error)
  }
)

export async function downloadFile(
  endpoint,
  params = {},
  filename = 'download',
  mimeType = 'application/octet-stream'
) {
  const response = await api.get(endpoint, {
    params,
    responseType: 'blob',
  })
  const blob = new Blob([response.data], { type: mimeType })
  const blobUrl = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = blobUrl
  link.setAttribute('download', filename)
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(blobUrl)
}

export async function downloadCsv(endpoint, params = {}, filename = 'export.csv') {
  return downloadFile(endpoint, params, filename, 'text/csv;charset=utf-8;')
}

export default api
