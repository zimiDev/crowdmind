import service from './index'

/**
 * Generate the ontology (upload documents and simulation requirement)
 * @param {Object} data - includes files, simulation_requirement, project_name, etc.
 * @returns {Promise}
 */
export function generateOntology(formData) {
  return service({
    url: '/api/graph/ontology/generate',
    method: 'post',
    data: formData,
    headers: {
      'Content-Type': 'multipart/form-data'
    }
  })
}

/**
 * Build the graph
 * @param {Object} data - includes project_id, graph_name, etc.
 * @returns {Promise}
 */
export function buildGraph(data) {
  return service({
    url: '/api/graph/build',
    method: 'post',
    data
  })
}

/**
 * Query task status
 * @param {String} taskId - task ID
 * @returns {Promise}
 */
export function getTaskStatus(taskId) {
  return service({
    url: `/api/graph/task/${encodeURIComponent(taskId)}`,
    method: 'get'
  })
}

/**
 * Get graph data
 * @param {String} graphId - graph ID
 * @returns {Promise}
 */
export function getGraphData(graphId) {
  return service({
    url: `/api/graph/data/${encodeURIComponent(graphId)}`,
    method: 'get'
  })
}

/**
 * Get project information
 * @param {String} projectId - project ID
 * @returns {Promise}
 */
export function getProject(projectId) {
  return service({
    url: `/api/graph/project/${encodeURIComponent(projectId)}`,
    method: 'get'
  })
}
