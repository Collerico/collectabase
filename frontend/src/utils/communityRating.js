/**
 * Community rating helpers.
 * Canonical storage is an integer 0-100 (IGDB scale); the form can also accept
 * a 1-10 entry and convert it to the 0-100 value before saving.
 */

export function communityRatingToInput(value, scale = '100') {
  if (value === null || value === undefined || value === '') return ''
  const raw = Number(value)
  if (!Number.isFinite(raw)) return ''
  if (scale === '10') return Math.round((raw / 10) * 10) / 10
  return Math.round(raw)
}

export function communityRatingFromInput(input, scale = '100') {
  if (input === null || input === undefined || String(input).trim() === '') {
    return { valid: true, value: null }
  }
  const raw = Number(input)
  if (!Number.isFinite(raw)) return { valid: false, value: null }
  if (scale === '10') {
    if (raw < 1 || raw > 10) return { valid: false, value: null }
    return { valid: true, value: Math.round(raw * 10) }
  }
  if (raw < 0 || raw > 100) return { valid: false, value: null }
  return { valid: true, value: Math.round(raw) }
}
