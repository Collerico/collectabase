import test from 'node:test'
import assert from 'node:assert/strict'
import { clearPendingPriceJob, loadPendingPriceJob, savePendingPriceJob } from '../src/utils/pendingPriceJob.js'

function memoryStorage(initial = {}) {
  const values = new Map(Object.entries(initial))
  return {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, String(value)),
    removeItem: key => values.delete(key),
  }
}

test('pending price job request and mode survive remount in session storage', () => {
  const storage = memoryStorage()
  assert.equal(savePendingPriceJob({ requestId: 'req-1', mode: 'missing' }, storage), true)
  assert.deepEqual(loadPendingPriceJob(storage), { requestId: 'req-1', mode: 'missing' })
})

test('invalid stored records are ignored and can be cleared', () => {
  const storage = memoryStorage({ 'collectabase.pendingPriceJob': '{broken' })
  assert.equal(loadPendingPriceJob(storage), null)
  assert.equal(clearPendingPriceJob(storage), true)
  assert.equal(loadPendingPriceJob(storage), null)
})

test('storage failures prevent a bulk job from starting', () => {
  const storage = { getItem() { throw new Error('blocked') }, setItem() { throw new Error('blocked') }, removeItem() { throw new Error('blocked') } }
  assert.equal(savePendingPriceJob({ requestId: 'req-2', mode: 'all' }, storage), false)
  assert.equal(loadPendingPriceJob(storage), null)
  assert.equal(clearPendingPriceJob(storage), false)
})
