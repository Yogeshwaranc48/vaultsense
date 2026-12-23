import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Calculator,
  Calendar,
  CheckCircle2,
  Clock,
  Eye,
  FileSpreadsheet,
  FlaskConical,
  GitMerge,
  Info,
  Layers,
  PiggyBank,
  RotateCcw,
  Sparkles,
  TrendingUp,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { subscriptionsApi } from '../../api/endpoints'
import type {
  F2DemoPreview,
  F2RecurringPayment,
  F2SavingsEstimate,
  F2SubscriptionIntelligence,
} from '../../types'
import { useToastStore } from '../../store/useToastStore'
import { extractApiError, formatINR } from '../../utils/format'
import {
  Badge,
  Button,
  EmptyState,
  GlassCard,
  MetricCard,
  Modal,
  SectionHeading,
  VAULT_TOOLTIP_STYLE,
} from '../ui/DesignSystem'

export const F2IntelligencePanel: React.FC<{ onDataMutated?: () => void }> = ({ onDataMutated }) => {
  const toast = useToastStore()
  const [demoMode, setDemoMode] = useState(false)
  const [intel, setIntel] = useState<F2SubscriptionIntelligence | null>(null)
  const [loading, setLoading] = useState(true)
  const [demoBusy, setDemoBusy] = useState(false)

  const [demoPreview, setDemoPreview] = useState<F2DemoPreview | null>(null)
  const [evidenceTarget, setEvidenceTarget] = useState<F2RecurringPayment | null>(null)
  const [reviewStatusInput, setReviewStatusInput] = useState<F2RecurringPayment['user_status']>('reviewed')
  const [reviewNotesInput, setReviewNotesInput] = useState('')
  const [savingReview, setSavingReview] = useState(false)

  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [savingsEstimate, setSavingsEstimate] = useState<F2SavingsEstimate | null>(null)

  const loadIntelligence = async (useDemo: boolean) => {
    setLoading(true)
    try {
      const res = await subscriptionsApi.intelligence(useDemo)
      setIntel(res.data)
      const defaultIds = res.data.recurring_payments
        .filter((r) => r.user_status === 'potentially_unnecessary' || r.is_potentially_forgotten)
        .map((r) => r.recurring_id)
      setSelectedIds(defaultIds)
      if (defaultIds.length > 0) {
        const savRes = await subscriptionsApi.estimateSavings(defaultIds, useDemo)
        setSavingsEstimate(savRes.data)
      } else {
        setSavingsEstimate(null)
      }
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadIntelligence(demoMode)
  }, [demoMode])

  const handleToggleSavingsId = async (id: string) => {
    const next = selectedIds.includes(id) ? selectedIds.filter((x) => x !== id) : [...selectedIds, id]
    setSelectedIds(next)
    try {
      const res = await subscriptionsApi.estimateSavings(next, demoMode)
      setSavingsEstimate(res.data)
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const handleOpenEvidence = (item: F2RecurringPayment) => {
    setEvidenceTarget(item)
    setReviewStatusInput(item.user_status)
    setReviewNotesInput(item.notes || '')
  }

  const handleSaveReview = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!evidenceTarget) return
    setSavingReview(true)
    try {
      await subscriptionsApi.review(evidenceTarget.recurring_id, reviewStatusInput, reviewNotesInput, demoMode)
      toast.push('success', `Saved review status for ${evidenceTarget.merchant}.`)
      setEvidenceTarget(null)
      await loadIntelligence(demoMode)
      if (!demoMode) onDataMutated?.()
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setSavingReview(false)
    }
  }

  const handleMergeAlias = async (source: string, target: string) => {
    try {
      const res = await subscriptionsApi.mergeMerchant(source, target, demoMode)
      setIntel(res.data)
      toast.push('success', `Merged '${source}' under '${target}'.`)
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const handlePreviewDemo = async () => {
    setDemoBusy(true)
    try {
      const res = await subscriptionsApi.demoPreview()
      setDemoPreview(res.data)
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setDemoBusy(false)
    }
  }

  const handleRunDemo = async () => {
    setDemoBusy(true)
    try {
      const res = await subscriptionsApi.demoRun()
      setDemoMode(true)
      setIntel(res.data.intelligence)
      const defaultIds = res.data.intelligence.recurring_payments
        .filter((r) => r.user_status === 'potentially_unnecessary' || r.is_potentially_forgotten)
        .map((r) => r.recurring_id)
      setSelectedIds(defaultIds)
      if (defaultIds.length > 0) {
        const savRes = await subscriptionsApi.estimateSavings(defaultIds, true)
        setSavingsEstimate(savRes.data)
      } else {
        setSavingsEstimate(null)
      }
      toast.push(
        'success',
        `Loaded synthetic demo statement (${res.data.statement.imported_count} txns imported via live CSV & recurring pipeline).`
      )
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setDemoBusy(false)
    }
  }

  const handleResetDemo = async () => {
    setDemoBusy(true)
    try {
      await subscriptionsApi.demoReset()
      setDemoMode(false)
      toast.push('info', 'Synthetic demo data reset cleanly; your real vault data is untouched.')
      await loadIntelligence(false)
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setDemoBusy(false)
    }
  }

  const sum = intel?.summary
  const lifetimeSpending =
    sum?.lifetime_spending ??
    (intel?.recurring_payments ?? []).reduce((acc, item) => acc + (item.historical_total || 0), 0)
  const duplicateOverlaps = intel?.duplicate_overlaps ?? []
  const categoryGroups = intel?.service_category_groups ?? []
  const futurePredictions = intel?.future_predictions ?? []
  const hasPredictionData = sum?.has_sufficient_prediction_data ?? futurePredictions.length > 0
  const predictionMessage = sum?.prediction_message || 'Not enough data to predict'

  return (
    <div className="space-y-6">
      {/* Scope & Judge Demo Control Bar */}
      <GlassCard elevated className={demoMode ? 'border-[#D8F34A]/35' : ''}>
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#7BA4FF]">
                Where Did My Salary Go? · Recurring & Price Hike Engine
              </span>
              {demoMode ? (
                <Badge tone="lime">Synthetic Demo Mode (Isolated)</Badge>
              ) : (
                <Badge tone="blue">Live Vault Records</Badge>
              )}
            </div>
            <p className="text-xs text-[#94A3B8]">
              Calendar-aware 3+ monthly charge detection, payee alias normalisation, single/multi-step price increase alerts, and annual cost estimates.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setDemoMode(false)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition-colors ${
                !demoMode
                  ? 'bg-[#3978FF]/20 border-[#3978FF]/50 text-[#F8FAFC]'
                  : 'bg-white/[0.03] border-white/[0.08] text-[#94A3B8] hover:text-[#F8FAFC]'
              }`}
            >
              My Vault Data
            </button>
            <Button size="sm" variant="secondary" onClick={handlePreviewDemo} loading={demoBusy}>
              <FileSpreadsheet className="h-3.5 w-3.5" /> Preview Sample CSV
            </Button>
            <Button size="sm" variant="lime" onClick={handleRunDemo} loading={demoBusy}>
              <FlaskConical className="h-3.5 w-3.5" /> Load Sample Statement
            </Button>
            {(demoMode || (sum && demoMode)) && (
              <Button size="sm" variant="ghost" onClick={handleResetDemo} loading={demoBusy}>
                <RotateCcw className="h-3.5 w-3.5" /> Reset Demo
              </Button>
            )}
          </div>
        </div>
      </GlassCard>

      {loading && !intel ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="glass-panel rounded-[18px] p-5 h-28 vs-skeleton" />
          ))}
        </div>
      ) : !intel || !sum || (sum.recurring_count === 0 && sum.possible_count === 0 && sum.irregular_repeated_count === 0) ? (
        <div className="space-y-4">
          <EmptyState
            icon={<Sparkles className="h-6 w-6" />}
            title="No Recurring Commitments Detected Yet"
            description="Upload bank statements or Date/Payee/Amount CSVs with repeated weekly, monthly, or yearly payments—or click 'Load Sample Statement' above to evaluate the engine."
            action={
              <Button variant="lime" onClick={handleRunDemo} loading={demoBusy}>
                <FlaskConical className="h-4 w-4" /> Load 200-Txn Sample Statement
              </Button>
            }
          />
          <GlassCard className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 text-xs text-[#94A3B8]">
              <Calendar className="h-4 w-4 text-[#7BA4FF] shrink-0" />
              <div>
                <span className="font-semibold text-[#F8FAFC]">Future Expense Prediction:</span>{' '}
                <span>{predictionMessage}</span>
              </div>
            </div>
            <Badge tone="neutral">Requires recurring history</Badge>
          </GlassCard>
        </div>
      ) : (
        <>
          {/* Summary KPI Strip */}
          <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <MetricCard
              label="Monthly Recurring"
              value={formatINR(sum.total_monthly_commitments)}
              accent="blue"
              icon={<Sparkles className="h-4 w-4" />}
              subtitle={
                sum.salary_share_percent != null
                  ? `~${sum.salary_share_percent}% of avg monthly inflow`
                  : `${sum.recurring_count} confirmed service(s)`
              }
            />
            <MetricCard
              label="Estimated Annual Cost"
              value={<span className="text-[#D8F34A]">{formatINR(sum.estimated_annual_cost)}</span>}
              accent="lime"
              icon={<TrendingUp className="h-4 w-4" />}
              subtitle="Estimate: Latest monthly × 12"
            />
            <MetricCard
              label="Price Increases Flagged"
              value={sum.price_increase_events_count}
              accent={sum.price_increase_events_count > 0 ? 'rose' : 'emerald'}
              icon={<AlertTriangle className="h-4 w-4" />}
              subtitle={`${sum.price_increase_subscriptions} subscription(s) increased`}
            />
            <MetricCard
              label="Potential Annual Savings"
              value={formatINR(savingsEstimate?.potential_annual_savings ?? sum.potential_annual_savings)}
              accent="purple"
              icon={<PiggyBank className="h-4 w-4" />}
              subtitle={`Est. ${formatINR(savingsEstimate?.potential_monthly_savings ?? sum.potential_monthly_savings)}/mo (${selectedIds.length} selected)`}
            />
          </div>

          {/* Integrated Summary Strip: Lifetime Spend, 30-Day Forecast & Category Overlaps */}
          <div className="grid sm:grid-cols-3 gap-4">
            <GlassCard className="py-4 px-5 flex items-center justify-between gap-3">
              <div>
                <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">Total Subscriptions & Lifetime</div>
                <div className="font-display text-lg font-bold text-[#F8FAFC] tabular-nums mt-0.5">
                  {sum.recurring_count} Active · {formatINR(lifetimeSpending)}
                </div>
                <div className="text-[11px] text-[#94A3B8]">
                  {sum.potentially_forgotten_count > 0
                    ? `${sum.potentially_forgotten_count} flagged Review Needed`
                    : 'All subscriptions accounted for'}
                </div>
              </div>
              <Badge tone={sum.potentially_forgotten_count > 0 ? 'amber' : 'green'}>
                {sum.potentially_forgotten_count > 0 ? 'Review Needed' : 'Monitored'}
              </Badge>
            </GlassCard>

            <GlassCard className="py-4 px-5 flex items-center justify-between gap-3">
              <div>
                <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">Next 30 Days Predicted</div>
                <div className="font-display text-lg font-bold text-[#7BA4FF] tabular-nums mt-0.5">
                  {hasPredictionData ? formatINR(sum.predicted_next_30_days_total ?? 0) : '—'}
                </div>
                <div className="text-[11px] text-[#94A3B8]">
                  {hasPredictionData
                    ? `${sum.due_within_7_days_count ?? 0} payment(s) due within 7 days`
                    : predictionMessage}
                </div>
              </div>
              <Badge tone={(sum.due_within_7_days_count ?? 0) > 0 ? 'amber' : 'blue'}>
                <Clock className="h-3 w-3 mr-1 inline" />
                30d Forecast
              </Badge>
            </GlassCard>

            <GlassCard className="py-4 px-5 flex items-center justify-between gap-3">
              <div>
                <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">Duplicate Category Overlaps</div>
                <div className="font-display text-lg font-bold text-[#F8FAFC] tabular-nums mt-0.5">
                  {duplicateOverlaps.length} Category Group(s)
                </div>
                <div className="text-[11px] text-[#94A3B8]">
                  {duplicateOverlaps.length > 0
                    ? `${duplicateOverlaps.reduce((a, g) => a + g.service_count, 0)} overlapping services flagged`
                    : 'No duplicate category overlaps'}
                </div>
              </div>
              <Badge tone={duplicateOverlaps.length > 0 ? 'amber' : 'green'}>
                {duplicateOverlaps.length > 0 ? 'Possible Overlap' : 'Clean'}
              </Badge>
            </GlassCard>
          </div>

          {/* Price Increase Alerts Panel */}
          {intel.price_increase_alerts.length > 0 && (
            <GlassCard elevated className="border-rose-500/30">
              <SectionHeading
                title={
                  <span className="flex items-center gap-2 text-rose-300">
                    <AlertTriangle className="h-4 w-4 text-rose-400" />
                    Recurring Price Increase Alerts
                  </span>
                }
                subtitle="Detected rate increases with previous-price vs current projected annual cost impact"
                right={<Badge tone="red">{sum.price_increase_events_count} hike event(s)</Badge>}
              />
              <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
                {intel.price_increase_alerts.map((alert) => (
                  <div
                    key={alert.recurring_id}
                    className="p-4 rounded-xl bg-rose-500/[0.06] border border-rose-500/25 space-y-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-display font-semibold text-[#F8FAFC]">{alert.merchant}</span>
                      <Badge tone="red">
                        +{alert.percentage_increase.toFixed(2)}% ({alert.increase_count}x)
                      </Badge>
                    </div>
                    <div className="text-xs text-[#E2E8F0] tabular-nums">
                      {formatINR(alert.first_price)} →{' '}
                      <strong className="text-rose-300">{formatINR(alert.current_price)}</strong>/mo
                      {alert.previous_annual_cost != null && (
                        <div className="text-[11px] text-[#94A3B8] mt-1">
                          Annual cost: {formatINR(alert.previous_annual_cost)} →{' '}
                          <span className="text-[#F8FAFC] font-medium">{formatINR(alert.annual_cost)}</span> (+
                          {formatINR(alert.annual_cost_increase)}/yr)
                        </div>
                      )}
                    </div>
                    <div className="space-y-1 pt-1 border-t border-white/[0.07]">
                      {alert.events.map((ev, i) => (
                        <p key={i} className="text-[11px] text-rose-200/90 leading-relaxed">
                          • {ev.message}
                        </p>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </GlassCard>
          )}

          {/* Charts: Monthly Subscription Timeline + Merchant Annual Cost */}
          {intel.recurring_payments.length > 0 && (
            <div className="grid lg:grid-cols-2 gap-6">
              <GlassCard>
                <SectionHeading
                  title="Monthly Subscription Expenditure"
                  subtitle="Observed recurring outflow progression across months"
                />
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={intel.monthly_timeline}>
                      <defs>
                        <linearGradient id="f2SubArea" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="#3978FF" stopOpacity={0.35} />
                          <stop offset="100%" stopColor="#3978FF" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                      <XAxis dataKey="month" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                      <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                      <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
                      <Area
                        type="monotone"
                        dataKey="subscription_spend"
                        name="Recurring Spend"
                        stroke="#3978FF"
                        strokeWidth={2}
                        fill="url(#f2SubArea)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </GlassCard>

              <GlassCard>
                <SectionHeading
                  title="Estimated Annual Cost by Payee"
                  subtitle="Projected 12-month cost from latest charge"
                />
                <div className="h-60">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={intel.recurring_payments.slice(0, 8)} layout="vertical" margin={{ left: 10, right: 16 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" horizontal={false} />
                      <XAxis type="number" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                      <YAxis
                        type="category"
                        dataKey="merchant"
                        width={110}
                        stroke="#94A3B8"
                        fontSize={11}
                        tickLine={false}
                        axisLine={false}
                      />
                      <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
                      <Bar dataKey="annual_cost" name="Est. Annual Cost" fill="#D8F34A" radius={[0, 6, 6, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </GlassCard>
            </div>
          )}

          {/* Confirmed Recurring Payments Table + Interactive Savings Selection */}
          {intel.recurring_payments.length > 0 && (
            <GlassCard elevated padding="p-0" className="overflow-hidden">
              <div className="p-5 pb-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-white/[0.07]">
                <div>
                  <h3 className="font-display text-base font-semibold text-[#F8FAFC]">
                    Forgotten Subscription & Recurring Monitor (Weekly, Monthly & Yearly)
                  </h3>
                  <p className="text-xs text-[#94A3B8]">
                    Select subscriptions to calculate potential savings, inspect payment history & lifetime spend, or mark Review Needed status.
                  </p>
                </div>
                <div className="flex items-center gap-2 text-xs tabular-nums">
                  <Calculator className="h-4 w-4 text-[#D8F34A]" />
                  <span className="text-[#94A3B8]">Selected Estimate:</span>
                  <Badge tone="lime">
                    {formatINR(savingsEstimate?.potential_monthly_savings ?? 0)}/mo ·{' '}
                    {formatINR(savingsEstimate?.potential_annual_savings ?? 0)}/yr
                  </Badge>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#090D18]/90 border-b border-white/[0.08] text-[#94A3B8] uppercase tracking-wider text-[11px]">
                    <tr>
                      <th className="py-3 px-4">Save?</th>
                      <th className="py-3 px-4">Service & Category</th>
                      <th className="py-3 px-4 text-right">Amount / Monthly</th>
                      <th className="py-3 px-4 text-right">Annual & Lifetime</th>
                      <th className="py-3 px-4">First · Last · Duration</th>
                      <th className="py-3 px-4">Price Trend</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4 text-right">Evidence</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.05] tabular-nums">
                    {intel.recurring_payments.map((r) => (
                      <tr key={r.recurring_id} className="hover:bg-white/[0.025] transition-colors">
                        <td className="py-3.5 px-4">
                          <input
                            type="checkbox"
                            checked={selectedIds.includes(r.recurring_id)}
                            onChange={() => handleToggleSavingsId(r.recurring_id)}
                            aria-label={`Select ${r.merchant} for savings estimate`}
                            className="h-4 w-4 accent-[#D8F34A] rounded cursor-pointer"
                          />
                        </td>
                        <td className="py-3.5 px-4">
                          <div className="font-medium text-[#F8FAFC] flex flex-wrap items-center gap-1.5">
                            <span>{r.merchant}</span>
                            {r.service_category && (
                              <Badge tone="blue">{r.service_category}</Badge>
                            )}
                            <Badge tone="neutral">{r.billing_frequency || r.frequency}</Badge>
                            {r.is_potentially_forgotten && (
                              <>
                                <Badge tone="amber">Review Needed</Badge>
                                <Badge tone="amber">Potentially Forgotten Subscription</Badge>
                              </>
                            )}
                          </div>
                          <div className="text-[11px] text-[#94A3B8] mt-0.5">
                            Confidence: {(r.confidence * 100).toFixed(0)}% · Avg interval: {r.avg_interval_days}d · {r.occurrence_count} charges
                          </div>
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <div className="font-semibold text-[#F8FAFC]">{formatINR(r.latest_amount)}</div>
                          <div className="text-[11px] text-[#94A3B8]">{formatINR(r.monthly_cost)}/mo</div>
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <div className="font-semibold text-[#D8F34A]">{formatINR(r.annual_cost)}/yr</div>
                          <div className="text-[11px] text-[#94A3B8]">Spent: {formatINR(r.historical_total)}</div>
                        </td>
                        <td className="py-3.5 px-4 text-[#94A3B8]">
                          <div className="text-[#E2E8F0]">
                            {r.first_payment_date || r.matched_transactions[0]?.date || r.last_payment_date} → {r.last_payment_date}
                          </div>
                          <div className="text-[11px] text-[#94A3B8]">
                            {r.active_duration_label || `${r.occurrence_count}x`}
                          </div>
                        </td>
                        <td className="py-3.5 px-4">
                          {r.has_price_increase ? (
                            <Badge tone="red">
                              +{r.percentage_increase.toFixed(1)}% ({r.increase_count}x)
                            </Badge>
                          ) : r.price_trend === 'price_decrease' ? (
                            <Badge tone="green">Decreased</Badge>
                          ) : r.price_trend === 'pricing_anomaly' ? (
                            <Badge tone="amber">Review Spike</Badge>
                          ) : (
                            <Badge tone="neutral">Stable</Badge>
                          )}
                        </td>
                        <td className="py-3.5 px-4">
                          <Badge
                            tone={
                              r.user_status === 'useful'
                                ? 'green'
                                : r.user_status === 'potentially_unnecessary'
                                ? 'red'
                                : r.is_potentially_forgotten
                                ? 'amber'
                                : r.user_status === 'reviewed'
                                ? 'blue'
                                : 'neutral'
                            }
                          >
                            {r.review_flag === 'Review Needed' && r.user_status === 'unreviewed'
                              ? 'Review Needed'
                              : r.user_status.replace('_', ' ')}
                          </Badge>
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <Button size="sm" variant="secondary" onClick={() => handleOpenEvidence(r)}>
                            <Eye className="h-3.5 w-3.5" /> Inspect
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {savingsEstimate && (
                <div className="px-5 py-3 bg-[#090D18]/80 border-t border-white/[0.06] text-[11px] text-[#94A3B8]">
                  {savingsEstimate.disclaimer}
                </div>
              )}
            </GlassCard>
          )}

          {/* Feature 2 & Feature 3: Duplicate Subscription Detection + Future Expense Prediction */}
          <div className="grid lg:grid-cols-2 gap-6">
            {/* Duplicate Subscription Detection */}
            <GlassCard>
              <SectionHeading
                title={
                  <span className="flex items-center gap-2">
                    <Layers className="h-4 w-4 text-amber-300" />
                    Duplicate Subscription Detection
                  </span>
                }
                subtitle="Subscriptions grouped by service category to spot potential overlaps"
                right={
                  duplicateOverlaps.length > 0 ? (
                    <Badge tone="amber">{duplicateOverlaps.length} Possible Overlap</Badge>
                  ) : (
                    <Badge tone="green">No Overlap</Badge>
                  )
                }
              />

              {duplicateOverlaps.length === 0 ? (
                <div className="space-y-3">
                  <div className="p-4 rounded-xl bg-white/[0.025] border border-white/[0.07] text-xs text-[#94A3B8]">
                    No overlapping services within the same category were detected.
                  </div>
                  {categoryGroups.length > 0 && (
                    <div className="flex flex-wrap gap-2">
                      {categoryGroups.map((cg) => {
                        const catLabel = cg.service_category || cg.category || 'Subscriptions'
                        return (
                          <Badge key={catLabel} tone="neutral">
                            {catLabel}: {cg.service_count} ({formatINR(cg.combined_monthly_cost)}/mo)
                          </Badge>
                        )
                      })}
                    </div>
                  )}
                </div>
              ) : (
                <div className="space-y-3.5">
                  <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/25 text-xs text-amber-200 flex items-start gap-2">
                    <AlertTriangle className="h-4 w-4 text-amber-300 shrink-0 mt-0.5" />
                    <span>You may be paying for similar services. Review whether you need all of them.</span>
                  </div>
                  {duplicateOverlaps.map((grp) => {
                    const catName = grp.service_category || grp.category || 'Subscriptions'
                    return (
                      <div
                        key={catName}
                        className="p-4 rounded-xl bg-white/[0.03] border border-amber-500/25 space-y-2.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="font-display font-semibold text-sm text-[#F8FAFC]">{catName}</span>
                            <Badge tone="amber">{grp.flag}</Badge>
                          </div>
                          <div className="text-xs font-semibold text-[#D8F34A] tabular-nums">
                            Combined: {formatINR(grp.combined_monthly_cost)}/mo
                          </div>
                        </div>
                        <div className="divide-y divide-white/[0.06] text-xs tabular-nums">
                          {grp.services.map((svc) => (
                            <div key={svc.recurring_id} className="py-1.5 flex items-center justify-between gap-2">
                              <span className="text-[#E2E8F0]">
                                {svc.merchant}{' '}
                                <span className="text-[11px] text-[#94A3B8]">
                                  ({svc.frequency || svc.billing_frequency || 'monthly'})
                                </span>
                              </span>
                              <span className="font-medium text-[#F8FAFC]">{formatINR(svc.monthly_cost)}/mo</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </GlassCard>

            {/* Future Expense Prediction */}
            <GlassCard>
              <SectionHeading
                title={
                  <span className="flex items-center gap-2">
                    <Calendar className="h-4 w-4 text-[#7BA4FF]" />
                    Future Expense Prediction
                  </span>
                }
                subtitle={
                  sum.prediction_anchor_mode === 'latest_statement' && sum.prediction_anchor_date
                    ? `Upcoming renewals anchored from latest statement (${sum.prediction_anchor_date})`
                    : 'Next expected recurring charges sorted by nearest date'
                }
                right={
                  hasPredictionData ? (
                    <Badge tone="blue">Next 30d: {formatINR(sum.predicted_next_30_days_total ?? 0)}</Badge>
                  ) : (
                    <Badge tone="neutral">Insufficient History</Badge>
                  )
                }
              />

              {!hasPredictionData || futurePredictions.length === 0 ? (
                <div className="p-5 rounded-xl bg-white/[0.025] border border-white/[0.07] text-center space-y-1.5">
                  <div className="text-sm font-semibold text-[#F8FAFC]">Not enough data to predict</div>
                  <p className="text-xs text-[#94A3B8]">
                    Upload transactions with recurring weekly, monthly, or yearly patterns to estimate upcoming charges.
                  </p>
                </div>
              ) : (
                <div className="space-y-2.5 max-h-96 overflow-y-auto pr-1 tabular-nums">
                  {futurePredictions.map((pred) => (
                    <div
                      key={pred.recurring_id}
                      className={`p-3.5 rounded-xl border flex items-center justify-between gap-3 text-xs ${
                        pred.due_within_7_days
                          ? 'bg-amber-500/[0.08] border-amber-500/35'
                          : 'bg-white/[0.025] border-white/[0.07]'
                      }`}
                    >
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-semibold text-[#F8FAFC]">{pred.payee}</span>
                          <Badge tone="neutral">{pred.frequency}</Badge>
                          {pred.due_within_7_days && (
                            <Badge tone="amber">
                              {pred.days_until_due === 0 ? 'Due Today' : `Due in ${pred.days_until_due}d (≤7d)`}
                            </Badge>
                          )}
                        </div>
                        <div className="text-[11px] text-[#94A3B8]">
                          Expected: <span className="text-[#E2E8F0]">{pred.expected_date}</span>
                          {pred.last_charged_date ? ` · Last charged: ${pred.last_charged_date}` : ''}
                        </div>
                      </div>
                      <div className="text-right shrink-0">
                        <div className="font-display font-bold text-sm text-[#F8FAFC]">
                          {formatINR(pred.estimated_amount)}
                        </div>
                        <div className="text-[11px] text-[#94A3B8]">
                          {pred.days_until_due === 0 ? 'Today' : `in ${pred.days_until_due}d`}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </GlassCard>
          </div>

          {/* Uncertain Merchant Merges + Irregular Spending Distinction + Smart Insights */}
          <div className="grid lg:grid-cols-2 gap-6">
            <GlassCard>
              <SectionHeading
                title="Ordinary Irregular & Non-Monthly Spending"
                subtitle="Same-month clusters & irregular purchases excluded from subscriptions"
              />
              {intel.irregular_repeated_spending.length === 0 ? (
                <p className="text-xs text-[#94A3B8]">No irregular repeated clusters detected.</p>
              ) : (
                <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
                  {intel.irregular_repeated_spending.map((ir) => (
                    <div
                      key={ir.recurring_id}
                      className="p-3 rounded-xl bg-white/[0.025] border border-white/[0.07] space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="font-semibold text-[#F8FAFC]">{ir.merchant}</span>
                        <Badge tone="neutral">{ir.occurrence_count}x · Not Monthly</Badge>
                      </div>
                      <p className="text-[11px] text-[#94A3B8] leading-relaxed">{ir.explanation}</p>
                    </div>
                  ))}
                </div>
              )}

              {intel.uncertain_merchant_groups.length > 0 && (
                <div className="mt-5 pt-4 border-t border-white/[0.07] space-y-2.5">
                  <div className="text-xs font-semibold text-[#7BA4FF] flex items-center gap-1.5">
                    <GitMerge className="h-3.5 w-3.5" /> Review Possible Payee Variants
                  </div>
                  {intel.uncertain_merchant_groups.map((grp) => (
                    <div
                      key={`${grp.primary_merchant}-${grp.similar_merchant}`}
                      className="p-3 rounded-xl bg-[#3978FF]/[0.07] border border-[#3978FF]/25 flex items-center justify-between gap-3 text-xs"
                    >
                      <div>
                        <div className="text-[#F8FAFC] font-medium">
                          {grp.similar_merchant} ≈ {grp.primary_merchant}
                        </div>
                        <div className="text-[11px] text-[#94A3B8]">{grp.reason}</div>
                      </div>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => handleMergeAlias(grp.similar_merchant, grp.primary_merchant)}
                      >
                        Merge
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </GlassCard>

            <GlassCard>
              <SectionHeading
                title="Deterministic Salary & Subscription Insights"
                subtitle="Calculated strictly from verified transaction evidence"
              />
              <div className="space-y-2.5">
                {intel.insights.map((ins, idx) => (
                  <div
                    key={idx}
                    className={`p-3.5 rounded-xl border text-xs ${
                      ins.type === 'price_increase'
                        ? 'bg-rose-500/[0.06] border-rose-500/25'
                        : ins.type === 'savings'
                        ? 'bg-[#D8F34A]/[0.05] border-[#D8F34A]/25'
                        : 'bg-white/[0.03] border-white/[0.07]'
                    }`}
                  >
                    <div className="font-semibold text-[#F8FAFC] mb-1">{ins.title}</div>
                    <p className="text-[#94A3B8] leading-relaxed">{ins.message}</p>
                  </div>
                ))}
              </div>
            </GlassCard>
          </div>
        </>
      )}

      {/* Demo CSV Preview Modal */}
      <Modal
        open={!!demoPreview}
        onClose={() => setDemoPreview(null)}
        title={demoPreview ? `Sample Statement Preview · ${demoPreview.filename}` : 'Sample CSV Preview'}
      >
        {demoPreview && (
          <div className="space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Badge tone="lime">Synthetic Demo Dataset ({demoPreview.total_rows} Rows)</Badge>
              <Button size="sm" variant="lime" onClick={() => { setDemoPreview(null); handleRunDemo() }}>
                Run Live Analysis Pipeline
              </Button>
            </div>
            <div className="p-3 rounded-xl bg-[#05060A] border border-white/10 font-mono text-[11px] text-[#94A3B8] overflow-x-auto max-h-40">
              {demoPreview.csv_sample_lines.map((line, i) => (
                <div key={i} className="whitespace-nowrap">{line}</div>
              ))}
            </div>
            <div className="max-h-60 overflow-y-auto rounded-xl border border-white/10">
              <table className="w-full text-left text-[11px]">
                <thead className="bg-[#090D18] text-[#94A3B8] sticky top-0">
                  <tr>
                    <th className="py-2 px-3">Date</th>
                    <th className="py-2 px-3">Normalised Payee</th>
                    <th className="py-2 px-3">Type</th>
                    <th className="py-2 px-3 text-right">Amount</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.05] tabular-nums">
                  {demoPreview.preview_rows.slice(0, 25).map((r) => (
                    <tr key={r.row_index}>
                      <td className="py-1.5 px-3 text-[#94A3B8]">{r.transaction_date}</td>
                      <td className="py-1.5 px-3 text-[#F8FAFC]">{r.merchant}</td>
                      <td className="py-1.5 px-3">{r.transaction_type}</td>
                      <td className="py-1.5 px-3 text-right text-[#F8FAFC]">{formatINR(r.amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Modal>

      {/* Explainable Evidence & Review Notes Modal */}
      <Modal
        open={!!evidenceTarget}
        onClose={() => setEvidenceTarget(null)}
        title={evidenceTarget ? `Explainable Evidence · ${evidenceTarget.merchant}` : 'Evidence'}
      >
        {evidenceTarget && (
          <div className="space-y-4 text-xs">
            <div className="p-3.5 rounded-xl bg-[#3978FF]/[0.08] border border-[#3978FF]/25 text-[#E2E8F0] leading-relaxed">
              <div className="flex items-center gap-1.5 font-semibold text-[#7BA4FF] mb-1">
                <Info className="h-3.5 w-3.5" /> Detection Reasoning & Cost Formula
              </div>
              {evidenceTarget.explanation}
            </div>

            {evidenceTarget.forgotten_reasons.length > 0 && (
              <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/25 text-amber-200 space-y-1">
                <div className="font-semibold">Forgotten Subscription Signals:</div>
                {evidenceTarget.forgotten_reasons.map((fr, i) => (
                  <div key={i}>• {fr}</div>
                ))}
              </div>
            )}

            <div>
              <div className="font-semibold text-[#F8FAFC] mb-2">Matched Transaction Evidence ({evidenceTarget.matched_transactions.length})</div>
              <div className="max-h-44 overflow-y-auto rounded-xl border border-white/10 divide-y divide-white/[0.06] tabular-nums">
                {evidenceTarget.matched_transactions.map((m, idx) => (
                  <div key={idx} className="px-3 py-2 flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-[#F8FAFC]">{m.date}</div>
                      <div className="text-[11px] text-[#94A3B8] truncate">{m.description}</div>
                    </div>
                    <div className="font-semibold text-[#F8FAFC] shrink-0">{formatINR(m.amount)}</div>
                  </div>
                ))}
              </div>
            </div>

            <form onSubmit={handleSaveReview} className="space-y-3 pt-2 border-t border-white/[0.08]">
              <div>
                <label className="block text-xs text-[#94A3B8] mb-1">Review Classification</label>
                <select
                  value={reviewStatusInput}
                  onChange={(e) => setReviewStatusInput(e.target.value as F2RecurringPayment['user_status'])}
                  className="vs-input w-full px-3 py-2 text-xs"
                >
                  <option value="unreviewed">Unreviewed</option>
                  <option value="reviewed">Reviewed</option>
                  <option value="useful">Useful / Keep</option>
                  <option value="potentially_unnecessary">Potentially Unnecessary</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-[#94A3B8] mb-1">Personal Notes</label>
                <input
                  value={reviewNotesInput}
                  onChange={(e) => setReviewNotesInput(e.target.value)}
                  placeholder="e.g., Shared family plan, check renewal next month"
                  className="vs-input w-full px-3 py-2 text-xs"
                />
              </div>
              <div className="flex justify-end gap-2">
                <Button type="button" variant="ghost" onClick={() => setEvidenceTarget(null)}>Cancel</Button>
                <Button type="submit" variant="lime" loading={savingReview}>
                  <CheckCircle2 className="h-3.5 w-3.5" /> Save Review
                </Button>
              </div>
            </form>
          </div>
        )}
      </Modal>
    </div>
  )
}
