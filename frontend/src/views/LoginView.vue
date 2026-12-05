<template>
  <div class="auth-page">
    <form class="auth-card" @submit.prevent="submit">
      <div class="auth-brand">
        <img src="/icons/android-chrome-192x192.png" alt="Collectabase" />
        <h1>Collectabase</h1>
      </div>
      <p class="auth-subtitle">Sign in to open your collection.</p>

      <label class="auth-label" for="auth-username">Username</label>
      <input id="auth-username" v-model.trim="username" autocomplete="username" required />

      <label class="auth-label" for="auth-password">Password</label>
      <input id="auth-password" v-model="password" type="password" autocomplete="current-password" required />

      <p v-if="error" class="auth-error" role="alert">{{ error }}</p>

      <button class="btn btn-primary auth-submit" :disabled="loading">
        {{ loading ? 'Signing in…' : 'Sign in' }}
      </button>
    </form>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { authApi } from '../api'
import { authState, refreshAuth, resetAuthCache } from '../utils/auth'

const router = useRouter()
const route = useRoute()
const username = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)

onMounted(async () => {
  const status = await refreshAuth(true)
  if (status.require_login && !status.initialized) router.replace('/setup')
})

async function submit() {
  error.value = ''
  loading.value = true
  try {
    const res = await authApi.login({ username: username.value, password: password.value })
    if (!res.ok) {
      error.value = res.data?.detail?.message || 'Invalid username or password.'
      return
    }
    resetAuthCache()
    await refreshAuth(true)
    const next = typeof route.query.next === 'string' && route.query.next.startsWith('/') ? route.query.next : '/'
    router.replace(next)
  } catch (e) {
    console.error(e)
    error.value = 'Sign in failed. Try again.'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.auth-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 1.5rem;
}
.auth-card {
  width: min(380px, 100%);
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  padding: 2rem;
  border-radius: var(--radius-lg, 1rem);
  border: 1px solid var(--glass-border);
  background: var(--surface, rgba(255, 255, 255, 0.04));
  backdrop-filter: blur(14px);
}
.auth-brand {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  margin-bottom: 0.25rem;
}
.auth-brand img {
  width: 34px;
  height: 34px;
  border-radius: 8px;
}
.auth-brand h1 {
  font-size: 1.3rem;
  margin: 0;
}
.auth-subtitle {
  color: var(--text-muted, #9aa4b2);
  margin: 0 0 0.75rem;
  font-size: 0.9rem;
}
.auth-label {
  font-size: 0.82rem;
  color: var(--text-muted, #9aa4b2);
  margin-top: 0.5rem;
}
.auth-submit {
  margin-top: 1rem;
}
.auth-error {
  color: var(--error, #ef4444);
  font-size: 0.85rem;
  margin: 0.5rem 0 0;
}
</style>
