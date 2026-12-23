import React, { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { useAuthStore } from './store/useAuthStore'
import { ToastContainer } from './components/ui/DesignSystem'
import { IntroVideo } from './components/IntroVideo'
import { isSupabaseConfigured, supabase } from './lib/supabase'
import { AppLayout } from './components/layout/AppLayout'
import { LandingPage } from './pages/LandingPage'
import { ForgotPasswordPage, LoginPage, RegisterPage } from './pages/AuthPages'
import { AuthCallbackPage } from './pages/AuthCallbackPage'
import { OverviewPage } from './pages/OverviewPage'
import { UploadStatementPage } from './pages/UploadStatementPage'
import { TransactionsPage } from './pages/TransactionsPage'
import { CategoriesPage } from './pages/CategoriesPage'
import { MonthlyInsightsPage } from './pages/MonthlyInsightsPage'
import { BudgetManagerPage } from './pages/BudgetManagerPage'
import { SpendingBehaviourPage } from './pages/SpendingBehaviourPage'
import { AssistantPage } from './pages/AssistantPage'
import { AnomalyDetectionPage } from './pages/AnomalyDetectionPage'
import { SavingsPredictionPage } from './pages/SavingsPredictionPage'
import { ReportsPage } from './pages/ReportsPage'
import { SettingsPage } from './pages/SettingsPage'

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, initialized } = useAuthStore()
  if (!initialized) {
    return (
      <div className="min-h-screen bg-[#05060A] flex items-center justify-center text-sm text-[#8B92A5]">
        Initializing VaultSense...
      </div>
    )
  }
  if (!user) return <Navigate to="/login" replace />
  return <>{children}</>
}

const INTRO_SESSION_KEY = 'vaultsense_intro_seen'

export const App: React.FC = () => {
  const initSession = useAuthStore((s) => s.initSession)
  const [showIntro, setShowIntro] = useState<boolean>(() => {
    try {
      return sessionStorage.getItem(INTRO_SESSION_KEY) !== 'true'
    } catch {
      return true
    }
  })

  useEffect(() => {
    initSession()
  }, [initSession])

  useEffect(() => {
    if (!isSupabaseConfigured || !supabase) return
    const { data } = supabase.auth.onAuthStateChange((event, session) => {
      if (event === 'SIGNED_OUT') {
        useAuthStore.getState().setUser(null)
      } else if (event === 'TOKEN_REFRESHED' && session?.access_token) {
        useAuthStore.getState().exchangeSupabaseSession(session.access_token)
      }
    })
    return () => {
      data.subscription.unsubscribe()
    }
  }, [])

  const handleIntroComplete = () => {
    try {
      sessionStorage.setItem(INTRO_SESSION_KEY, 'true')
    } catch {
      // Ignore storage failures in restricted contexts
    }
    setShowIntro(false)
  }

  const isAuthCallback =
    typeof window !== 'undefined' && window.location.pathname.startsWith('/auth/callback')

  if (showIntro && !isAuthCallback) {
    return <IntroVideo onComplete={handleIntroComplete} />
  }

  return (
    <BrowserRouter>
      <ToastContainer />
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/auth/callback" element={<AuthCallbackPage />} />

        <Route
          path="/app"
          element={
            <ProtectedRoute>
              <AppLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<Navigate to="/app/overview" replace />} />
          <Route path="overview" element={<OverviewPage />} />
          <Route path="upload" element={<UploadStatementPage />} />
          <Route path="transactions" element={<TransactionsPage />} />
          <Route path="categories" element={<CategoriesPage />} />
          <Route path="insights" element={<MonthlyInsightsPage />} />
          <Route path="budgets" element={<BudgetManagerPage />} />
          <Route path="behaviour" element={<SpendingBehaviourPage />} />
          <Route path="assistant" element={<AssistantPage />} />
          <Route path="anomalies" element={<AnomalyDetectionPage />} />
          <Route path="predictions" element={<SavingsPredictionPage />} />
          <Route path="reports" element={<ReportsPage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
