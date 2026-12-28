import test from 'node:test'
import assert from 'node:assert/strict'
import { PLAY_STATUS_OPTIONS, comparePersonalRating, isActivePlayStatus, playStatusLabel, ratingColor, scaleCommunityRating } from '../src/utils/playStatus.js'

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

test('personal rating sort orders rated items and puts unrated ones last', () => {
  const games = [
    { title: 'Unrated', personal_rating: null },
    { title: 'Low', personal_rating: 3 },
    { title: 'High', personal_rating: 9 },
    { title: 'Mid', personal_rating: 7 },
  ]
  const byTitle = (a, b) => a.title.localeCompare(b.title)
  const desc = [...games].sort((a, b) => comparePersonalRating(a, b, 'rating_desc') || byTitle(a, b))
  const asc = [...games].sort((a, b) => comparePersonalRating(a, b, 'rating_asc') || byTitle(a, b))
  assert.deepEqual(desc.map((g) => g.title), ['High', 'Mid', 'Low', 'Unrated'])
  assert.deepEqual(asc.map((g) => g.title), ['Low', 'Mid', 'High', 'Unrated'])
  assert.equal(comparePersonalRating({ personal_rating: 0 }, { personal_rating: null }), 0)
})

test('IGDB 0-100 ratings scale to 0-10 with rounding', () => {
  assert.equal(scaleCommunityRating(97), 10)
  assert.equal(scaleCommunityRating(41), 4)
  assert.equal(scaleCommunityRating(45), 5)
  assert.equal(scaleCommunityRating(44.9), 4)
  assert.equal(scaleCommunityRating(0), 0)
  assert.equal(scaleCommunityRating(null), null)
  assert.equal(scaleCommunityRating(''), null)
  assert.equal(scaleCommunityRating('nope'), null)
})

test('rating colour runs from red at 0 to green at 10', () => {
  assert.match(ratingColor(0), /^hsl\(0 /)
  assert.match(ratingColor(10), /^hsl\(120 /)
  assert.match(ratingColor(5), /^hsl\(60 /)
})
