import { apiClient } from './client'
import type {
  AnomalyAlert,
  BankStatement,
  Budget,
  CandidateTransaction,
  F2DemoPreview,
  F2SavingsEstimate,
  F2SubscriptionIntelligence,
  FinancialReport,
  HealthScore,
  OverviewResponse,
  SavingsPrediction,
  Transaction,
  User,
} from '../types'

export const authApi = {
  register: (data: { email: string; password: string; full_name: string; occupation?: string }) =>
    apiClient.post<{ user: User; csrf_token: string }>('/api/auth/register', data),
  login: (data: { email: string; password: string }) =>
    apiClient.post<{ user: User; csrf_token: string }>('/api/auth/login', data),
  loginWithSupabase: (accessToken: string) =>
    apiClient.post<{ user: User; csrf_token: string }>(
      '/api/auth/oauth/supabase',
      {},
      { headers: { Authorization: `Bearer ${accessToken}` } }
    ),
  logout: () => apiClient.post('/api/auth/logout'),
  forgotPassword: (email: string) => apiClient.post('/api/auth/forgot-password', { email }),
  resetPassword: (token: string, new_password: string) =>
    apiClient.post('/api/auth/reset-password', { token, new_password }),
}

export const usersApi = {
  me: () => apiClient.get<{ user: User; csrf_token?: string | null }>('/api/users/me'),
  updateMe: (data: Record<string, unknown>) => apiClient.patch<{ user: User }>('/api/users/me', data),
  changePassword: (current_password: string, new_password: string) =>
    apiClient.post('/api/users/change-password', { current_password, new_password }),
  exportData: () => apiClient.get('/api/users/export'),
  deleteMe: () => apiClient.delete('/api/users/me'),
}

export const statementsApi = {
  upload: (
    file: File,
    pdfPassword?: string,
    onProgress?: (pct: number) => void,
    columnMapping?: Record<string, number>
  ) => {
    const form = new FormData()
    form.append('file', file)
    if (pdfPassword) form.append('pdf_password', pdfPassword)
    if (columnMapping && Object.keys(columnMapping).length > 0) {
      form.append('column_mapping', JSON.stringify(columnMapping))
    }
    return apiClient.post<{ statement: BankStatement }>('/api/statements/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress: (evt) => {
        if (onProgress && evt.total) {
          onProgress(Math.round((evt.loaded * 100) / evt.total))
        }
      },
    })
  },
  inspectColumns: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return apiClient.post<{
      headers: string[]
      header_row_index: number
      detected_mapping: Record<string, number>
      sample_rows: string[][]
    }>('/api/statements/inspect-columns', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  list: () => apiClient.get<{ statements: BankStatement[] }>('/api/statements'),
  get: (id: string) => apiClient.get<{ statement: BankStatement }>(`/api/statements/${id}`),
  confirm: (id: string, transactions: CandidateTransaction[]) =>
    apiClient.post<{ statement: BankStatement }>(`/api/statements/${id}/confirm`, { transactions }),
  remove: (id: string) => apiClient.delete(`/api/statements/${id}`),
}

export const transactionsApi = {
  list: (params: Record<string, unknown>) =>
    apiClient.get<{ items: Transaction[]; total: number; page: number; limit: number; pages: number }>(
      '/api/transactions',
      { params }
    ),
  create: (data: Record<string, unknown>) =>
    apiClient.post<{ transaction: Transaction }>('/api/transactions', data),
  update: (id: string, data: Record<string, unknown>) =>
    apiClient.patch<{ transaction: Transaction }>(`/api/transactions/${id}`, data),
  remove: (id: string) => apiClient.delete(`/api/transactions/${id}`),
  exportCsv: (params: Record<string, unknown>) =>
    apiClient.get('/api/transactions/export', { params, responseType: 'blob' }),
}

export const analyticsApi = {
  overview: (params?: Record<string, unknown>) =>
    apiClient.get<OverviewResponse>('/api/analytics/overview', { params }),
  categories: (month?: string) =>
    apiClient.get('/api/analytics/categories', { params: month ? { month } : undefined }),
  healthScore: () => apiClient.get<HealthScore>('/api/analytics/health-score'),
  mlMetrics: () => apiClient.get('/api/analytics/ml/metrics'),
  mlRetrain: () => apiClient.post('/api/analytics/ml/retrain'),
}

export const budgetsApi = {
  list: (month?: string) =>
    apiClient.get<{ budgets: Budget[] }>('/api/budgets', { params: month ? { month } : undefined }),
  create: (data: Record<string, unknown>) => apiClient.post<{ budget: Budget }>('/api/budgets', data),
  update: (id: string, data: Record<string, unknown>) =>
    apiClient.patch<{ budget: Budget }>(`/api/budgets/${id}`, data),
  remove: (id: string) => apiClient.delete(`/api/budgets/${id}`),
}

export const insightsApi = {
  monthly: (month?: string) =>
    apiClient.get('/api/insights/monthly', { params: month ? { month } : undefined }),
  behaviour: () => apiClient.get('/api/insights/behaviour'),
  confirmSubscription: (id: string, confirmed_by_user: boolean, dismissed = false) =>
    apiClient.post(`/api/insights/subscriptions/${id}/confirm`, { confirmed_by_user, dismissed }),
}

export const assistantApi = {
  chat: (message: string, history?: Array<{ role: 'user' | 'assistant'; text: string; intent?: string }>) =>
    apiClient.post<{ intent: string; answer: string; supporting_facts: Record<string, unknown>; used_llm: boolean }>(
      '/api/assistant/chat',
      { message, history: history || [] }
    ),
}

export const anomaliesApi = {
  list: () => apiClient.get<{ anomalies: AnomalyAlert[] }>('/api/anomalies'),
  scan: () => apiClient.post<{ anomalies: AnomalyAlert[] }>('/api/anomalies/scan'),
  dismiss: (id: string, status: 'dismissed' | 'expected' | 'active') =>
    apiClient.post<{ anomaly: AnomalyAlert }>(`/api/anomalies/${id}/dismiss`, { status }),
}

export const predictionsApi = {
  savings: () => apiClient.get<SavingsPrediction>('/api/predictions/savings'),
}

export const reportsApi = {
  generate: (data: Record<string, unknown>) =>
    apiClient.post<{ report: FinancialReport }>('/api/reports/generate', data),
  list: () => apiClient.get<{ reports: FinancialReport[] }>('/api/reports'),
  download: (id: string) =>
    apiClient.get(`/api/reports/${id}/download`, { responseType: 'blob' }),
}

export const subscriptionsApi = {
  intelligence: (demo = false) =>
    apiClient.get<F2SubscriptionIntelligence>('/api/subscriptions', { params: { demo } }),
  review: (
    recurringId: string,
    user_status: 'unreviewed' | 'reviewed' | 'useful' | 'potentially_unnecessary',
    notes?: string,
    demo = false
  ) =>
    apiClient.post(
      `/api/subscriptions/${recurringId}/review`,
      { user_status, notes },
      { params: { demo } }
    ),
  mergeMerchant: (source_merchant: string, target_merchant: string, demo = false) =>
    apiClient.post<F2SubscriptionIntelligence>(
      '/api/subscriptions/merchants/merge',
      { source_merchant, target_merchant },
      { params: { demo } }
    ),
  estimateSavings: (recurring_ids: string[], demo = false) =>
    apiClient.post<F2SavingsEstimate>(
      '/api/subscriptions/savings-estimate',
      { recurring_ids },
      { params: { demo } }
    ),
  demoPreview: () => apiClient.post<F2DemoPreview>('/api/subscriptions/demo/preview'),
  demoRun: () =>
    apiClient.post<{ statement: BankStatement; intelligence: F2SubscriptionIntelligence }>(
      '/api/subscriptions/demo/run'
    ),
  demoReset: () =>
    apiClient.post<{ reset: boolean; deleted_statements: number; deleted_transactions: number }>(
      '/api/subscriptions/demo/reset'
    ),
}
