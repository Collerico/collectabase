import test from 'node:test'
import assert from 'node:assert/strict'
import { isTerminalPriceJob, priceJobProgress } from '../src/utils/jobStatus.js'

test('running jobs expose resolved, total and pending counts without treating total as processed', () => {
  assert.deepEqual(priceJobProgress({ state: 'running', progress: 3, visited: 3, total: 8, pending: 5, success: 2, failed: 1, skipped: 0 }), {
    done: 3, total: 8, pending: 5, success: 2, failed: 1, skipped: 0,
  })
})

test('failed and cancelled jobs remain terminal and preserve unprocessed count', () => {
  for (const state of ['done', 'error', 'cancelled']) assert.equal(isTerminalPriceJob(state), true)
  assert.equal(isTerminalPriceJob('running'), false)
  assert.equal(priceJobProgress({ state: 'error', progress: 2, total: 10, pending: 8 }).pending, 8)
})
