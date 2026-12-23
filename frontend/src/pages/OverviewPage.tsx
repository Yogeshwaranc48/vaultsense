import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  ArrowDownRight,
  ArrowUpRight,
  ChevronDown,
  HeartPulse,
  PiggyBank,
  Receipt,
  ShieldAlert,
  Target,
  UploadCloud,
  Wallet,
} from 'lucide-react'
import { analyticsApi } from '../api/endpoints'
import type { HealthScore, OverviewResponse } from '../types'
import { useAuthStore } from '../store/useAuthStore'
import { ALL_CATEGORIES, formatINR, formatPercent } from '../utils/format'
import {
  Badge,
  Button,
  EmptyState,
  GlassCard,
  MetricCard,
  PageHeader,
  PageLoadingSkeleton,
  PageTransition,
  SectionHeading,
  VAULT_TOOLTIP_STYLE,
} from '../components/ui/DesignSystem'

const CHART_COLORS = ['#3978FF', '#D8F34A', '#10B981', '#805AD5', '#06B6D4', '#F97316', '#EC4899', '#EAB308']

function computeMomDelta(current: number, previous: number): number | null {
  if (!Number.isFinite(current) || !Number.isFinite(previous) || previous <= 0) return null
  return ((current - previous) / previous) * 100
}

export const OverviewPage: React.FC = () => {
  const navigate = useNavigate()
  const { user } = useAuthStore()
  const [overview, setOverview] = useState<OverviewResponse | null>(null)
  const [healthScore, setHealthScore] = useState<HealthScore | null>(null)
  const [loading, setLoading] = useState(true)
  const [monthFilter, setMonthFilter] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('All')
  const [yearFilter, setYearFilter] = useState('')

  const loadData = async () => {
    setLoading(true)
    try {
      const params: Record<string, unknown> = {}
      if (monthFilter) params.month = monthFilter
      else if (yearFilter) params.year = Number(yearFilter)
      if (categoryFilter !== 'All') params.category = categoryFilter

      const [ovRes, hsRes] = await Promise.all([analyticsApi.overview(params), analyticsApi.healthScore()])
      setOverview(ovRes.data)
      setHealthScore(hsRes.data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [monthFilter, categoryFilter, yearFilter])

  const firstName = user?.full_name?.trim().split(/\s+/)[0]
  const todayLabel = new Date().toLocaleDateString('en-IN', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })

  if (loading && !overview) {
    return (
      <PageTransition>
        <PageHeader
          eyebrow={`Command Center · ${todayLabel}`}
          title={firstName ? `Welcome back, ${firstName}` : 'Financial Command Center'}
          subtitle="Loading verified ledger intelligence..."
        />
        <PageLoadingSkeleton cards={6} rows={2} />
      </PageTransition>
    )
  }

  if (!overview || (overview.summary.transaction_count === 0 && !monthFilter && !yearFilter && categoryFilter === 'All')) {
    return (
      <PageTransition className="space-y-6">
        <PageHeader
          eyebrow={`Command Center · ${todayLabel}`}
          title={firstName ? `Welcome back, ${firstName}` : 'Financial Command Center'}
          subtitle="Your personal financial intelligence workspace."
        />
        <EmptyState
          icon={<UploadCloud className="h-6 w-6" />}
          title="No Confirmed Transactions Yet"
          description="Upload a PDF, CSV, or XLSX bank statement (or add manual entries) to generate real-time analytics, ML categorisation, budgets, and forecasts."
          action={
            <Button variant="lime" onClick={() => navigate('/app/upload')}>
              Upload Bank Statement
            </Button>
          }
        />
      </PageTransition>
    )
  }

  const s = overview.summary
  const trends = overview.monthly_trends || []
  const hasComparison = trends.length >= 2 && !monthFilter
  const prevMonth = hasComparison ? trends[trends.length - 2] : null
  const currMonth = hasComparison ? trends[trends.length - 1] : null

  const incomeDelta = prevMonth && currMonth ? computeMomDelta(currMonth.income, prevMonth.income) : null
  const expenseDelta = prevMonth && currMonth ? computeMomDelta(currMonth.expenses, prevMonth.expenses) : null
  const topMerchantMax = Math.max(...(overview.top_merchants.map((m) => m.amount) || [1]), 1)

  return (
    <PageTransition className="space-y-7">
      <PageHeader
        eyebrow={`Command Center · ${todayLabel}`}
        title={firstName ? `Welcome back, ${firstName}` : 'Financial Command Center'}
        subtitle={
          <>
            Live calculations from <span className="text-[#F8FAFC] font-medium tabular-nums">{s.transaction_count}</span> verified transactions
            {s.excluded_transfers_investments > 0 && (
              <span> · Excluded transfers/investments: <span className="tabular-nums text-[#F8FAFC]">{formatINR(s.excluded_transfers_investments)}</span></span>
            )}
          </>
        }
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <input
              type="month"
              value={monthFilter}
              onChange={(e) => {
                setMonthFilter(e.target.value)
                if (e.target.value) setYearFilter('')
              }}
              aria-label="Filter by month"
              className="vs-input px-3 py-2 text-xs"
            />
            <div className="relative">
              <select
                value={yearFilter}
                onChange={(e) => {
                  setYearFilter(e.target.value)
                  if (e.target.value) setMonthFilter('')
                }}
                aria-label="Filter by year"
                className="appearance-none rounded-xl bg-[#101725] text-[#F8FAFC] border border-[rgba(148,163,184,0.22)] pl-3 pr-8 py-2 text-xs font-medium cursor-pointer transition-colors hover:border-[#3978FF]/55 focus:outline-none focus:border-[#3978FF] focus:ring-2 focus:ring-[#3978FF]/20 [color-scheme:dark]"
              >
                <option value="" className="bg-[#101725] text-[#F8FAFC]">All Years</option>
                <option value="2026" className="bg-[#101725] text-[#F8FAFC]">2026</option>
                <option value="2025" className="bg-[#101725] text-[#F8FAFC]">2025</option>
                <option value="2024" className="bg-[#101725] text-[#F8FAFC]">2024</option>
              </select>
              <ChevronDown className="pointer-events-none h-3.5 w-3.5 text-[#94A3B8] absolute right-2.5 top-1/2 -translate-y-1/2" />
            </div>
            <div className="relative">
              <select
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                aria-label="Filter by category"
                className="appearance-none rounded-xl bg-[#101725] text-[#F8FAFC] border border-[rgba(148,163,184,0.22)] pl-3 pr-8 py-2 text-xs font-medium cursor-pointer transition-colors hover:border-[#3978FF]/55 focus:outline-none focus:border-[#3978FF] focus:ring-2 focus:ring-[#3978FF]/20 [color-scheme:dark]"
              >
                <option value="All" className="bg-[#101725] text-[#F8FAFC]">All Categories</option>
                {ALL_CATEGORIES.map((c) => (
                  <option key={c} value={c} className="bg-[#101725] text-[#F8FAFC]">{c}</option>
                ))}
              </select>
              <ChevronDown className="pointer-events-none h-3.5 w-3.5 text-[#94A3B8] absolute right-2.5 top-1/2 -translate-y-1/2" />
            </div>
            {(monthFilter || yearFilter || categoryFilter !== 'All') && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setMonthFilter('')
                  setYearFilter('')
                  setCategoryFilter('All')
                }}
              >
                Reset
              </Button>
            )}
          </div>
        }
      />

      {/* Verification Notice */}
      {s.needs_verification_count > 0 && (
        <div className="rounded-2xl px-4 py-3 bg-amber-500/[0.08] border border-amber-500/25 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3 text-sm text-amber-200">
            <div className="h-8 w-8 rounded-xl bg-amber-500/15 border border-amber-500/30 flex items-center justify-center shrink-0">
              <ShieldAlert className="h-4 w-4 text-amber-400" />
            </div>
            <span>
              <strong className="font-semibold text-white tabular-nums">{s.needs_verification_count}</strong> transaction(s) have medium or low ML confidence and await review.
            </span>
          </div>
          <Button size="sm" variant="secondary" onClick={() => navigate('/app/transactions?needs_verification=true')}>
            Review Now
          </Button>
        </div>
      )}

      {/* 6 Financial Intelligence Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        <MetricCard
          label="Total Income"
          value={formatINR(s.total_income)}
          accent="emerald"
          icon={<ArrowUpRight className="h-4 w-4" />}
          trend={
            incomeDelta !== null
              ? { label: `${incomeDelta >= 0 ? '+' : ''}${incomeDelta.toFixed(1)}% vs prev mo`, positive: incomeDelta >= 0 }
              : undefined
          }
          subtitle="Verified inflows"
        />

        <MetricCard
          label="Total Expenses"
          value={formatINR(s.total_expenses)}
          accent="rose"
          icon={<ArrowDownRight className="h-4 w-4" />}
          trend={
            expenseDelta !== null
              ? { label: `${expenseDelta >= 0 ? '+' : ''}${expenseDelta.toFixed(1)}% vs prev mo`, positive: expenseDelta <= 0 }
              : undefined
          }
          subtitle={`Expense Ratio: ${formatPercent(s.expense_ratio)}`}
        />

        <MetricCard
          label="Net Savings"
          value={
            <span className={s.net_savings >= 0 ? 'text-[#D8F34A]' : 'text-rose-400'}>
              {formatINR(s.net_savings)}
            </span>
          }
          accent="lime"
          icon={<Wallet className="h-4 w-4" />}
          subtitle={s.net_savings >= 0 ? 'Positive cash surplus retained' : 'Net deficit over selected period'}
        />

        <MetricCard
          label="Savings Rate"
          value={formatPercent(s.savings_rate)}
          accent="blue"
          icon={<PiggyBank className="h-4 w-4" />}
          subtitle="Percentage of income preserved"
        />

        <GlassCard hoverLift className="relative overflow-hidden">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -top-12 -right-12 h-28 w-28 rounded-full opacity-20 blur-2xl"
            style={{ background: '#805AD5' }}
          />
          <div className="relative">
            <div className="flex items-center justify-between gap-2 mb-2.5">
              <span className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#94A3B8]">
                Budget Usage ({s.budget_month})
              </span>
              <Badge tone={s.monthly_budget_usage !== null && s.monthly_budget_usage >= 90 ? 'red' : 'purple'}>
                {s.monthly_budget_usage !== null ? formatPercent(s.monthly_budget_usage) : 'Not Set'}
              </Badge>
            </div>
            <div className="flex items-end justify-between gap-2">
              <div className="font-display text-2xl sm:text-[26px] font-bold tracking-tight text-[#F8FAFC] tabular-nums">
                {s.monthly_budget_usage !== null ? `${s.monthly_budget_usage.toFixed(1)}%` : '—'}
              </div>
              <button
                onClick={() => navigate('/app/budgets')}
                className="text-[11px] text-[#B794F4] hover:underline flex items-center gap-1"
              >
                <Target className="h-3 w-3" /> Manage
              </button>
            </div>
            <div className="w-full h-1.5 bg-white/[0.08] rounded-full mt-3 overflow-hidden">
              <div
                className="h-full rounded-full transition-all duration-500"
                style={{
                  width: `${Math.min(100, s.monthly_budget_usage || 0)}%`,
                  background:
                    s.monthly_budget_usage !== null && s.monthly_budget_usage >= 100
                      ? '#FB7185'
                      : 'linear-gradient(90deg, #3978FF, #805AD5)',
                }}
              />
            </div>
          </div>
        </GlassCard>

        <MetricCard
          label="Verified Entries"
          value={s.transaction_count}
          accent="blue"
          icon={<Receipt className="h-4 w-4" />}
          onClick={() => navigate('/app/transactions')}
          subtitle={<span className="text-[#7BA4FF] hover:underline">Drill down to activity terminal →</span>}
        />
      </div>

      {/* Primary Charts */}
      <div className="grid lg:grid-cols-3 gap-6">
        <GlassCard elevated className="lg:col-span-2">
          <SectionHeading
            title="Income vs Expenditure"
            subtitle="Monthly cashflow trajectory across imported statements"
            right={
              <div className="flex items-center gap-3 text-[11px] text-[#94A3B8]">
                <span className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-emerald-400" /> Income
                </span>
                <span className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-[#3978FF]" /> Expenses
                </span>
              </div>
            }
          />
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={overview.monthly_trends} barGap={6}>
                <defs>
                  <linearGradient id="ovIncomeBar" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#34D399" stopOpacity={0.95} />
                    <stop offset="100%" stopColor="#059669" stopOpacity={0.55} />
                  </linearGradient>
                  <linearGradient id="ovExpenseBar" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#3978FF" stopOpacity={0.95} />
                    <stop offset="100%" stopColor="#2563EB" stopOpacity={0.55} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                <XAxis dataKey="month" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
                <Bar dataKey="income" name="Income" fill="url(#ovIncomeBar)" radius={[6, 6, 0, 0]} />
                <Bar dataKey="expenses" name="Expenses" fill="url(#ovExpenseBar)" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard elevated>
          <SectionHeading title="Category Distribution" subtitle="Click any segment to filter ledger" />
          <div className="h-52 relative">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={overview.category_breakdown.slice(0, 7)}
                  dataKey="amount"
                  nameKey="category"
                  innerRadius={56}
                  outerRadius={82}
                  paddingAngle={3}
                  stroke="rgba(5,6,10,0.6)"
                  strokeWidth={2}
                  onClick={(entry) => navigate(`/app/transactions?category=${encodeURIComponent(entry.category)}`)}
                >
                  {overview.category_breakdown.slice(0, 7).map((_, idx) => (
                    <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} cursor="pointer" />
                  ))}
                </Pie>
                <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
              </PieChart>
            </ResponsiveContainer>
            <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-[10px] uppercase tracking-[0.14em] text-[#94A3B8]">Outflow</span>
              <span className="font-display text-sm font-bold text-[#F8FAFC] tabular-nums">
                {formatINR(s.total_expenses, true)}
              </span>
            </div>
          </div>
          <div className="space-y-1.5 mt-3 max-h-32 overflow-y-auto pr-1">
            {overview.category_breakdown.slice(0, 5).map((c, idx) => (
              <button
                key={c.category}
                onClick={() => navigate(`/app/transactions?category=${encodeURIComponent(c.category)}`)}
                className="w-full flex items-center justify-between text-xs hover:bg-white/[0.04] px-2.5 py-1.5 rounded-lg transition-colors"
              >
                <span className="flex items-center gap-2 text-[#94A3B8] truncate">
                  <span className="h-2 w-2 rounded-full shrink-0" style={{ backgroundColor: CHART_COLORS[idx % CHART_COLORS.length] }} />
                  <span className="truncate text-[#F8FAFC]">{c.category}</span>
                </span>
                <span className="text-[#F8FAFC] font-medium tabular-nums shrink-0 ml-2">
                  {formatINR(c.amount, true)} <span className="text-[#94A3B8]">({c.percentage}%)</span>
                </span>
              </button>
            ))}
          </div>
        </GlassCard>
      </div>

      {/* Secondary Charts: Savings Trend & Daily Patterns */}
      <div className="grid lg:grid-cols-2 gap-6">
        <GlassCard>
          <SectionHeading title="Net Savings Progression" subtitle="Monthly retained surplus trend" />
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={overview.monthly_trends}>
                <defs>
                  <linearGradient id="ovSavingsArea" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#D8F34A" stopOpacity={0.32} />
                    <stop offset="100%" stopColor="#D8F34A" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                <XAxis dataKey="month" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
                <Area
                  type="monotone"
                  dataKey="net_savings"
                  name="Net Savings"
                  stroke="#D8F34A"
                  strokeWidth={2.2}
                  fill="url(#ovSavingsArea)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <SectionHeading title="Daily Spending Velocity" subtitle="Recent 31-day daily outflow distribution" />
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={overview.daily_patterns}>
                <defs>
                  <linearGradient id="ovDailyBar" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#805AD5" stopOpacity={0.95} />
                    <stop offset="100%" stopColor="#3978FF" stopOpacity={0.65} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                <XAxis dataKey="date" stroke="#94A3B8" fontSize={10} tickLine={false} axisLine={false} />
                <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
                <Bar dataKey="expenses" name="Daily Spend" fill="url(#ovDailyBar)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      {/* Top Merchants & Financial Health Score */}
      <div className="grid lg:grid-cols-2 gap-6">
        <GlassCard>
          <SectionHeading title="Top Merchants by Spend" subtitle="Highest-volume counterparties" />
          {overview.top_merchants.length === 0 ? (
            <p className="text-sm text-[#94A3B8] py-4">No merchant expense totals in this filter window.</p>
          ) : (
            <div className="space-y-3.5">
              {overview.top_merchants.map((m, idx) => (
                <div key={m.merchant} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <span className="h-5 w-5 rounded-md bg-white/[0.04] border border-white/[0.08] flex items-center justify-center text-[10px] font-semibold text-[#94A3B8] tabular-nums">
                        {idx + 1}
                      </span>
                      <div className="min-w-0">
                        <div className="text-sm font-medium text-[#F8FAFC] truncate">{m.merchant}</div>
                        <div className="text-[11px] text-[#94A3B8]">{m.category} · {m.count} txn(s)</div>
                      </div>
                    </div>
                    <div className="text-sm font-semibold text-[#F8FAFC] tabular-nums shrink-0 ml-3">
                      {formatINR(m.amount)}
                    </div>
                  </div>
                  <div className="w-full h-1 bg-white/[0.05] rounded-full overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-[#3978FF] to-[#805AD5]"
                      style={{ width: `${Math.min(100, (m.amount / topMerchantMax) * 100)}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </GlassCard>

        {healthScore && (
          <GlassCard elevated>
            <SectionHeading
              title={
                <span className="flex items-center gap-2">
                  <HeartPulse className="h-4 w-4 text-[#D8F34A]" />
                  Financial Health Index
                </span>
              }
              subtitle="Explainable multi-factor score"
              right={
                <Badge tone="lime">
                  <span className="tabular-nums">{healthScore.score} / 100 · {healthScore.grade}</span>
                </Badge>
              }
            />
            <div className="space-y-3.5">
              {healthScore.dimensions.map((d) => (
                <div key={d.name}>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="text-[#F8FAFC] font-medium">{d.name}</span>
                    <span className="text-[#94A3B8] tabular-nums">{d.score} / {d.max_score}</span>
                  </div>
                  <div className="w-full h-1.5 bg-white/[0.08] rounded-full overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-[#3978FF] to-[#D8F34A] transition-all duration-500"
                      style={{ width: `${Math.min(100, (d.score / d.max_score) * 100)}%` }}
                    />
                  </div>
                  <p className="text-[11px] text-[#94A3B8] mt-1">{d.detail}</p>
                </div>
              ))}
            </div>
            <p className="text-[11px] text-[#64748B] mt-4 pt-3 border-t border-white/[0.06]">{healthScore.disclaimer}</p>
          </GlassCard>
        )}
      </div>
    </PageTransition>
  )
}
