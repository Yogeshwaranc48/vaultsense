import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ArrowUpRight, Info, PiggyBank, TrendingDown, TrendingUp, UploadCloud } from 'lucide-react'
import { predictionsApi } from '../api/endpoints'
import type { SavingsPrediction } from '../types'
import { formatINR } from '../utils/format'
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

export const SavingsPredictionPage: React.FC = () => {
  const navigate = useNavigate()
  const [pred, setPred] = useState<SavingsPrediction | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    predictionsApi
      .savings()
      .then((res) => setPred(res.data))
      .finally(() => setLoading(false))
  }, [])

  if (loading && !pred) {
    return (
      <PageTransition>
        <PageHeader
          eyebrow="Future Wealth Analytics"
          title="Savings & Expense Prediction"
          subtitle="Computing statistical cashflow trajectory..."
        />
        <PageLoadingSkeleton cards={3} rows={2} />
      </PageTransition>
    )
  }
  if (!pred) return null

  const forecastLabel = `${pred.prediction_period} (Est.)`
  const chartData = [
    ...pred.historical_months.map((m) => ({
      month: m.month,
      expenses: m.expenses,
      savings: m.net_savings,
    })),
    ...(pred.has_sufficient_data
      ? [
          {
            month: forecastLabel,
            expenses: pred.predicted_expenses,
            savings: pred.predicted_savings,
          },
        ]
      : []),
  ]

  const maxCatExpected = Math.max(...(pred.expected_category_expenditure.map((c) => c.expected_amount) || [1]), 1)

  return (
    <PageTransition className="space-y-7">
      <PageHeader
        eyebrow="Future Wealth Analytics"
        title="Savings & Expense Prediction"
        subtitle={
          <>
            Forecast period: <strong className="text-[#F8FAFC] tabular-nums">{pred.prediction_period}</strong> · Method:{' '}
            {pred.method}
          </>
        }
        actions={<Badge tone="blue">{pred.months_analyzed} historical month(s)</Badge>}
      />

      {!pred.has_sufficient_data && pred.historical_months.length === 0 ? (
        <EmptyState
          icon={<TrendingUp className="h-6 w-6" />}
          title="Insufficient Historical Data for Forecasting"
          description="Upload at least one statement with historical transactions so VaultSense can calculate expense baselines, uncertainty bands, and savings projections."
          action={
            <Button variant="lime" onClick={() => navigate('/app/upload')}>
              <UploadCloud className="h-4 w-4" /> Upload Statement
            </Button>
          }
        />
      ) : (
        <>
          <div className="grid sm:grid-cols-3 gap-4">
            <MetricCard
              label="Estimated Income"
              value={<span className="text-emerald-400">{formatINR(pred.predicted_income)}</span>}
              accent="emerald"
              icon={<ArrowUpRight className="h-4 w-4" />}
              subtitle="Projected next-period inflow"
            />
            <MetricCard
              label="Estimated Expenses"
              value={formatINR(pred.predicted_expenses)}
              accent="blue"
              icon={<TrendingDown className="h-4 w-4" />}
              subtitle={
                <span className="tabular-nums">
                  Range: {formatINR(pred.expense_lower_bound, true)} – {formatINR(pred.expense_upper_bound, true)}
                </span>
              }
            />
            <MetricCard
              label="Estimated Potential Savings"
              value={
                <span className={pred.predicted_savings >= 0 ? 'text-[#D8F34A]' : 'text-rose-400'}>
                  {formatINR(pred.predicted_savings)}
                </span>
              }
              accent="lime"
              icon={<PiggyBank className="h-4 w-4" />}
              subtitle={
                <span className="tabular-nums">
                  Range: {formatINR(pred.savings_lower_bound, true)} – {formatINR(pred.savings_upper_bound, true)}
                </span>
              }
            />
          </div>

          {chartData.length > 0 && (
            <GlassCard elevated>
              <SectionHeading
                title={
                  <span className="flex items-center gap-2">
                    <TrendingUp className="h-4 w-4 text-[#D8F34A]" />
                    Spending & Savings Trajectory
                  </span>
                }
                subtitle="Observed monthly history vs projected estimate (non-guaranteed statistical estimate)"
                right={
                  <div className="flex items-center gap-3 text-[11px] text-[#94A3B8]">
                    <span className="flex items-center gap-1.5">
                      <span className="h-2 w-2 rounded-full bg-[#3978FF]" /> Expenses
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="h-2 w-2 rounded-full bg-[#D8F34A]" /> Savings
                    </span>
                  </div>
                }
              />
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData}>
                    <defs>
                      <linearGradient id="predExpArea" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#3978FF" stopOpacity={0.3} />
                        <stop offset="100%" stopColor="#3978FF" stopOpacity={0.02} />
                      </linearGradient>
                      <linearGradient id="predSavArea" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#D8F34A" stopOpacity={0.28} />
                        <stop offset="100%" stopColor="#D8F34A" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                    <XAxis dataKey="month" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                    <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                    <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
                    {pred.has_sufficient_data && (
                      <ReferenceLine
                        x={forecastLabel}
                        stroke="#805AD5"
                        strokeDasharray="4 4"
                        label={{ value: 'Projected', fill: '#B794F4', fontSize: 10, position: 'top' }}
                      />
                    )}
                    <Area
                      type="monotone"
                      dataKey="expenses"
                      name="Expenses"
                      stroke="#3978FF"
                      strokeWidth={2}
                      fill="url(#predExpArea)"
                    />
                    <Area
                      type="monotone"
                      dataKey="savings"
                      name="Savings"
                      stroke="#D8F34A"
                      strokeWidth={2}
                      fill="url(#predSavArea)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </GlassCard>
          )}

          <div className="grid lg:grid-cols-2 gap-6">
            <GlassCard>
              <SectionHeading title="Expected Category Expenditure" subtitle="Baseline next-month projection by category" />
              {pred.expected_category_expenditure.length === 0 ? (
                <p className="text-xs text-[#94A3B8]">No category baseline available yet.</p>
              ) : (
                <div className="space-y-3">
                  {pred.expected_category_expenditure.map((c) => (
                    <div key={c.category} className="space-y-1.5">
                      <div className="flex justify-between items-center text-sm">
                        <span className="text-[#F8FAFC]">
                          {c.category} <span className="text-xs text-[#94A3B8] tabular-nums">({c.months_observed} mo)</span>
                        </span>
                        <span className="font-semibold text-[#F8FAFC] tabular-nums">{formatINR(c.expected_amount)}</span>
                      </div>
                      <div className="w-full h-1 bg-white/[0.06] rounded-full overflow-hidden">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-[#3978FF] to-[#805AD5]"
                          style={{ width: `${Math.min(100, (c.expected_amount / maxCatExpected) * 100)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </GlassCard>

            <GlassCard elevated>
              <SectionHeading title="Budget Risk & Model Limitations" subtitle="Threshold pressure and forecast boundaries" />
              {pred.budget_risks.length > 0 && (
                <div className="space-y-2.5 mb-4">
                  {pred.budget_risks.map((r) => (
                    <div
                      key={r.category}
                      className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.07] flex justify-between items-center gap-3 text-xs"
                    >
                      <div>
                        <div className="font-semibold text-[#F8FAFC]">{r.category}</div>
                        <div className="text-[#94A3B8] tabular-nums mt-0.5">
                          Projected {formatINR(r.projected_spend)} vs Limit {formatINR(r.budget_limit)}
                        </div>
                      </div>
                      <Badge tone={r.risk_level === 'high' ? 'red' : r.risk_level === 'medium' ? 'amber' : 'green'}>
                        <span className="tabular-nums">
                          {r.projected_utilisation_percent}% ({r.risk_level} risk)
                        </span>
                      </Badge>
                    </div>
                  ))}
                </div>
              )}
              <div className="p-4 rounded-xl bg-[#3978FF]/[0.08] border border-[#3978FF]/25 space-y-1.5">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-[#7BA4FF]">
                  <Info className="h-4 w-4" /> Model Assumptions & Limitations
                </div>
                {pred.limitations.map((lim, i) => (
                  <p key={i} className="text-xs text-[#94A3B8] leading-relaxed">
                    • {lim}
                  </p>
                ))}
              </div>
            </GlassCard>
          </div>
        </>
      )}
    </PageTransition>
  )
}
