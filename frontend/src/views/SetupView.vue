<template>
  <div class="auth-page">
    <form class="auth-card" @submit.prevent="submit">
      <div class="auth-brand">
        <img src="/icons/android-chrome-192x192.png" alt="Collectabase" />
        <h1>Create your account</h1>
      </div>
      <p class="auth-subtitle">
        Login is enabled for the first time. Choose the single account that will protect this
        Collectabase instance. There are no default credentials.
      </p>

      <label class="auth-label" for="setup-username">Username</label>
      <input id="setup-username" v-model.trim="username" autocomplete="username" required minlength="3" />

      <label class="auth-label" for="setup-password">Password</label>
      <input id="setup-password" v-model="password" type="password" autocomplete="new-password" required minlength="10" />
      <small class="auth-hint">At least 10 characters. Stored only as a salted scrypt hash.</small>

      <label class="auth-label" for="setup-confirm">Confirm password</label>
      <input id="setup-confirm" v-model="confirm" type="password" autocomplete="new-password" required minlength="10" />

      <p v-if="error" class="auth-error" role="alert">{{ error }}</p>

      <button class="btn btn-primary auth-submit" :disabled="loading">
        {{ loading ? 'Creating…' : 'Create account' }}
      </button>
    </form>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { authApi } from '../api'
import { refreshAuth, resetAuthCache } from '../utils/auth'

const router = useRouter()
const username = ref('')
const password = ref('')
const confirm = ref('')
const error = ref('')
const loading = ref(false)

onMounted(async () => {
  const status = await refreshAuth(true)
  if (!status.require_login) router.replace('/')
  else if (status.initialized) router.replace('/login')
})

async function submit() {
  error.value = ''
  if (password.value !== confirm.value) {
    error.value = 'Passwords do not match.'
    return
  }
  loading.value = true
  try {
    const res = await authApi.setup({ username: username.value, password: password.value })
    if (!res.ok) {
      error.value = res.data?.detail?.message || 'Could not create the account.'
      return
    }
    resetAuthCache()
    await refreshAuth(true)
    router.replace('/')
  } catch (e) {
    console.error(e)
    error.value = 'Could not create the account. Try again.'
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
  width: min(420px, 100%);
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
  font-size: 1.2rem;
  margin: 0;
}
.auth-subtitle {
  color: var(--text-muted, #9aa4b2);
  margin: 0 0 0.75rem;
  font-size: 0.88rem;
  line-height: 1.45;
}
.auth-label {
  font-size: 0.82rem;
  color: var(--text-muted, #9aa4b2);
  margin-top: 0.5rem;
}
.auth-hint {
  color: var(--text-muted, #9aa4b2);
  font-size: 0.75rem;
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
