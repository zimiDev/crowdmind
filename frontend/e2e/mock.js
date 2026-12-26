import { readFileSync } from 'node:fs'

export const fx = JSON.parse(readFileSync(new URL('./fixtures.json', import.meta.url), 'utf8'))

const agentLog = (section) => {
  const logs = [
    { action: 'report_start', timestamp: '2026-01-01T10:00:00', details: {} },
    { action: 'planning_complete', timestamp: '2026-01-01T10:00:01', details: { outline: fx.outline } },
    { action: 'section_complete', timestamp: '2026-01-01T10:00:02', section_index: 1, section_title: 'Key findings', details: { content: section } },
    { action: 'report_complete', timestamp: '2026-01-01T10:00:03', details: {} }
  ]
  return logs
}

// Mocks every /api request; nothing is ever proxied to a backend. `overrides`
// maps "METHOD /path" to data, or to a function returning { status, body }.
export async function mockApi (page, { overrides = {}, section = fx.section, chat = 'Riders will complain.' } = {}) {
  const calls = []
  let started = false
  let detailSeen = false
  await page.route(url => url.pathname.startsWith('/api/'), async route => {
    const request = route.request()
    const url = new URL(request.url())
    const key = `${request.method()} ${url.pathname}`
    calls.push({ key, body: request.postData() })
    const send = (status, body) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
    const ok = data => send(200, { success: true, data })
    if (key in overrides) {
      const value = overrides[key]
      if (typeof value !== 'function') return ok(value)
      const { status, body } = value()
      return send(status, body)
    }
    if (key === 'POST /api/simulation/start') started = true
    // Report "completed" only once the actions were fetched
    const runStatus = !started ? fx.runIdle : detailSeen ? fx.runDone : { ...fx.runDone, runner_status: 'running' }
    if (key === 'GET /api/simulation/sim_e2e/run-status/detail') detailSeen = true
    const from = Number(url.searchParams.get('from_line') || 0)
    const routes = {
      'GET /api/graph/project/proj_e2e': fx.project,
      'GET /api/graph/data/graph_e2e': fx.graph,
      'POST /api/simulation/create': fx.simulation,
      'GET /api/simulation/sim_e2e': fx.simulation,
      'GET /api/simulation/history': [],
      'POST /api/simulation/env-status': { env_alive: false },
      'POST /api/simulation/prepare': { simulation_id: 'sim_e2e', already_prepared: true, status: 'ready' },
      'GET /api/simulation/sim_e2e/profiles/realtime': fx.profiles,
      'GET /api/simulation/sim_e2e/config/realtime': fx.config,
      'GET /api/simulation/sim_e2e/config': fx.config.config,
      'GET /api/simulation/sim_e2e/run-status': runStatus,
      'GET /api/simulation/sim_e2e/run-status/detail': { ...fx.runDone, all_actions: [fx.action] },
      'POST /api/simulation/start': { ...fx.runDone, runner_status: 'running' },
      'POST /api/report/generate': { simulation_id: 'sim_e2e', report_id: 'report_e2e', status: 'generating' },
      'GET /api/report/report_e2e': fx.report,
      'GET /api/report/report_e2e/agent-log': { logs: agentLog(section).slice(from), total_lines: 4, from_line: from, has_more: false },
      'GET /api/report/report_e2e/console-log': { logs: [], total_lines: 0, from_line: from, has_more: false },
      'POST /api/report/chat': { response: chat }
    }
    if (key in routes) return ok(routes[key])
    return send(404, { success: false, error: `Unmocked ${key}` })
  })
  return calls
}

export function collectErrors (page) {
  const errors = []
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
  page.on('pageerror', error => errors.push(error.message))
  return errors
}
