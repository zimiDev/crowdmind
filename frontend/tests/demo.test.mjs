import test from 'node:test'
import assert from 'node:assert/strict'
import {scenarios, runScenario} from '../public/demo/engine.mjs'
test('both variants retain eight personas and bounded scores',()=>{
  for (const key of Object.keys(scenarios)) for (const v of [0,1]) {
    const run=runScenario(key,v)
    assert.equal(run.length,5)
    for (const r of run) {
      assert.equal(Object.values(r.counts).reduce((a,b)=>a+b,0),8)
      assert.ok(r.agents.every(a=>Math.abs(a.score)<=1))
      assert.ok(r.spread>=0 && r.spread<=2)
    }
  }
})
test('same seed is reproducible and variants differ',()=>{
 const a=runScenario('transit',0)
 assert.deepEqual(a,runScenario('transit',0))
 assert.notDeepEqual(a,runScenario('transit',1))
})
test('invalid parameters are refused',()=>{
 assert.throws(()=>runScenario('invalid',0))
 assert.throws(()=>runScenario('transit',2))
 assert.throws(()=>runScenario('transit',0,100))
})
