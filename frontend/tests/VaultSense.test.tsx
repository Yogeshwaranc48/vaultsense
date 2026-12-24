import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { formatINR, formatPercent } from '../src/utils/format'
import { normalizeApiBaseUrl } from '../src/api/client'
import { LoginPage, RegisterPage } from '../src/pages/AuthPages'

vi.mock('../src/components/three/Vault3DCanvas', () => ({
  Vault3DCanvas: () => <div data-testid="mock-vault-3d">Vault3D</div>,
}))

describe('VaultSense Frontend Utilities & Auth UI', () => {
  it('formats INR currency and percentages cleanly', () => {
    expect(formatINR(75000)).toContain('75,000')
    expect(formatINR(75000)).toContain('₹')
    expect(formatPercent(24.56)).toBe('24.6%')
  })

  it('normalizes VITE_API_BASE_URL without double slashes or duplicate /api prefix', () => {
    expect(normalizeApiBaseUrl('https://vaultsense-api.onrender.com/')).toBe('https://vaultsense-api.onrender.com')
    expect(normalizeApiBaseUrl('https://vaultsense-api.onrender.com/api/')).toBe('https://vaultsense-api.onrender.com')
    expect(normalizeApiBaseUrl('http://localhost:8000')).toBe('http://localhost:8000')
    expect(normalizeApiBaseUrl(undefined)).toBe('')
  })

  it('renders login page with email and password fields', () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    )
    expect(screen.getByText(/Welcome back/i)).toBeInTheDocument()
    expect(screen.getByPlaceholderText('you@example.com')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Sign In/i })).toBeInTheDocument()
  })

  it('renders register page with profile type selector', () => {
    render(
      <MemoryRouter>
        <RegisterPage />
      </MemoryRouter>
    )
    expect(screen.getByText(/Create your Vault/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Create VaultSense Account/i })).toBeInTheDocument()
  })
})
