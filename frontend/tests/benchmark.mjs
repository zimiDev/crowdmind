import { performance } from 'node:perf_hooks'
import { runScenario } from '../public/demo/engine.mjs'
const iterations = Number(process.argv[2] || 1000)
if (!Number.isInteger(iterations) || iterations < 1 || iterations > 100000) throw new Error('Invalid iteration count')
const start = performance.now()
for(let i=0;i<iterations;i++) { runScenario('transit',0,5,i);runScenario('transit',1,5,i) }
const elapsed=performance.now()-start
console.log(JSON.stringify({model:'rule-based sandbox; not LLM',node:process.version,iterations,variants:iterations*2,agentsPerVariant:8,rounds:5,elapsedMs:+elapsed.toFixed(2),meanMsPerComparison:+(elapsed/iterations).toFixed(3)},null,2))
