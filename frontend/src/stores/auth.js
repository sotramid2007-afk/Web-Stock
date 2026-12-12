import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { browserSupportsWebAuthn, startAuthentication } from '@simplewebauthn/browser'
import api from '@/services/api'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('voltstock_token') || '')
  const user = ref(JSON.parse(localStorage.getItem('voltstock_user') || 'null'))
  const hydrated = ref(false)

  const isAuthenticated = computed(() => Boolean(token.value && user.value))
  const isAdmin = computed(() => user.value?.role === 'admin')

  function setSession(newToken, newUser) {
    token.value = newToken
    user.value = newUser
    localStorage.setItem('voltstock_token', newToken)
    localStorage.setItem('voltstock_user', JSON.stringify(newUser))
  }

  function logout() {
    token.value = ''
    user.value = null
    hydrated.value = true
    localStorage.removeItem('voltstock_token')
    localStorage.removeItem('voltstock_user')
  }

  async function login(identifier, password) {
    const { data } = await api.post('/api/auth/login', { identifier, password })
    setSession(data.access_token, data.user)
    hydrated.value = true
    return data.user
  }

  async function loginWithPasskey(identifier = '') {
    if (!browserSupportsWebAuthn()) {
      throw new Error('Passkeys are not supported in this browser or context (requires HTTPS or localhost).')
    }
    const { data: optsData } = await api.post('/api/auth/passkeys/login/options', {
      identifier: identifier?.trim() || null,
    })

    let assertionResponse
    try {
      assertionResponse = await startAuthentication({ optionsJSON: optsData.options })
    } catch (err) {
      if (err?.name === 'NotAllowedError' || err?.name === 'AbortError') {
        throw new Error('Passkey sign-in was cancelled or timed out.')
      }
      throw new Error(err?.message || 'Unable to complete browser passkey prompt.')
    }

    const { data } = await api.post('/api/auth/passkeys/login/verify', {
      challenge_id: optsData.challenge_id,
      credential: assertionResponse,
    })
    setSession(data.access_token, data.user)
    hydrated.value = true
    return data.user
  }

  async function register({ username, email, password }) {
    const { data } = await api.post('/api/auth/register', {
      username,
      email,
      password,
      role: 'staff',
    })
    setSession(data.access_token, data.user)
    hydrated.value = true
    return data.user
  }

  async function hydrate() {
    if (!token.value) {
      hydrated.value = true
      return
    }
    try {
      const { data } = await api.get('/api/auth/me')
      user.value = data
      localStorage.setItem('voltstock_user', JSON.stringify(data))
    } catch {
      logout()
    } finally {
      hydrated.value = true
    }
  }

  return {
    token,
    user,
    hydrated,
    isAuthenticated,
    isAdmin,
    login,
    loginWithPasskey,
    register,
    hydrate,
    logout,
  }
})
