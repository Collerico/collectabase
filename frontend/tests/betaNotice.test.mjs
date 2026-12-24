import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import {
  BETA_RELEASE_VERSION,
  IS_BETA_RELEASE,
  shouldShowBetaTransitionNotice,
  markBetaTransitionNoticeSeen,
} from '../src/utils/betaNotice.js'

function memoryStorage(initial = {}) {
  const values = new Map(Object.entries(initial))
  return {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, String(value)),
  }
}

test('stable release never shows the first-visit Beta notice', () => {
  assert.equal(IS_BETA_RELEASE, false)
  const storage = memoryStorage()
  assert.equal(shouldShowBetaTransitionNotice(storage), false)
  assert.equal(markBetaTransitionNoticeSeen(storage), false)
  assert.equal(storage.getItem('collectabase.beta.first-visit.1.1.0'), null)
})

test('storage failure in a stable release still keeps the notice hidden', () => {
  const storage = {
    getItem() { throw new Error('blocked') },
    setItem() { throw new Error('blocked') },
  }
  assert.equal(shouldShowBetaTransitionNotice(storage), false)
  assert.equal(markBetaTransitionNoticeSeen(storage), false)
})

test('Beta badge and first-visit rollback notice are scoped to My Collection', () => {
  const gamesList = readFileSync(new URL('../src/views/GamesList.vue', import.meta.url), 'utf8')
  const appShell = readFileSync(new URL('../src/App.vue', import.meta.url), 'utf8')
  assert.match(gamesList, /class=\"beta-badge\"/)
  assert.match(gamesList, /v-if=\"isBetaRelease && showBetaTransitionNotice\"/)
  assert.match(gamesList, /stop the Beta container/i)
  assert.match(gamesList, /restore the pre-Beta database and uploaded files/i)
  assert.match(gamesList, /before starting main/i)
  assert.match(gamesList, /Do not use Beta.s Restore screen/i)
  assert.doesNotMatch(appShell, /beta-badge|beta-transition-notice/)
})

test('release channel and app package agree on the stable version', () => {
  const packageJson = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8'))
  assert.equal(BETA_RELEASE_VERSION, '1.1.1')
  assert.equal(packageJson.version, BETA_RELEASE_VERSION)
  assert.equal(IS_BETA_RELEASE, false)
  assert.ok(!BETA_RELEASE_VERSION.includes('-beta.'))
})
