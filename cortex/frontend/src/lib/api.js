import axios from 'axios'

export const api = axios.create({
  baseURL: '/api',
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const msg =
      err.response?.data?.detail ||
      err.response?.data?.error ||
      err.message ||
      'An error occurred'
    return Promise.reject(new Error(typeof msg === 'string' ? msg : JSON.stringify(msg)))
  }
)

// Triggers
export const getTriggers = (status) =>
  api.get('/triggers', { params: status ? { status } : undefined }).then((r) => r.data)
export const getTrigger = (id) => api.get(`/triggers/${id}`).then((r) => r.data)
export const regenerateTrigger = (id, customerId = 'default') =>
  api.post(`/triggers/${id}/regenerate`, null, { params: { customer_id: customerId } }).then((r) => r.data)
export const discardTrigger = (id) => api.delete(`/triggers/${id}`).then((r) => r.data)

// Drafts
export const getDrafts = (status) =>
  api.get('/drafts', { params: status ? { status } : undefined }).then((r) => r.data)
export const getDraft = (id) => api.get(`/drafts/${id}`).then((r) => r.data)
export const updateDraft = (id, data) => api.patch(`/drafts/${id}`, data).then((r) => r.data)
export const approveDraft = (id) => api.post(`/drafts/${id}/approve`).then((r) => r.data)
export const discardDraft = (id) => api.post(`/drafts/${id}/discard`).then((r) => r.data)

// ICP
export const getICP = (customerId) => api.get(`/icp/${customerId}`).then((r) => r.data)
export const createICP = (data) => api.post('/icp', data).then((r) => r.data)
export const updateICP = (customerId, data) => api.put(`/icp/${customerId}`, data).then((r) => r.data)

// Health
export const getHealth = () => api.get('/health').then((r) => r.data)

// Pipeline
export const runPipeline = (customerId = 'default') =>
  api.post('/pipeline/run', null, { params: { customer_id: customerId } }).then((r) => r.data)
export const getPipelineStatus = () => api.get('/pipeline/status').then((r) => r.data)
