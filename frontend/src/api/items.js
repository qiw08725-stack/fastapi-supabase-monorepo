import request from './request'

// Backend route layout (see backend/app/main.py):
//   GET  /health          liveness probe, no database access
//   GET  /health/db       database connectivity check
//   CRUD /api/items       items router mounted under the /api prefix

export function checkHealth() {
  return request.get('/health')
}

export function checkDatabaseHealth() {
  return request.get('/health/db')
}

export function listItems({ skip = 0, limit = 50 } = {}) {
  return request.get('/api/items', { params: { skip, limit } })
}

export function getItem(id) {
  return request.get(`/api/items/${id}`)
}

export function createItem(payload) {
  // payload: { name: string, description?: string | null, is_done?: boolean }
  return request.post('/api/items', payload)
}

export function replaceItem(id, payload) {
  return request.put(`/api/items/${id}`, payload)
}

export function patchItem(id, payload) {
  return request.patch(`/api/items/${id}`, payload)
}

export function deleteItem(id) {
  return request.delete(`/api/items/${id}`)
}
