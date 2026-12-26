import test from 'node:test'
import assert from 'node:assert/strict'
import { createPollGuard } from '../src/utils/pollGuard.js'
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
