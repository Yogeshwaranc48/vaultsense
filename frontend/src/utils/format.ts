const inrFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 2,
})

const inrCompactFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
})

export function formatINR(amount: number | null | undefined, compact = false): string {
  if (amount === null || amount === undefined || Number.isNaN(amount)) {
    return '₹0'
  }
  return compact ? inrCompactFormatter.format(amount) : inrFormatter.format(amount)
}

export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '0.0%'
  }
  return `${value.toFixed(1)}%`
}

export function extractApiError(err: unknown, fallback = 'Something went wrong'): string {
  const anyErr = err as {
    response?: {
      data?: {
        error?: { message?: string }
        detail?: string | Array<{ msg?: string }>
      }
    }
    message?: string
  }
  if (anyErr?.response?.data?.error?.message) {
    return anyErr.response.data.error.message
  }
  const detail = anyErr?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg
  return anyErr?.message || fallback
}

export const ALL_CATEGORIES = [
  'Food & Dining',
  'Shopping',
  'Transportation',
  'Housing & Rent',
  'Utilities',
  'Healthcare',
  'Education',
  'Entertainment',
  'Travel',
  'Groceries',
  'Subscriptions',
  'Insurance',
  'Investments',
  'ATM Withdrawals',
  'Transfers',
  'Income',
  'Other',
  'Uncategorized',
]
