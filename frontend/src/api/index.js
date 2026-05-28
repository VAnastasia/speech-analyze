import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

export function uploadFile(file, onProgress) {
  const formData = new FormData()
  formData.append('file', file)
  return api.post('/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (onProgress && e.total) {
        onProgress(Math.round((e.loaded * 100) / e.total))
      }
    },
  })
}

export const getStatus = (jobId) => api.get(`/status/${jobId}`, { timeout: 10000 })
export const getResult = (jobId) => api.get(`/result/${jobId}`)
export const getHistory = () => api.get('/history')
export const getModels = () => api.get('/models')
export const getSettings = () => api.get('/settings')
export const saveSettings = (settings) => api.post('/settings', settings)
