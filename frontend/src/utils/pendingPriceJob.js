const STORAGE_KEY = 'collectabase.pendingPriceJob'

function resolveStorage(storage) {
  if (storage !== undefined) return storage
  try {
    return globalThis.sessionStorage || null
  } catch {
    return null
  }
}

export function savePendingPriceJob(job, storage) {
  const target = resolveStorage(storage)
  const requestId = String(job?.requestId || '').trim()
  const mode = String(job?.mode || '')
  if (!target || !requestId || !['all', 'missing'].includes(mode)) return false
  try {
    target.setItem(STORAGE_KEY, JSON.stringify({ requestId, mode }))
    return true
  } catch {
    return false
  }
}

export function loadPendingPriceJob(storage) {
  const target = resolveStorage(storage)
  if (!target) return null
  try {
    const value = target.getItem(STORAGE_KEY)
    if (!value) return null
    const parsed = JSON.parse(value)
    const requestId = String(parsed?.requestId || '').trim()
    const mode = String(parsed?.mode || '')
    if (!requestId || !['all', 'missing'].includes(mode)) return null
    return { requestId, mode }
  } catch {
    return null
  }
}

export function clearPendingPriceJob(storage) {
  const target = resolveStorage(storage)
  if (!target) return false
  try {
    target.removeItem(STORAGE_KEY)
    return true
  } catch {
    return false
  }
}
