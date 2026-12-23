import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Download, Globe, KeyRound, Shield, Sliders, Trash2, User as UserIcon } from 'lucide-react'
import { useAuthStore } from '../store/useAuthStore'
import { usersApi } from '../api/endpoints'
import { useToastStore } from '../store/useToastStore'
import { extractApiError } from '../utils/format'
import {
  Badge,
  Button,
  GlassCard,
  Modal,
  PageHeader,
  PageTransition,
  SectionHeading,
} from '../components/ui/DesignSystem'

export const SettingsPage: React.FC = () => {
  const { user, setUser, logout } = useAuthStore()
  const toast = useToastStore()
  const navigate = useNavigate()

  const [fullName, setFullName] = useState(user?.full_name || '')
  const [occupation, setOccupation] = useState(user?.occupation || '')
  const [excludeTransfers, setExcludeTransfers] = useState(user?.preferences?.exclude_transfers_from_expenses ?? true)
  const [excludeInvestments, setExcludeInvestments] = useState(user?.preferences?.exclude_investments_from_expenses ?? true)
  const [savingProfile, setSavingProfile] = useState(false)

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [savingPass, setSavingPass] = useState(false)

  const [confirmDelete, setConfirmDelete] = useState(false)

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault()
    setSavingProfile(true)
    try {
      const res = await usersApi.updateMe({
        full_name: fullName,
        occupation,
        preferences: {
          exclude_transfers_from_expenses: excludeTransfers,
          exclude_investments_from_expenses: excludeInvestments,
        },
      })
      setUser(res.data.user)
      toast.push('success', 'Profile and analytics preferences saved.')
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setSavingProfile(false)
    }
  }

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault()
    setSavingPass(true)
    try {
      await usersApi.changePassword(currentPassword, newPassword)
      toast.push('success', 'Password changed successfully.')
      setCurrentPassword('')
      setNewPassword('')
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setSavingPass(false)
    }
  }

  const handleExport = async () => {
    try {
      const res = await usersApi.exportData()
      const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' })
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'vaultsense_account_export.json'
      a.click()
      window.URL.revokeObjectURL(url)
      toast.push('success', 'Complete account data exported.')
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const handleDeleteAccount = async () => {
    try {
      await usersApi.deleteMe()
      await logout()
      navigate('/')
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  return (
    <PageTransition className="space-y-6 max-w-3xl">
      <PageHeader
        eyebrow="Personal Financial Control"
        title="Account & Vault Settings"
        subtitle="Manage your profile identity, currency context, calculation preferences, security, and data rights."
      />

      {/* Account Information & Currency Summary */}
      <GlassCard elevated>
        <SectionHeading
          title={
            <span className="flex items-center gap-2">
              <UserIcon className="h-4 w-4 text-[#7BA4FF]" />
              Account Identity & Currency
            </span>
          }
          subtitle="Authenticated workspace profile"
          right={<Badge tone="blue">{user?.occupation || 'Personal Vault'}</Badge>}
        />
        <div className="grid sm:grid-cols-2 gap-3 text-xs">
          <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.07]">
            <div className="text-[#94A3B8] mb-1">Registered Email</div>
            <div className="text-sm font-medium text-[#F8FAFC] truncate">{user?.email || '—'}</div>
          </div>
          <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.07]">
            <div className="text-[#94A3B8] mb-1 flex items-center gap-1.5">
              <Globe className="h-3.5 w-3.5 text-[#D8F34A]" /> Reporting Currency
            </div>
            <div className="text-sm font-medium text-[#F8FAFC]">INR (₹) · Indian Financial Format</div>
          </div>
        </div>
      </GlassCard>

      {/* Profile & Analytics Preferences */}
      <GlassCard>
        <SectionHeading
          title={
            <span className="flex items-center gap-2">
              <Sliders className="h-4 w-4 text-[#D8F34A]" />
              Profile & Expense Calculation Rules
            </span>
          }
          subtitle="Configure how transfers and SIPs affect ordinary expenditure totals"
        />
        <form onSubmit={handleSaveProfile} className="space-y-4">
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1.5">Full Name</label>
              <input
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="vs-input w-full px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1.5">Occupation</label>
              <input
                value={occupation}
                onChange={(e) => setOccupation(e.target.value)}
                className="vs-input w-full px-3.5 py-2.5 text-sm"
              />
            </div>
          </div>

          <div className="space-y-2.5 pt-2">
            <label className="flex items-center justify-between gap-3 p-3.5 rounded-xl bg-white/[0.025] border border-white/[0.07] cursor-pointer hover:border-white/[0.14] transition-colors">
              <span className="text-sm text-[#F8FAFC]">Exclude internal transfers from ordinary expense totals</span>
              <input
                type="checkbox"
                checked={excludeTransfers}
                onChange={(e) => setExcludeTransfers(e.target.checked)}
                className="h-4 w-4 accent-[#3978FF] rounded"
              />
            </label>
            <label className="flex items-center justify-between gap-3 p-3.5 rounded-xl bg-white/[0.025] border border-white/[0.07] cursor-pointer hover:border-white/[0.14] transition-colors">
              <span className="text-sm text-[#F8FAFC]">Exclude investment/SIP movements from ordinary expense totals</span>
              <input
                type="checkbox"
                checked={excludeInvestments}
                onChange={(e) => setExcludeInvestments(e.target.checked)}
                className="h-4 w-4 accent-[#3978FF] rounded"
              />
            </label>
          </div>

          <Button type="submit" variant="lime" loading={savingProfile}>
            Save Preferences
          </Button>
        </form>
      </GlassCard>

      {/* Security / Change Password */}
      <GlassCard>
        <SectionHeading
          title={
            <span className="flex items-center gap-2">
              <KeyRound className="h-4 w-4 text-[#7BA4FF]" />
              Security & Password
            </span>
          }
          subtitle="Update credentials used for standard VaultSense login"
        />
        <form onSubmit={handleChangePassword} className="space-y-4">
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1.5">Current Password</label>
              <input
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="vs-input w-full px-3.5 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1.5">New Password</label>
              <input
                type="password"
                required
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="vs-input w-full px-3.5 py-2.5 text-sm"
              />
            </div>
          </div>
          <Button type="submit" variant="secondary" loading={savingPass}>
            Update Password
          </Button>
        </form>
      </GlassCard>

      {/* Data Rights & Privacy */}
      <GlassCard className="border-rose-500/20">
        <SectionHeading
          title={
            <span className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-rose-400" />
              Privacy, Export & Account Deletion
            </span>
          }
          subtitle="Full portability and erasure of your personal vault records"
        />
        <p className="text-xs text-[#94A3B8] mb-4 leading-relaxed">
          Download a complete JSON copy of your profile, statements, transactions, budgets, and alerts, or permanently erase your vault.
        </p>
        <div className="flex flex-wrap gap-3">
          <Button variant="secondary" onClick={handleExport}>
            <Download className="h-4 w-4" /> Export All Data (JSON)
          </Button>
          <Button variant="danger" onClick={() => setConfirmDelete(true)}>
            <Trash2 className="h-4 w-4" /> Delete Account Permanently
          </Button>
        </div>
      </GlassCard>

      <Modal open={confirmDelete} onClose={() => setConfirmDelete(false)} title="Permanently Delete VaultSense Account?">
        <p className="text-sm text-[#94A3B8] mb-5">
          This will permanently delete your account, uploaded statements, transactions, budgets, and reports. This action cannot be undone.
        </p>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setConfirmDelete(false)}>Cancel</Button>
          <Button variant="danger" onClick={handleDeleteAccount}>Confirm Permanent Deletion</Button>
        </div>
      </Modal>
    </PageTransition>
  )
}
