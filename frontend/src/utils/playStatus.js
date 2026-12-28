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
