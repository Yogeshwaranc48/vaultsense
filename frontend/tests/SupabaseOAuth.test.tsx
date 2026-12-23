import { beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { LoginPage, RegisterPage } from '../src/pages/AuthPages'
import { AuthCallbackPage } from '../src/pages/AuthCallbackPage'
import { useAuthStore } from '../src/store/useAuthStore'
import * as supabaseMod from '../src/lib/supabase'

describe('VaultSense Auth UI & Callback Handling', () => {
  beforeEach(() => {
    useAuthStore.setState({
      user: null,
      initialized: true,
      loading: false,
      oauthLoading: false,
      error: null,
    })
    window.history.replaceState({}, '', '/')
    vi.restoreAllMocks()
  })

  it('does not render Continue with Google button on LoginPage or RegisterPage', () => {
    render(
      <MemoryRouter>
        <LoginPage />
        <RegisterPage />
      </MemoryRouter>
    )

    expect(screen.queryByRole('button', { name: /Continue with Google/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Sign In/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Create VaultSense Account/i })).toBeInTheDocument()
  })

  it('exchanges PKCE authorization code cleanly on /auth/callback and navigates to dashboard', async () => {
    window.history.replaceState({}, '', '/auth/callback?code=pkce_test_code')
    const unsubscribe = vi.fn()
    const exchangeCodeForSession = vi.fn().mockResolvedValue({
      data: { session: { access_token: 'supa-access-token' } },
      error: null,
    })
    vi.spyOn(supabaseMod, 'isSupabaseConfigured', 'get').mockReturnValue(true)
    vi.spyOn(supabaseMod, 'supabase', 'get').mockReturnValue({
      auth: {
        getSession: vi.fn().mockResolvedValue({ data: { session: null }, error: null }),
        onAuthStateChange: vi.fn().mockReturnValue({ data: { subscription: { unsubscribe } } }),
        exchangeCodeForSession,
      },
    } as unknown as typeof supabaseMod.supabase)

    const exchangeSpy = vi.fn().mockResolvedValue(true)
    useAuthStore.setState({ exchangeSupabaseSession: exchangeSpy })

    render(
      <MemoryRouter initialEntries={['/auth/callback?code=pkce_test_code']}>
        <Routes>
          <Route path="/auth/callback" element={<AuthCallbackPage />} />
          <Route path="/app/overview" element={<div>Overview Dashboard</div>} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(exchangeCodeForSession).toHaveBeenCalledWith('pkce_test_code')
      expect(exchangeSpy).toHaveBeenCalledWith('supa-access-token')
      expect(screen.getByText('Overview Dashboard')).toBeInTheDocument()
    })
  })

  it('handles cancelled Google login cleanly on /auth/callback', async () => {
    window.history.replaceState({}, '', '/auth/callback?error=access_denied&error_description=User%20cancelled')

    render(
      <MemoryRouter initialEntries={['/auth/callback?error=access_denied']}>
        <Routes>
          <Route path="/auth/callback" element={<AuthCallbackPage />} />
          <Route path="/login" element={<div>Login Screen</div>} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/Google sign-in was cancelled/i)).toBeInTheDocument()
    })
    expect(screen.getByRole('button', { name: /Back to Login/i })).toBeInTheDocument()
  })
})
