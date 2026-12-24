import { create } from 'zustand'
import { authApi, usersApi } from '../api/endpoints'
import { setCsrfToken } from '../api/client'
import {
  checkGoogleProviderEnabled,
  getOAuthRedirectUrl,
  isSupabaseConfigured,
  supabase,
} from '../lib/supabase'
import type { User } from '../types'
import { extractApiError } from '../utils/format'

interface AuthState {
  user: User | null
  initialized: boolean
  loading: boolean
  oauthLoading: boolean
  error: string | null
  initSession: () => Promise<void>
  login: (email: string, password: string) => Promise<boolean>
  loginWithGoogle: () => Promise<void>
  exchangeSupabaseSession: (accessToken: string) => Promise<boolean>
  register: (payload: { email: string; password: string; full_name: string; occupation?: string }) => Promise<boolean>
  logout: () => Promise<void>
  setUser: (user: User | null) => void
  clearError: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  initialized: false,
  loading: false,
  oauthLoading: false,
  error: null,

  initSession: async () => {
    try {
      const res = await usersApi.me()
      if (res.data?.csrf_token) {
        setCsrfToken(res.data.csrf_token)
      }
      set({ user: res.data.user, initialized: true })
      return
    } catch {
      // Check if an active Supabase session can restore VaultSense session
      if (isSupabaseConfigured && supabase) {
        try {
          const { data } = await supabase.auth.getSession()
          const accessToken = data.session?.access_token
          if (accessToken) {
            const oauthRes = await authApi.loginWithSupabase(accessToken)
            setCsrfToken(oauthRes.data.csrf_token)
            set({ user: oauthRes.data.user, initialized: true })
            return
          }
        } catch {
          // Fall through to unauthenticated state
        }
      }
      set({ user: null, initialized: true })
    }
  },

  login: async (email, password) => {
    set({ loading: true, error: null })
    try {
      const res = await authApi.login({ email, password })
      setCsrfToken(res.data.csrf_token)
      set({ user: res.data.user, loading: false, initialized: true })
      return true
    } catch (err) {
      set({ error: extractApiError(err, 'Login failed'), loading: false })
      return false
    }
  },

  loginWithGoogle: async () => {
    if (!isSupabaseConfigured || !supabase) {
      set({
        error:
          'Google Sign-In is not configured yet. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in your environment.',
      })
      return
    }

    set({ oauthLoading: true, error: null })
    try {
      const providerCheck = await checkGoogleProviderEnabled()
      if (!providerCheck.enabled) {
        set({
          error:
            providerCheck.reason ||
            'Google provider is not enabled in Supabase Authentication settings.',
          oauthLoading: false,
        })
        return
      }

      const { error } = await supabase.auth.signInWithOAuth({
        provider: 'google',
        options: {
          redirectTo: getOAuthRedirectUrl(),
          queryParams: {
            prompt: 'select_account',
          },
        },
      })
      if (error) {
        set({ error: error.message || 'Failed to initiate Google Sign-In.', oauthLoading: false })
      }
    } catch (err) {
      set({
        error: extractApiError(err, 'Unable to start Google authentication.'),
        oauthLoading: false,
      })
    }
  },

  exchangeSupabaseSession: async (accessToken: string) => {
    set({ oauthLoading: true, error: null })
    try {
      const res = await authApi.loginWithSupabase(accessToken)
      setCsrfToken(res.data.csrf_token)
      set({ user: res.data.user, oauthLoading: false, initialized: true })
      return true
    } catch (err) {
      set({
        error: extractApiError(err, 'Failed to verify Google authentication session.'),
        oauthLoading: false,
        initialized: true,
      })
      return false
    }
  },

  register: async (payload) => {
    set({ loading: true, error: null })
    try {
      const res = await authApi.register(payload)
      setCsrfToken(res.data.csrf_token)
      set({ user: res.data.user, loading: false, initialized: true })
      return true
    } catch (err) {
      set({ error: extractApiError(err, 'Registration failed'), loading: false })
      return false
    }
  },

  logout: async () => {
    try {
      await authApi.logout()
    } catch {
      // Ignore logout error and clear local state
    }
    if (isSupabaseConfigured && supabase) {
      try {
        await supabase.auth.signOut()
      } catch {
        // Ignore Supabase signOut error
      }
    }
    setCsrfToken(null)
    set({ user: null })
  },

  setUser: (user) => set({ user }),
  clearError: () => set({ error: null }),
}))
