import React, { useEffect, useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { AlertCircle, Pencil, Plus, ShieldCheck, Target, Trash2, Wallet } from 'lucide-react'
import { budgetsApi } from '../api/endpoints'
import type { Budget } from '../types'
import { useToastStore } from '../store/useToastStore'
import { ALL_CATEGORIES, extractApiError, formatINR } from '../utils/format'
import {
  Badge,
  Button,
  EmptyState,
  GlassCard,
  MetricCard,
  Modal,
  PageHeader,
  PageLoadingSkeleton,
  PageTransition,
  SectionHeading,
  VAULT_TOOLTIP_STYLE,
} from '../components/ui/DesignSystem'

export const BudgetManagerPage: React.FC = () => {
  const toast = useToastStore()
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const [budgets, setBudgets] = useState<Budget[]>([])
  const [loading, setLoading] = useState(true)
  const [showModal, setShowModal] = useState(false)
  const [editTarget, setEditTarget] = useState<Budget | null>(null)
  const [form, setForm] = useState({
    category: 'Overall',
    month: new Date().toISOString().slice(0, 7),
    limit_amount: '',
    warning_threshold: '70',
    near_limit_threshold: '90',
  })
  const [editForm, setEditForm] = useState({
    limit_amount: '',
    warning_threshold: '70',
    near_limit_threshold: '90',
  })

  const load = async () => {
    setLoading(true)
    try {
      const res = await budgetsApi.list(month || undefined)
      setBudgets(res.data.budgets)
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [month])

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await budgetsApi.create({
        category: form.category,
        month: form.month,
        limit_amount: Number(form.limit_amount),
        warning_threshold: Number(form.warning_threshold),
        near_limit_threshold: Number(form.near_limit_threshold),
      })
      toast.push('success', `Budget created for ${form.category}.`)
      setShowModal(false)
      setMonth(form.month)
      load()
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const openEdit = (b: Budget) => {
    setEditTarget(b)
    setEditForm({
      limit_amount: String(b.limit_amount),
      warning_threshold: String(b.warning_threshold),
      near_limit_threshold: String(b.near_limit_threshold),
    })
  }

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!editTarget) return
    try {
      await budgetsApi.update(editTarget.budget_id, {
        limit_amount: Number(editForm.limit_amount),
        warning_threshold: Number(editForm.warning_threshold),
        near_limit_threshold: Number(editForm.near_limit_threshold),
      })
      toast.push('success', `Budget updated for ${editTarget.category}.`)
      setEditTarget(null)
      load()
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const handleDelete = async (id: string) => {
    try {
      await budgetsApi.remove(id)
      toast.push('info', 'Budget deleted.')
      load()
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const toneForAlert = (level: Budget['alert_level']) => {
    if (level === 'exceeded') return 'red'
    if (level === 'near_limit') return 'amber'
    if (level === 'warning') return 'lime'
    return 'green'
  }

  const overallBudget = budgets.find((b) => b.category === 'Overall')
  const categoryBudgets = budgets.filter((b) => b.category !== 'Overall')
  const trackedLimit = overallBudget
    ? overallBudget.limit_amount
    : categoryBudgets.reduce((acc, b) => acc + b.limit_amount, 0)
  const trackedSpent = overallBudget
    ? overallBudget.spent_amount
    : categoryBudgets.reduce((acc, b) => acc + b.spent_amount, 0)
  const exceededCount = budgets.filter((b) => b.alert_level === 'exceeded').length
  const warningCount = budgets.filter((b) => b.alert_level === 'warning' || b.alert_level === 'near_limit').length

  return (
    <PageTransition className="space-y-7">
      <PageHeader
        eyebrow="Wealth Control Center"
        title="Budget Manager"
        subtitle="Set overall and category monthly limits with configurable warning and near-limit thresholds."
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <input
              type="month"
              value={month}
              onChange={(e) => setMonth(e.target.value)}
              aria-label="Filter budgets by month"
              className="vs-input px-3 py-2 text-xs"
            />
            <Button variant="lime" onClick={() => setShowModal(true)}>
              <Plus className="h-4 w-4" /> Create Budget
            </Button>
          </div>
        }
      />

      {loading && budgets.length === 0 ? (
        <PageLoadingSkeleton cards={3} rows={2} />
      ) : budgets.length === 0 ? (
        <EmptyState
          icon={<Target className="h-6 w-6" />}
          title={`No Budgets Set for ${month || 'All Months'}`}
          description="Create an overall monthly limit or category-specific spending caps to monitor real-time utilisation and alerts."
          action={
            <Button variant="lime" onClick={() => setShowModal(true)}>
              <Plus className="h-4 w-4" /> Create First Budget
            </Button>
          }
        />
      ) : (
        <>
          {/* Budget Overview Summary */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <MetricCard
              label={overallBudget ? 'Overall Monthly Cap' : 'Category Budgets Total'}
              value={formatINR(trackedLimit)}
              accent="blue"
              icon={<Target className="h-4 w-4" />}
              subtitle={`${budgets.length} active rule(s) in ${month || 'scope'}`}
            />
            <MetricCard
              label={overallBudget ? 'Overall Spent' : 'Category Tracked Spend'}
              value={formatINR(trackedSpent)}
              accent={trackedSpent > trackedLimit ? 'rose' : 'lime'}
              icon={<Wallet className="h-4 w-4" />}
              subtitle={
                trackedLimit - trackedSpent >= 0
                  ? `${formatINR(trackedLimit - trackedSpent)} remaining`
                  : `Over by ${formatINR(Math.abs(trackedLimit - trackedSpent))}`
              }
            />
            <MetricCard
              label="Threshold Status"
              value={exceededCount > 0 ? `${exceededCount} Exceeded` : warningCount > 0 ? `${warningCount} Near Limit` : 'On Track'}
              accent={exceededCount > 0 ? 'rose' : warningCount > 0 ? 'purple' : 'emerald'}
              icon={exceededCount > 0 ? <AlertCircle className="h-4 w-4" /> : <ShieldCheck className="h-4 w-4" />}
              subtitle={`${warningCount} warning/near-limit · ${exceededCount} exceeded`}
            />
          </div>

          <GlassCard elevated>
            <SectionHeading title="Budget vs Actual Spend" subtitle="Allocated threshold against live expenses" />
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={budgets} barGap={6}>
                  <defs>
                    <linearGradient id="budgetLimitBar" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#3978FF" stopOpacity={0.95} />
                      <stop offset="100%" stopColor="#2563EB" stopOpacity={0.5} />
                    </linearGradient>
                    <linearGradient id="budgetSpentBar" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#D8F34A" stopOpacity={0.95} />
                      <stop offset="100%" stopColor="#A3E635" stopOpacity={0.55} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                  <XAxis dataKey="category" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                  <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
                  <Bar dataKey="limit_amount" name="Limit" fill="url(#budgetLimitBar)" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="spent_amount" name="Spent" fill="url(#budgetSpentBar)" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </GlassCard>

          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {budgets.map((b) => (
              <GlassCard key={b.budget_id} hoverLift>
                <div className="flex items-start justify-between gap-2 mb-3.5">
                  <div>
                    <h3 className="font-display font-semibold text-[#F8FAFC]">{b.category}</h3>
                    <div className="text-[11px] text-[#94A3B8] tabular-nums mt-0.5">{b.month}</div>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Badge tone={toneForAlert(b.alert_level)}>{b.alert_level.replace('_', ' ')}</Badge>
                    <button
                      onClick={() => openEdit(b)}
                      className="p-1.5 rounded-lg text-[#94A3B8] hover:text-[#F8FAFC] hover:bg-white/[0.06] transition-colors"
                      title="Edit budget"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    <button
                      onClick={() => handleDelete(b.budget_id)}
                      className="p-1.5 rounded-lg text-[#94A3B8] hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
                      title="Delete budget"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                <div className="flex justify-between text-xs mb-2 tabular-nums">
                  <span className="text-[#94A3B8]">
                    Spent: <strong className="text-[#F8FAFC]">{formatINR(b.spent_amount)}</strong>
                  </span>
                  <span className="text-[#94A3B8]">
                    Limit: <strong className="text-[#F8FAFC]">{formatINR(b.limit_amount)}</strong>
                  </span>
                </div>

                <div className="w-full h-2 bg-white/[0.08] rounded-full overflow-hidden mb-2.5">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      b.alert_level === 'exceeded'
                        ? 'bg-rose-500'
                        : b.alert_level === 'near_limit'
                        ? 'bg-amber-400'
                        : b.alert_level === 'warning'
                        ? 'bg-[#D8F34A]'
                        : 'bg-emerald-400'
                    }`}
                    style={{ width: `${Math.min(100, b.utilisation_percent)}%` }}
                  />
                </div>

                <div className="flex justify-between text-xs tabular-nums">
                  <span className="text-[#94A3B8]">{b.utilisation_percent.toFixed(1)}% used</span>
                  <span className={b.remaining_amount < 0 ? 'text-rose-400 font-medium' : 'text-emerald-400 font-medium'}>
                    {b.remaining_amount >= 0
                      ? `Remaining: ${formatINR(b.remaining_amount)}`
                      : `Over by ${formatINR(Math.abs(b.remaining_amount))}`}
                  </span>
                </div>
              </GlassCard>
            ))}
          </div>
        </>
      )}

      {/* Create Budget Modal */}
      <Modal open={showModal} onClose={() => setShowModal(false)} title="Create Monthly Budget">
        <form onSubmit={handleCreate} className="space-y-3.5">
          <div>
            <label className="block text-xs text-[#94A3B8] mb-1">Category</label>
            <select
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
              className="vs-input w-full px-3 py-2 text-sm"
            >
              <option value="Overall">Overall Monthly Budget</option>
              {ALL_CATEGORIES.filter((c) => !['Income', 'Uncategorized'].includes(c)).map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1">Month</label>
              <input
                type="month"
                required
                value={form.month}
                onChange={(e) => setForm({ ...form, month: e.target.value })}
                className="vs-input w-full px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1">Limit (INR ₹)</label>
              <input
                type="number"
                min="1"
                required
                value={form.limit_amount}
                onChange={(e) => setForm({ ...form, limit_amount: e.target.value })}
                className="vs-input w-full px-3 py-2 text-sm tabular-nums"
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1">Warning Threshold (%)</label>
              <input
                type="number"
                min="10"
                max="95"
                value={form.warning_threshold}
                onChange={(e) => setForm({ ...form, warning_threshold: e.target.value })}
                className="vs-input w-full px-3 py-2 text-sm tabular-nums"
              />
            </div>
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1">Near-Limit Threshold (%)</label>
              <input
                type="number"
                min="20"
                max="99"
                value={form.near_limit_threshold}
                onChange={(e) => setForm({ ...form, near_limit_threshold: e.target.value })}
                className="vs-input w-full px-3 py-2 text-sm tabular-nums"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="ghost" type="button" onClick={() => setShowModal(false)}>Cancel</Button>
            <Button variant="lime" type="submit">Save Budget</Button>
          </div>
        </form>
      </Modal>

      {/* Edit Budget Modal */}
      <Modal
        open={!!editTarget}
        onClose={() => setEditTarget(null)}
        title={editTarget ? `Edit Budget · ${editTarget.category} (${editTarget.month})` : 'Edit Budget'}
      >
        <form onSubmit={handleUpdate} className="space-y-3.5">
          <div>
            <label className="block text-xs text-[#94A3B8] mb-1">Monthly Limit (INR ₹)</label>
            <input
              type="number"
              min="1"
              required
              value={editForm.limit_amount}
              onChange={(e) => setEditForm({ ...editForm, limit_amount: e.target.value })}
              className="vs-input w-full px-3 py-2 text-sm tabular-nums"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1">Warning Threshold (%)</label>
              <input
                type="number"
                min="10"
                max="95"
                value={editForm.warning_threshold}
                onChange={(e) => setEditForm({ ...editForm, warning_threshold: e.target.value })}
                className="vs-input w-full px-3 py-2 text-sm tabular-nums"
              />
            </div>
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1">Near-Limit Threshold (%)</label>
              <input
                type="number"
                min="20"
                max="99"
                value={editForm.near_limit_threshold}
                onChange={(e) => setEditForm({ ...editForm, near_limit_threshold: e.target.value })}
                className="vs-input w-full px-3 py-2 text-sm tabular-nums"
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="ghost" type="button" onClick={() => setEditTarget(null)}>Cancel</Button>
            <Button variant="lime" type="submit">Update Budget</Button>
          </div>
        </form>
      </Modal>
    </PageTransition>
  )
}
