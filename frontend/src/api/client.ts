import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios'

export function normalizeApiBaseUrl(rawUrl?: string): string {
  const trimmed = (rawUrl || '').trim().replace(/\/+$/, '')
  return trimmed.endsWith('/api') ? trimmed.slice(0, -4) : trimmed
}

const API_BASE = normalizeApiBaseUrl(import.meta.env.VITE_API_BASE_URL)

function getCookie(name: string): string | null {
  const match = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'))
  return match ? decodeURIComponent(match[1]) : null
}

let inMemoryCsrfToken: string | null = null

export function setCsrfToken(token: string | null) {
  inMemoryCsrfToken = token
}

export const apiClient = axios.create({
  baseURL: API_BASE,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
})

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const method = (config.method || 'get').toLowerCase()
  if (['post', 'put', 'patch', 'delete'].includes(method)) {
    const csrf = getCookie('vs_csrf_token') || inMemoryCsrfToken
    if (csrf) {
      config.headers['X-CSRF-Token'] = csrf
    }
  }
  return config
})

let isRefreshing = false
let pendingQueue: Array<(ok: boolean) => void> = []

function flushQueue(ok: boolean) {
  pendingQueue.forEach((cb) => cb(ok))
  pendingQueue = []
}

apiClient.interceptors.response.use(
  (res) => res,
  async (error: AxiosError) => {
    const original = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined
    const status = error.response?.status
    const url = original?.url || ''

    if (
      status === 401 &&
      original &&
      !original._retry &&
      !url.includes('/api/auth/login') &&
      !url.includes('/api/auth/register') &&
      !url.includes('/api/auth/refresh')
    ) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          pendingQueue.push((ok) => {
            if (ok) resolve(apiClient(original))
            else reject(error)
          })
        })
      }

      original._retry = true
      isRefreshing = true
      try {
        const res = await apiClient.post('/api/auth/refresh')
        if (res.data?.csrf_token) {
          setCsrfToken(res.data.csrf_token)
        }
        flushQueue(true)
        return apiClient(original)
      } catch (refreshErr) {
        flushQueue(false)
        return Promise.reject(refreshErr)
      } finally {
        isRefreshing = false
      }
    }

    return Promise.reject(error)
  }
)
