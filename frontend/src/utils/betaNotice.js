export const BETA_RELEASE_VERSION = '1.1.0-beta.1'
export const IS_BETA_RELEASE = BETA_RELEASE_VERSION.includes('-beta.')

const STORAGE_KEY = `collectabase.beta.first-visit.${BETA_RELEASE_VERSION}`

function resolveStorage(storage) {
  if (storage !== undefined) return storage
  try {
    return globalThis.localStorage || null
  } catch {
    return null
  }
}

export function shouldShowBetaTransitionNotice(storage) {
  if (!IS_BETA_RELEASE) return false
  const target = resolveStorage(storage)
  if (!target) return true
  try {
    return target.getItem(STORAGE_KEY) !== '1'
  } catch {
    return true
  }
}

export function markBetaTransitionNoticeSeen(storage) {
  if (!IS_BETA_RELEASE) return false
  const target = resolveStorage(storage)
  if (!target) return false
  try {
    target.setItem(STORAGE_KEY, '1')
    return true
  } catch {
    return false
  }
}
