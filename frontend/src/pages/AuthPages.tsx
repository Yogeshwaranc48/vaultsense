import React, { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Eye, EyeOff } from 'lucide-react'
import { useAuthStore } from '../store/useAuthStore'
import { authApi } from '../api/endpoints'
import { extractApiError } from '../utils/format'
import { Button, GlassCard, VaultLogo } from '../components/ui/DesignSystem'

export const LoginPage: React.FC = () => {
  const { login, loading, error, clearError } = useAuthStore()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPass, setShowPass] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    clearError()
    const ok = await login(email, password)
    if (ok) navigate('/app/overview')
  }

  return (
    <div className="min-h-screen bg-[#05060A] flex items-center justify-center p-6">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <Link to="/" className="inline-block mb-4">
            <VaultLogo size="lg" />
          </Link>
          <h1 className="font-display text-2xl font-bold text-white">Welcome back</h1>
          <p className="text-sm text-[#8B92A5] mt-1">Sign in to access your financial intelligence vault.</p>
        </div>

        <GlassCard>
          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-xs text-red-300">
                {error}
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-[#A8B0C2] mb-1.5">Email Address</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full px-3.5 py-2.5 rounded-xl bg-[#080A11] border border-white/10 text-sm text-white focus:outline-none focus:border-[#2F6BFF]"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-xs font-medium text-[#A8B0C2]">Password</label>
                <Link to="/forgot-password" className="text-xs text-[#7BA4FF] hover:underline">
                  Forgot password?
                </Link>
              </div>
              <div className="relative">
                <input
                  type={showPass ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3.5 py-2.5 pr-10 rounded-xl bg-[#080A11] border border-white/10 text-sm text-white focus:outline-none focus:border-[#2F6BFF]"
                />
                <button
                  type="button"
                  onClick={() => setShowPass((s) => !s)}
                  className="absolute right-3 top-2.5 text-[#8B92A5] hover:text-white"
                >
                  {showPass ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <Button type="submit" loading={loading} className="w-full" size="lg">
              Sign In
            </Button>
          </form>
        </GlassCard>

        <p className="text-center text-sm text-[#8B92A5]">
          New to VaultSense?{' '}
          <Link to="/register" className="text-[#D8F34A] hover:underline font-medium">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  )
}

export const RegisterPage: React.FC = () => {
  const { register, loading, error, clearError } = useAuthStore()
  const navigate = useNavigate()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [occupation, setOccupation] = useState('Working Professional')
  const [password, setPassword] = useState('')
  const [showPass, setShowPass] = useState(false)
  const [localError, setLocalError] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    clearError()
    setLocalError(null)
    if (password.length < 8 || !/[a-zA-Z]/.test(password) || !/\d/.test(password)) {
      setLocalError('Password must be at least 8 characters and include both a letter and a digit.')
      return
    }
    const ok = await register({ email, password, full_name: fullName, occupation })
    if (ok) navigate('/app/overview')
  }

  return (
    <div className="min-h-screen bg-[#05060A] flex items-center justify-center p-6">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <Link to="/" className="inline-block mb-4">
            <VaultLogo size="lg" />
          </Link>
          <h1 className="font-display text-2xl font-bold text-white">Create your Vault</h1>
          <p className="text-sm text-[#8B92A5] mt-1">Start analysing your personal finances in INR (₹).</p>
        </div>

        <GlassCard>
          <form onSubmit={handleSubmit} className="space-y-4">
            {(localError || error) && (
              <div className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-xs text-red-300">
                {localError || error}
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-[#A8B0C2] mb-1.5">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Aarav Mehta"
                className="w-full px-3.5 py-2.5 rounded-xl bg-[#080A11] border border-white/10 text-sm text-white focus:outline-none focus:border-[#2F6BFF]"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#A8B0C2] mb-1.5">Email Address</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="aarav@example.com"
                className="w-full px-3.5 py-2.5 rounded-xl bg-[#080A11] border border-white/10 text-sm text-white focus:outline-none focus:border-[#2F6BFF]"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#A8B0C2] mb-1.5">Profile Type</label>
              <select
                value={occupation}
                onChange={(e) => setOccupation(e.target.value)}
                className="w-full px-3.5 py-2.5 rounded-xl bg-[#080A11] border border-white/10 text-sm text-white focus:outline-none focus:border-[#2F6BFF]"
              >
                <option value="College Student">College Student</option>
                <option value="Salaried Employee">Salaried Employee</option>
                <option value="Working Professional">Working Professional</option>
                <option value="Individual">Individual</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#A8B0C2] mb-1.5">Password</label>
              <div className="relative">
                <input
                  type={showPass ? 'text' : 'password'}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Min 8 chars with letters & numbers"
                  className="w-full px-3.5 py-2.5 pr-10 rounded-xl bg-[#080A11] border border-white/10 text-sm text-white focus:outline-none focus:border-[#2F6BFF]"
                />
                <button
                  type="button"
                  onClick={() => setShowPass((s) => !s)}
                  className="absolute right-3 top-2.5 text-[#8B92A5] hover:text-white"
                >
                  {showPass ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <Button type="submit" variant="lime" loading={loading} className="w-full" size="lg">
              Create VaultSense Account
            </Button>
          </form>
        </GlassCard>

        <p className="text-center text-sm text-[#8B92A5]">
          Already have an account?{' '}
          <Link to="/login" className="text-[#7BA4FF] hover:underline font-medium">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  )
}

export const ForgotPasswordPage: React.FC = () => {
  const [mode, setMode] = useState<'request' | 'reset'>('request')
  const [email, setEmail] = useState('')
  const [token, setToken] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    setMessage(null)
    try {
      const res = await authApi.forgotPassword(email)
      setMessage(res.data.message)
    } catch (err) {
      setError(extractApiError(err))
    } finally {
      setLoading(false)
    }
  }

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    setMessage(null)
    try {
      const res = await authApi.resetPassword(token, newPassword)
      setMessage(res.data.message)
    } catch (err) {
      setError(extractApiError(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#05060A] flex items-center justify-center p-6">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <Link to="/" className="inline-block mb-4">
            <VaultLogo size="lg" />
          </Link>
          <h1 className="font-display text-2xl font-bold text-white">Account Recovery</h1>
        </div>

        <GlassCard>
          <div className="flex gap-2 mb-5 p-1 rounded-xl bg-[#080A11] border border-white/10">
            <button
              onClick={() => setMode('request')}
              className={`flex-1 py-1.5 rounded-lg text-xs font-medium ${mode === 'request' ? 'bg-[#2F6BFF] text-white' : 'text-[#8B92A5]'}`}
            >
              Request Reset
            </button>
            <button
              onClick={() => setMode('reset')}
              className={`flex-1 py-1.5 rounded-lg text-xs font-medium ${mode === 'reset' ? 'bg-[#2F6BFF] text-white' : 'text-[#8B92A5]'}`}
            >
              Enter Reset Token
            </button>
          </div>

          {message && <div className="mb-4 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300">{message}</div>}
          {error && <div className="mb-4 p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-xs text-red-300">{error}</div>}

          {mode === 'request' ? (
            <form onSubmit={handleRequest} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-[#A8B0C2] mb-1.5">Registered Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#080A11] border border-white/10 text-sm text-white"
                />
              </div>
              <Button type="submit" loading={loading} className="w-full">Send Reset Instructions</Button>
            </form>
          ) : (
            <form onSubmit={handleReset} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-[#A8B0C2] mb-1.5">Reset Token</label>
                <input
                  type="text"
                  required
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#080A11] border border-white/10 text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#A8B0C2] mb-1.5">New Password</label>
                <input
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#080A11] border border-white/10 text-sm text-white"
                />
              </div>
              <Button type="submit" loading={loading} className="w-full">Reset Password</Button>
            </form>
          )}
        </GlassCard>

        <p className="text-center text-sm text-[#8B92A5]">
          <Link to="/login" className="text-[#7BA4FF] hover:underline">Back to Login</Link>
        </p>
      </div>
    </div>
  )
}
