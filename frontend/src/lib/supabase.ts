import { createClient, type SupabaseClient } from '@supabase/supabase-js'

const supabaseUrl = (import.meta.env.VITE_SUPABASE_URL || '').trim().replace(/\/+$/, '')
const supabaseAnonKey = (import.meta.env.VITE_SUPABASE_ANON_KEY || '').trim()

export const isSupabaseConfigured = Boolean(supabaseUrl && supabaseAnonKey)

export const supabase: SupabaseClient | null = isSupabaseConfigured
  ? createClient(supabaseUrl, supabaseAnonKey, {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
        detectSessionInUrl: true,
        flowType: 'pkce',
      },
    })
  : null

export function getOAuthRedirectUrl(): string {
  const configured = (import.meta.env.VITE_OAUTH_REDIRECT_URL || '').trim()
  if (configured) return configured
  return `${window.location.origin}/auth/callback`
}

export async function checkGoogleProviderEnabled(): Promise<{ enabled: boolean; reason?: string }> {
  if (!supabaseUrl || !supabaseAnonKey || typeof fetch !== 'function') {
    return { enabled: true }
  }
  try {
    const controller = new AbortController()
    const timer = window.setTimeout(() => controller.abort(), 5000)
    const resp = await fetch(`${supabaseUrl}/auth/v1/settings`, {
      headers: { apikey: supabaseAnonKey },
      signal: controller.signal,
    })
    window.clearTimeout(timer)
    if (!resp.ok) {
      return { enabled: true }
    }
    const json = (await resp.json()) as { external?: { google?: boolean } }
    if (json?.external && json.external.google === false) {
      return {
        enabled: false,
        reason:
          'Google Sign-In is currently disabled in your Supabase project (fyuvyhmpjyoppjiqsjgr). Enable Google under Supabase Dashboard → Authentication → Providers → Google with your Google Client ID and Client Secret.',
      }
    }
    return { enabled: true }
  } catch {
    // Allow signInWithOAuth to proceed/report in offline or test environments
    return { enabled: true }
  }
}
