<template>
  <div class="container">
    <router-link to="/more" class="back-link">← More</router-link>
    <h1 class="mb-2">IGDB Ratings</h1>
    <p class="ratings-intro text-muted mb-3">
      Fill the IGDB community rating (0–100) for owned items that do not have one yet.
      Only the score is saved; existing personal ratings are never changed.
    </p>

    <div class="card ratings-card">
      <div class="flex gap-2 items-center mb-2 wrap-mobile">
        <label class="text-muted" for="ratings-limit">Items per run:</label>
        <input id="ratings-limit" v-model.number="limit" type="number" min="1" max="500" class="limit-input" />
      </div>
      <button class="btn btn-primary" :disabled="running" @click="runFill">
        {{ running ? `Fetching… (${progress}/${total})` : 'Fill missing ratings' }}
      </button>
      <p class="text-muted mt-2 mb-0">
        Runs continue from where the previous run stopped. If every remaining item is checked,
        the next run starts again from the beginning.
      </p>
      <div v-if="result" class="result-box mt-2">
        {{ result.filled }} ratings added, {{ result.missing }} without an IGDB rating,
        {{ result.total }} processed.
      </div>
      <p v-if="error" class="text-error mt-2 mb-0">{{ error }}</p>
    </div>
  </div>
</template>

<script setup>
import { ref, onUnmounted } from 'vue'
import { ratingsApi } from '../api'
import { notifyError, notifySuccess } from '../composables/useNotifications'

const limit = ref(100)
const running = ref(false)
const progress = ref(0)
const total = ref(0)
const result = ref(null)
const error = ref('')
let pollTimer = null
let stopped = false

function stopPolling() {
  if (pollTimer) {
    clearTimeout(pollTimer)
    pollTimer = null
  }
}

async function pollJob(jobId) {
  if (stopped) return
  let res
  try {
    res = await ratingsApi.job(jobId)
  } catch (e) {
    if (stopped) return
    console.error('IGDB ratings job polling failed:', e)
    running.value = false
    error.value = 'Could not read the job status. Try again.'
    return
  }
  if (stopped) return
  if (!res.ok) {
    running.value = false
    error.value = 'Could not read the job status. Try again.'
    return
  }
  const job = res.data || {}
  progress.value = job.progress || 0
  total.value = job.total || total.value
  if (job.state === 'done') {
    running.value = false
    result.value = { filled: job.success || 0, missing: job.failed || 0, total: job.total || total.value }
    notifySuccess(`IGDB ratings updated (${job.success || 0} added).`)
    return
  }
  if (job.state === 'error') {
    running.value = false
    error.value = job.error || 'The ratings job failed.'
    return
  }
  pollTimer = setTimeout(() => { pollJob(jobId) }, 700)
}

async function runFill() {
  error.value = ''
  result.value = null
  running.value = true
  progress.value = 0
  total.value = 0
  stopped = false
  try {
    const res = await ratingsApi.fill(limit.value)
    if (!res.ok) {
      const detail = res.data?.detail
      error.value = detail?.message || detail || 'Could not start the ratings job.'
      notifyError(error.value)
      running.value = false
      return
    }
    const jobId = res.data?.job_id
    total.value = res.data?.total || 0
    if (!jobId || total.value === 0) {
      running.value = false
      result.value = { filled: 0, missing: 0, total: 0 }
      return
    }
    await pollJob(jobId)
  } catch (e) {
    console.error('IGDB ratings job failed:', e)
    error.value = 'Could not start the ratings job.'
    notifyError(error.value)
    running.value = false
  }
}

onUnmounted(() => {
  stopped = true
  stopPolling()
})
</script>

<style scoped>
.back-link {
  display: inline-block;
  margin-bottom: 0.75rem;
  color: var(--text-muted);
  text-decoration: none;
}

.ratings-intro {
  max-width: 620px;
}

.ratings-card {
  max-width: 560px;
}

.limit-input {
  width: 5rem;
}
</style>
