import test from 'node:test'
import assert from 'node:assert/strict'
import { PLAY_STATUS_OPTIONS, isActivePlayStatus, playStatusLabel } from '../src/utils/playStatus.js'

test('play status options cover backlog, playing, completed and abandoned', () => {
  assert.deepEqual(
    PLAY_STATUS_OPTIONS.map((option) => option.value),
    ['none', 'backlog', 'playing', 'completed', 'abandoned'],
  )
})

test('play status labels fall back to Not set for unknown values', () => {
  assert.equal(playStatusLabel('backlog'), 'Backlog')
  assert.equal(playStatusLabel('playing'), 'Playing')
  assert.equal(playStatusLabel('completed'), 'Completed')
  assert.equal(playStatusLabel('abandoned'), 'Abandoned')
  assert.equal(playStatusLabel('paused'), 'Not set')
  assert.equal(playStatusLabel(null), 'Not set')
})

test('only real play statuses are shown as badges', () => {
  assert.equal(isActivePlayStatus('backlog'), true)
  assert.equal(isActivePlayStatus('none'), false)
  assert.equal(isActivePlayStatus(''), false)
  assert.equal(isActivePlayStatus(undefined), false)
})
