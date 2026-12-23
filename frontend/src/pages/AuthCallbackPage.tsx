import React, { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertCircle, Loader2 } from 'lucide-react'
import { isSupabaseConfigured, supabase } from '../lib/supabase'
import { useAuthStore } from '../store/useAuthStore'
import { Button, GlassCard, VaultLogo } from '../components/ui/DesignSystem'

function extractCallbackError(): string | null {
  const searchParams = new URLSearchParams(window.location.search)
  const hashParams = new URLSearchParams(window.location.hash.replace(/^#/, ''))
  const errCode = searchParams.get('error') || hashParams.get('error')
  const errDesc = searchParams.get('error_description') || hashParams.get('error_description')
  if (!errCode && !errDesc) return null
  if (errCode === 'access_denied') {
    return 'Google sign-in was cancelled. You can try again anytime.'
  }
  return errDesc || 'Google authentication failed. Please try again.'
}

export const AuthCallbackPage: React.FC = () => {
  const navigate = useNavigate()
  const { exchangeSupabaseSession } = useAuthStore()
  const initialErrorRef = useRef<string | null>(extractCallbackError())
  const hasFinalizedRef = useRef(false)
  const [statusError, setStatusError] = useState<string | null>(initialErrorRef.current)

  useEffect(() => {
    let active = true
    let timeoutId: number | null = null
    let subscription: { unsubscribe: () => void } | null = null

    const cleanUrl = () => {
      try {
        window.history.replaceState({}, document.title, '/auth/callback')
      } catch {
        // ignore
      }
    }

    const finalizeWithToken = async (accessToken: string) => {
      if (hasFinalizedRef.current) return
      hasFinalizedRef.current = true
      cleanUrl()
      const ok = await exchangeSupabaseSession(accessToken)
      if (!active) return
      if (ok) {
        navigate('/app/overview', { replace: true })
      } else {
        setStatusError(
          useAuthStore.getState().error || 'Could not verify your Google authentication session.'
        )
      }
    }

    const handleCallback = async () => {
      if (initialErrorRef.current) {
        cleanUrl()
        if (active) setStatusError(initialErrorRef.current)
        return
      }

      if (!isSupabaseConfigured || !supabase) {
        if (active) {
          setStatusError('Supabase authentication is not configured in environment variables.')
        }
        return
      }

      const authSub = supabase.auth.onAuthStateChange(async (event, session) => {
        if (!active) return
        if ((event === 'SIGNED_IN' || event === 'INITIAL_SESSION') && session?.access_token) {
          await finalizeWithToken(session.access_token)
        }
      })
      subscription = authSub.data.subscription

      const { data, error } = await supabase.auth.getSession()
      if (!active) return

      if (error) {
        cleanUrl()
        setStatusError(error.message || 'Invalid or expired authentication callback.')
        return
      }

      if (data.session?.access_token) {
        await finalizeWithToken(data.session.access_token)
        return
      }

      const code = new URLSearchParams(window.location.search).get('code')
      if (code && typeof supabase.auth.exchangeCodeForSession === 'function') {
        const { data: exchanged, error: exchangeErr } = await supabase.auth.exchangeCodeForSession(code)
        if (!active) return
        if (exchangeErr && !hasFinalizedRef.current) {
          cleanUrl()
          setStatusError(exchangeErr.message || 'Failed to exchange Google OAuth authorization code.')
          return
        }
        if (exchanged?.session?.access_token) {
          await finalizeWithToken(exchanged.session.access_token)
          return
        }
      }

      timeoutId = window.setTimeout(() => {
        if (active && !hasFinalizedRef.current) {
          cleanUrl()
          setStatusError('No active authentication session was found. Please sign in again.')
        }
      }, 8000)
    }

    handleCallback()

    return () => {
      active = false
      if (timeoutId !== null) window.clearTimeout(timeoutId)
      if (subscription) subscription.unsubscribe()
    }
  }, [exchangeSupabaseSession, navigate])

  return (
    <div className="min-h-screen bg-[#05060A] flex items-center justify-center p-6">
      <div className="w-full max-w-md space-y-6 text-center">
        <VaultLogo size="lg" />

        <GlassCard>
          {statusError ? (
            <div className="space-y-4">
              <div className="mx-auto h-11 w-11 rounded-2xl bg-red-500/10 border border-red-500/30 flex items-center justify-center text-red-400">
                <AlertCircle className="h-5 w-5" />
              </div>
              <h1 className="font-display text-lg font-semibold text-white">Authentication Incomplete</h1>
              <p className="text-xs text-red-300 leading-relaxed">{statusError}</p>
              <Link to="/login" className="block">
                <Button variant="primary" className="w-full">
                  Back to Login
                </Button>
              </Link>
            </div>
          ) : (
            <div className="py-6 space-y-3">
              <Loader2 className="h-8 w-8 animate-spin text-[#2F6BFF] mx-auto" />
              <h1 className="font-display text-lg font-semibold text-white">Completing Sign-In</h1>
              <p className="text-xs text-[#8B92A5]">
                Verifying your Google authentication and loading your VaultSense workspace...
              </p>
            </div>
          )}
        </GlassCard>
      </div>
    </div>
  )
}
