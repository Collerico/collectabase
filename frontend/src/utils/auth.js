import { ref } from 'vue'
import { authApi } from '../api'

export const authState = ref({
  require_login: false,
  initialized: true,
  authenticated: true,
  username: null,
})

let loaded = false

export async function refreshAuth(force = false) {
  if (loaded && !force) return authState.value
  try {
    const res = await authApi.status()
    if (res.ok && res.data) {
      authState.value = res.data
      loaded = true
    }
  } catch (e) {
    console.warn('Auth status unavailable:', e)
  }
  return authState.value
}

export function resetAuthCache() {
  loaded = false
}
