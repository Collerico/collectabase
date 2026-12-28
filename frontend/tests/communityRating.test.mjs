import test from 'node:test'
import assert from 'node:assert/strict'
import { communityRatingFromInput, communityRatingToInput } from '../src/utils/communityRating.js'

test('community rating accepts the 0-100 scale', () => {
  assert.deepEqual(communityRatingFromInput('97', '100'), { valid: true, value: 97 })
  assert.deepEqual(communityRatingFromInput('0', '100'), { valid: true, value: 0 })
  assert.deepEqual(communityRatingFromInput('100', '100'), { valid: true, value: 100 })
  assert.deepEqual(communityRatingFromInput('42.6', '100'), { valid: true, value: 43 })
  assert.equal(communityRatingFromInput('101', '100').valid, false)
  assert.equal(communityRatingFromInput('-1', '100').valid, false)
})

test('community rating accepts the 1-10 scale and converts to 0-100', () => {
  assert.deepEqual(communityRatingFromInput('8', '10'), { valid: true, value: 80 })
  assert.deepEqual(communityRatingFromInput('8.5', '10'), { valid: true, value: 85 })
  assert.deepEqual(communityRatingFromInput('9.7', '10'), { valid: true, value: 97 })
  assert.deepEqual(communityRatingFromInput('1', '10'), { valid: true, value: 10 })
  assert.deepEqual(communityRatingFromInput('10', '10'), { valid: true, value: 100 })
  assert.equal(communityRatingFromInput('0', '10').valid, false)
  assert.equal(communityRatingFromInput('11', '10').valid, false)
})

test('blank clears the community rating and values convert when switching scale', () => {
  assert.deepEqual(communityRatingFromInput('', '100'), { valid: true, value: null })
  assert.deepEqual(communityRatingFromInput('', '10'), { valid: true, value: null })
  assert.equal(communityRatingToInput(97, '100'), 97)
  assert.equal(communityRatingToInput(97, '10'), 9.7)
  assert.equal(communityRatingToInput(80, '10'), 8)
  assert.equal(communityRatingToInput(null, '100'), '')
})
