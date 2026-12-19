const TERMINAL_PRICE_JOB_STATES = new Set(['done', 'error', 'cancelled'])

export function isTerminalPriceJob(state) {
  return TERMINAL_PRICE_JOB_STATES.has(String(state || '').toLowerCase())
}

export function priceJobProgress(job = {}) {
  const total = Math.max(0, Number(job.total) || 0)
  const done = Math.max(0, Math.min(total, Number(job.progress ?? job.visited) || 0))
  const pending = Math.max(0, Number(job.pending ?? (total - done)) || 0)
  return {
    done,
    total,
    pending,
    success: Math.max(0, Number(job.success) || 0),
    failed: Math.max(0, Number(job.failed) || 0),
    skipped: Math.max(0, Number(job.skipped) || 0),
  }
}
