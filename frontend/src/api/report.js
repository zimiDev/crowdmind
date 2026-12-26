import service from './index'

/**
 * Start report generation
 * @param {Object} data - { simulation_id, force_regenerate? }
 */
export const generateReport = (data) => {
  return service.post('/api/report/generate', data)
}

/**
 * Get the agent log (incremental)
 * @param {string} reportId
 * @param {number} fromLine - Line to start fetching from
 */
export const getAgentLog = (reportId, fromLine = 0) => {
  return service.get(`/api/report/${encodeURIComponent(reportId)}/agent-log`, { params: { from_line: fromLine } })
}

/**
 * Get the console log (incremental)
 * @param {string} reportId
 * @param {number} fromLine - Line to start fetching from
 */
export const getConsoleLog = (reportId, fromLine = 0) => {
  return service.get(`/api/report/${encodeURIComponent(reportId)}/console-log`, { params: { from_line: fromLine } })
}

/**
 * Get report details
 * @param {string} reportId
 */
export const getReport = (reportId) => {
  return service.get(`/api/report/${encodeURIComponent(reportId)}`)
}

/**
 * Chat with the Report Agent
 * @param {Object} data - { simulation_id, message, chat_history? }
 */
export const chatWithReport = (data) => {
  return service.post('/api/report/chat', data)
}
