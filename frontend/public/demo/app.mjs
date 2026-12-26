import {scenarios, runScenario} from './engine.mjs'
const $ = id => document.getElementById(id)
let runs = [], round = -1, timer = null
const statuses = ['Support','Undecided','Oppose']
function reset() {
  clearInterval(timer); timer = null; round = -1; runs = []
  $('run').disabled = false
  $('document').textContent = scenarios[$('scenario').value].document
  $('status').textContent = 'Ready'
  $('comparison').replaceChildren()
  $('agents').replaceChildren()
  $('history').replaceChildren()
  const scenario = scenarios[$('scenario').value]
  $('comparison').innerHTML = scenario.variants.map((v,i)=>`<article class="variant"><p class="eyebrow">SCENARIO ${i?'B':'A'}</p><h3>${v.name}</h3><div class="bar"></div><p class="fine">Run comparison to see simulated stances.</p></article>`).join('')
}
function render() {
  const scenario = scenarios[$('scenario').value]
  const snapshots = runs.map(r=>r[round])
  $('status').textContent = round === 4 && !timer ? 'Completed · 5 rounds' : 'Round '+(round+1)+' / 5'
  $('comparison').innerHTML = snapshots.map((r,i)=>`<article class="variant"><p class="eyebrow">SCENARIO ${i?'B':'A'}</p><h3>${scenario.variants[i].name}</h3><div class="bar" role="img" aria-label="${statuses.map(s=>r.counts[s]+' '+s).join(', ')}">${statuses.map(s=>`<span class="${s.toLowerCase()}" style="width:${r.counts[s]/r.agents.length*100}%"></span>`).join('')}</div><div class="summary">${statuses.map(s=>`<span><b>${r.counts[s]}</b> ${s}</span>`).join('')}</div><p class="fine">Opinion spread: ${r.spread} / 2</p></article>`).join('')
  $('agents').innerHTML = snapshots[Number($('variant').value)].agents.map(a=>`<article class="agent"><div><b>${a.name}</b><p>${a.concern}</p></div><span class="stance ${a.stance}">${a.stance}</span></article>`).join('')
  $('history').innerHTML = '<table><caption>Support and oppose counts per round, scenarios A and B</caption><thead><tr><th scope="col">Round</th><th scope="col">A: Support</th><th scope="col">A: Oppose</th><th scope="col">B: Support</th><th scope="col">B: Oppose</th></tr></thead><tbody>'+runs[0].slice(0,round+1).map((a,i)=>'<tr><th scope="row">'+a.round+'</th><td>'+a.counts.Support+'</td><td>'+a.counts.Oppose+'</td><td>'+runs[1][i].counts.Support+'</td><td>'+runs[1][i].counts.Oppose+'</td></tr>').join('')+'</tbody></table>'
}
$('run').addEventListener('click',()=>{
  reset(); runs = [0,1].map(v=>runScenario($('scenario').value,v))
  $('run').disabled = true; round=0; render()
  timer=setInterval(()=>{ round++;render();if(round===4){clearInterval(timer);timer=null;$('run').disabled=false;$('status').textContent='Completed · 5 rounds'} },750)
})
$('reset').addEventListener('click',reset)
$('scenario').addEventListener('change',reset)
$('variant').addEventListener('change',()=>{if(round>=0)render()})
reset()
