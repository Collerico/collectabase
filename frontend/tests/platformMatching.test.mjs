import test from 'node:test'
import assert from 'node:assert/strict'
import * as platformMatching from '../src/utils/platformMatching.js'

const { resolvePlatformSelection } = platformMatching

const canonicalNames = [
  'PlayStation 5', 'PlayStation 4', 'PlayStation 3', 'PlayStation 2', 'PlayStation',
  'PSP', 'PS Vita', 'Xbox Series X/S', 'Xbox One', 'Xbox 360', 'Xbox',
  'Nintendo Switch 2', 'Nintendo Switch', 'Wii U', 'Wii', 'GameCube', 'Nintendo 64',
  'SNES', 'NES', 'Game Boy Advance', 'Game Boy Color', 'Game Boy', 'Nintendo 3DS',
  'Nintendo DS', 'PC', 'Sega Dreamcast', 'Sega Saturn', 'Sega Genesis/Mega Drive',
  'Sega Master System', 'Sega Game Gear', 'Atari 2600',
]
const platforms = canonicalNames.map((name, index) => ({ id: index + 1, name }))
const idFor = name => platforms.find(platform => platform.name === name)?.id

test('every canonical platform name maps to exactly itself', () => {
  for (const platform of platforms) {
    assert.equal(resolvePlatformSelection([platform.name], platforms), platform.id, platform.name)
  }
})

test('provider aliases map to their explicitly intended canonical platform', () => {
  const aliases = new Map([
    ['PS5', 'PlayStation 5'], ['PS4', 'PlayStation 4'], ['PS3', 'PlayStation 3'],
    ['PS2', 'PlayStation 2'], ['PS', 'PlayStation'], ['Sony PlayStation', 'PlayStation'],
    ['Nintendo Entertainment System', 'NES'], ['Nintendo NES', 'NES'],
    ['Famicom', 'NES'], ['Famicon', 'NES'], ['Nintendo Famicom', 'NES'],
    ['Family Computer', 'NES'], ['Nintendo Family Computer', 'NES'],
    ['Super Famicom', 'SNES'], ['Super Famicon', 'SNES'],
    ['Super Nintendo', 'SNES'],
    ['Super Nintendo Entertainment System', 'SNES'], ['N64', 'Nintendo 64'],
    ['Nintendo GameCube', 'GameCube'], ['Nintendo Switch', 'Nintendo Switch'],
    ['Xbox Series X', 'Xbox Series X/S'], ['Xbox Series S', 'Xbox Series X/S'],
    ['Atari VCS', 'Atari 2600'], ['Atari VCS 2600', 'Atari 2600'], ['VCS 2600', 'Atari 2600'],
  ])
  for (const [alias, canonical] of aliases) {
    assert.equal(resolvePlatformSelection([alias], platforms), idFor(canonical), alias)
  }
})

test('ambiguous metadata exposes the canonical console choices', () => {
  assert.equal(typeof platformMatching.resolvePlatformCandidates, 'function')
  const candidates = platformMatching.resolvePlatformCandidates(['SNES', 'Famicom'], platforms)
  assert.deepEqual(candidates.map(platform => platform.name), ['SNES', 'NES'])
  assert.equal(resolvePlatformSelection(['SNES', 'Famicom'], platforms), null)
})

test('ambiguous matches produce a choice hint until the user selects one', () => {
  assert.equal(typeof platformMatching.getPlatformSelectionNotice, 'function')
  const candidates = platformMatching.resolvePlatformCandidates(['SNES', 'Famicom'], platforms)
  const notice = platformMatching.getPlatformSelectionNotice(candidates)
  assert.match(notice, /SNES, NES/)
  assert.match(notice, /choose the console/i)
  assert.equal(platformMatching.getPlatformSelectionNotice(candidates, idFor('NES')), '')
})

test('PlayStation 4 metadata selects PS4 even when PlayStation sorts first', () => {
  const alphabetical = [...platforms].sort((a, b) => a.name.localeCompare(b.name))
  const psIndex = alphabetical.findIndex(platform => platform.name === 'PlayStation')
  const ps4Index = alphabetical.findIndex(platform => platform.name === 'PlayStation 4')
  assert.ok(psIndex >= 0 && psIndex < ps4Index, 'PlayStation must sort before PlayStation 4')
  assert.equal(resolvePlatformSelection(['PlayStation 4'], alphabetical), idFor('PlayStation 4'))
  assert.equal(resolvePlatformSelection(['PlayStation 5'], alphabetical), idFor('PlayStation 5'))
  assert.equal(resolvePlatformSelection(['Xbox One'], alphabetical), idFor('Xbox One'))
  assert.equal(resolvePlatformSelection(['PlayStation 4', 'Xbox One'], alphabetical), null)
})

test('adjacent console names are not confused by substring or token overlap', () => {
  const adjacentPairs = [
    ['PlayStation', 'PlayStation 2'], ['PlayStation 3', 'PlayStation 4'],
    ['NES', 'SNES'], ['Nintendo DS', 'Nintendo 3DS'],
    ['Nintendo Switch', 'Nintendo Switch 2'], ['Wii', 'Wii U'],
    ['Game Boy', 'Game Boy Color'], ['Game Boy Advance', 'Game Boy Color'],
    ['Xbox', 'Xbox 360'], ['Xbox One', 'Xbox Series X/S'],
    ['Sega Genesis/Mega Drive', 'Sega Master System'],
  ]
  for (const [left, right] of adjacentPairs) {
    assert.equal(resolvePlatformSelection([left], platforms), idFor(left), left)
    assert.equal(resolvePlatformSelection([right], platforms), idFor(right), right)
    assert.notEqual(idFor(left), idFor(right), `${left} must remain distinct from ${right}`)
  }
})

test('duplicate normalized local platform names remain ambiguous', () => {
  const duplicates = [{ id: 101, name: 'NES' }, { id: 102, name: 'nes' }]
  assert.equal(resolvePlatformSelection(['NES'], duplicates), null)
  assert.equal(resolvePlatformSelection(['NES'], duplicates, 102), 102)
})

test('ambiguous multi-platform results do not choose arbitrarily', () => {
  assert.equal(resolvePlatformSelection(['PlayStation', 'PlayStation 2'], platforms), null)
  assert.equal(resolvePlatformSelection(['NES', 'SNES'], platforms), null)
})

test('an existing user selection is preserved only when it is among ambiguous matches', () => {
  const ps2Id = idFor('PlayStation 2')
  const nesId = idFor('NES')
  assert.equal(resolvePlatformSelection(['PlayStation', 'PlayStation 2'], platforms, ps2Id), ps2Id)
  assert.equal(resolvePlatformSelection(['NES', 'SNES'], platforms, ps2Id), null)
  assert.equal(resolvePlatformSelection(['unrecognized provider label'], platforms, nesId), null)
})
