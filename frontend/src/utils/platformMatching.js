const normalize = value => String(value ?? '')
  .normalize('NFKD')
  .replace(/[\u0300-\u036f]/g, '')
  .toLowerCase()
  .replace(/&/g, ' and ')
  .replace(/[^a-z0-9]+/g, ' ')
  .replace(/\s+/g, ' ')
  .trim()

// These are deliberate provider aliases, not fuzzy or substring rules.
const aliases = new Map([
  ['ps', 'playstation'], ['ps1', 'playstation'], ['psx', 'playstation'],
  ['sony playstation', 'playstation'], ['original playstation', 'playstation'],
  ['ps2', 'playstation 2'], ['sony playstation 2', 'playstation 2'],
  ['ps3', 'playstation 3'], ['sony playstation 3', 'playstation 3'],
  ['ps4', 'playstation 4'], ['sony playstation 4', 'playstation 4'],
  ['ps5', 'playstation 5'], ['sony playstation 5', 'playstation 5'],
  ['playstation portable', 'psp'], ['ps vita', 'ps vita'], ['playstation vita', 'ps vita'],
  ['xbox series x', 'xbox series x s'], ['xbox series s', 'xbox series x s'],
  ['xbox series x s', 'xbox series x s'], ['xbox one x', 'xbox one'], ['xbox one s', 'xbox one'],
  ['nintendo entertainment system', 'nes'], ['nintendo nes', 'nes'],
  ['famicom', 'nes'], ['famicon', 'nes'], ['nintendo famicom', 'nes'],
  ['family computer', 'nes'], ['nintendo family computer', 'nes'],
  ['super famicom', 'snes'], ['super famicon', 'snes'],
  ['super nintendo', 'snes'], ['super nintendo entertainment system', 'snes'],
  ['nintendo super nes', 'snes'], ['n64', 'nintendo 64'],
  ['nintendo gamecube', 'gamecube'], ['game boy advance', 'game boy advance'],
  ['game boy color', 'game boy color'], ['gameboy', 'game boy'],
  ['gameboy color', 'game boy color'], ['gameboy advance', 'game boy advance'],
  ['nintendo ds', 'nintendo ds'], ['nintendo 3ds', 'nintendo 3ds'],
  ['wiiu', 'wii u'], ['nintendo wii u', 'wii u'], ['nintendo wii', 'wii'],
  ['switch', 'nintendo switch'], ['nintendo switch', 'nintendo switch'],
  ['nintendo switch 2', 'nintendo switch 2'], ['pc microsoft windows', 'pc'],
  ['microsoft windows', 'pc'], ['windows pc', 'pc'],
  ['sega mega drive', 'sega genesis mega drive'], ['mega drive', 'sega genesis mega drive'],
  ['sega genesis', 'sega genesis mega drive'], ['genesis', 'sega genesis mega drive'],
  ['sega master system', 'sega master system'], ['master system', 'sega master system'],
  ['sega game gear', 'sega game gear'], ['game gear', 'sega game gear'],
  ['dreamcast', 'sega dreamcast'], ['saturn', 'sega saturn'],
  ['atari vcs', 'atari 2600'], ['atari vcs 2600', 'atari 2600'], ['vcs 2600', 'atari 2600'],
  ['atari 2600 vcs', 'atari 2600'], ['atari vcs 2600', 'atari 2600'],
  ['wiiu', 'wii u'], ['gc', 'gamecube'], ['ds', 'nintendo ds'], ['3ds', 'nintendo 3ds'],
  ['360', 'xbox 360'], ['psp', 'psp'], ['vita', 'ps vita'],
])

const canonicalName = value => {
  const normalized = normalize(value)
  return aliases.get(normalized) || normalized
}

/** Return unique local platforms matching exact normalized names or explicit aliases. */
export function resolvePlatformCandidates(providerNames, platforms) {
  if (!Array.isArray(platforms) || !Array.isArray(providerNames)) return []
  const byName = new Map()
  for (const platform of platforms) {
    const key = normalize(platform?.name)
    if (!key || platform?.id == null) continue
    const candidates = byName.get(key) || []
    candidates.push(platform)
    byName.set(key, candidates)
  }

  const matches = new Map()
  for (const providerName of providerNames) {
    const key = canonicalName(providerName)
    for (const platform of byName.get(key) || []) {
      matches.set(String(platform.id), platform)
    }
  }
  return [...matches.values()]
}

/** Explain when several local consoles match and none is already selected. */
export function getPlatformSelectionNotice(candidates, selectedPlatformId = null) {
  if (!Array.isArray(candidates) || candidates.length < 2) return ''
  if (selectedPlatformId != null && candidates.some(
    platform => String(platform.id) === String(selectedPlatformId),
  )) return ''
  const names = candidates.map(platform => String(platform?.name || '').trim()).filter(Boolean)
  if (names.length < 2) return ''
  return `This result is listed for ${names.join(', ')}. Choose the console for your copy below.`
}

/** Auto-select only a unique match, or preserve an existing matching selection. */
export function resolvePlatformSelection(providerNames, platforms, currentPlatformId = null) {
  const matches = resolvePlatformCandidates(providerNames, platforms)
  if (matches.length === 1) return matches[0].id
  if (matches.length > 1 && currentPlatformId != null) {
    const current = matches.find(platform => String(platform.id) === String(currentPlatformId))
    if (current) return current.id
  }
  return null
}
