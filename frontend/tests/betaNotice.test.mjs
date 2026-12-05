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

test('beta transition notice is shown once per browser storage', () => {
  const storage = memoryStorage()
  assert.equal(shouldShowBetaTransitionNotice(storage), true)
  assert.equal(markBetaTransitionNoticeSeen(storage), true)
  assert.equal(shouldShowBetaTransitionNotice(storage), false)
})

test('storage failure keeps the notice visible rather than assuming acknowledgement', () => {
  const storage = {
    getItem() { throw new Error('blocked') },
    setItem() { throw new Error('blocked') },
  }
  assert.equal(shouldShowBetaTransitionNotice(storage), true)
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

test('release channel and app package agree on the requested prerelease version', () => {
  const packageJson = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8'))
  assert.equal(BETA_RELEASE_VERSION, '1.1.0-beta.4')
  assert.equal(packageJson.version, BETA_RELEASE_VERSION)
  assert.equal(IS_BETA_RELEASE, true)
})
