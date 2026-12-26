import test from 'node:test'
import assert from 'node:assert/strict'
import { createPollGuard, createPoller } from '../src/utils/pollGuard.js'
import { resumeAction } from '../src/utils/runState.js'

test('only a never-run simulation is started automatically', () => {
  assert.equal(resumeAction('idle'), 'start')
  for (const status of ['starting', 'running', 'stopping']) assert.equal(resumeAction(status), 'poll')
  for (const status of ['completed', 'stopped', 'failed', undefined]) assert.equal(resumeAction(status), 'show')
})

test('pollers give up on 404 or repeated failures', () => {
  assert.equal(createPollGuard().failed({ response: { status: 404 } }), true)
  const guard = createPollGuard(3)
  assert.equal(guard.failed(new Error()), false)
  assert.equal(guard.failed(new Error()), false)
  guard.ok()
  assert.equal(guard.failed(new Error()), false)
  assert.equal(guard.failed(new Error()), false)
  assert.equal(guard.failed(new Error()), true)
})

test('poller never overlaps runs and backs off after failures', async () => {
  let running = 0
  let overlaps = 0
  const times = []
  const poller = createPoller(async () => {
    if (++running > 1) overlaps++
    times.push(Date.now())
    await new Promise(resolve => setTimeout(resolve, 15))
    running--
    return false
  }, 5, { immediate: true, maxInterval: 40 })
  await new Promise(resolve => setTimeout(resolve, 200))
  poller.stop()
  const count = times.length
  await new Promise(resolve => setTimeout(resolve, 80))
  assert.equal(overlaps, 0)
  assert.equal(times.length, count)
  assert.ok(count >= 3 && count <= 7, `runs: ${count}`)
})
