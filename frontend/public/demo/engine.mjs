// Illustrative, deterministic model. No LLM calls, no real-world forecasting.
export const scenarios = {
  transit: {
    title: 'City bus fares',
    document: 'A fictional city is considering a 20% bus-fare increase to fund repairs. A competing plan offers a smaller increase plus discounted student passes.',
    agents: [['Student','Cost of travel',-0.9],['Bus driver','Service quality',0.4],['Shop owner','Customer access',-0.5],['City planner','Infrastructure',0.8],['Commuter','Affordability',-0.7],['Accessibility advocate','Equal access',-0.4],['Budget analyst','Fiscal stability',0.6],['Resident','Reliable transport',0.1]],
    variants: [{name:'20% increase', shift:-0.2},{name:'Discounted passes',shift:0.35}]
  },
  product: {
    title: 'Subscription pricing',
    document: 'A fictional productivity app is debating raising its subscription price. The alternative is retaining an affordable basic plan while adding a premium tier.',
    agents: [['Student','Budget',-0.8],['Power user','Advanced tools',0.5],['Developer','Sustainability',0.7],['Freelancer','Value for money',-0.4],['Team lead','Reliability',0.4],['Casual user','Affordability',-0.6],['Support agent','Customer experience',0.1],['Founder','Revenue',0.8]],
    variants: [{name:'Price increase',shift:-0.25},{name:'Optional premium',shift:0.3}]
  }
}
const clamp = n => Math.max(-1, Math.min(1, n))
export function runScenario(key, variant, rounds = 5, seed = 42) {
  const scenario = scenarios[key]
  if (!scenario || !scenario.variants[variant] || !Number.isInteger(rounds) || rounds < 1 || rounds > 20) throw new Error('Invalid scenario')
  let state = seed >>> 0
  const random = () => { state = (Math.imul(1664525, state) + 1013904223) >>> 0; return state / 4294967296 }
  const shift = scenario.variants[variant].shift
  let values = scenario.agents.map(([, , base]) => clamp(base + shift))
  const snapshots = []
  for (let round=1; round<=rounds; round++) {
    const mean = values.reduce((a,b)=>a+b,0)/values.length
    values = values.map(v=> clamp(v * .82 + mean * .18 + (random()-.5)*.23))
    const agents = scenario.agents.map(([name, concern], i)=>({
      name, concern, score: Number(values[i].toFixed(3)), stance: values[i] > .2 ? 'Support' : values[i] < -.2 ? 'Oppose' : 'Undecided'
    }))
    const counts = Object.fromEntries(['Support','Undecided','Oppose'].map(s=>[s,agents.filter(a=>a.stance===s).length]))
    snapshots.push({round, agents, counts, spread: Number((Math.max(...values)-Math.min(...values)).toFixed(2))})
  }
  return snapshots
}
