export const PLAY_STATUS_OPTIONS = [
  { value: 'none', label: 'Not set' },
  { value: 'backlog', label: 'Backlog' },
  { value: 'playing', label: 'Playing' },
  { value: 'completed', label: 'Completed' },
  { value: 'abandoned', label: 'Abandoned' },
]

const PLAY_STATUS_LABELS = Object.fromEntries(
  PLAY_STATUS_OPTIONS.map((option) => [option.value, option.label]),
)

export function playStatusLabel(value) {
  return PLAY_STATUS_LABELS[value] || PLAY_STATUS_LABELS.none
}

export function isActivePlayStatus(value) {
  return Boolean(value) && value !== 'none'
}

function ratingValue(value) {
  const rating = Number(value)
  return Number.isFinite(rating) && rating > 0 ? rating : null
}

export function comparePersonalRating(a, b, mode = 'rating_desc') {
  const ar = ratingValue(a?.personal_rating)
  const br = ratingValue(b?.personal_rating)
  if (ar == null && br == null) return 0
  if (ar == null) return 1
  if (br == null) return -1
  if (ar === br) return 0
  return mode === 'rating_asc' ? ar - br : br - ar
}
