import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Activity, CalendarClock, Check, Layers, Repeat, UploadCloud, X } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { insightsApi } from '../api/endpoints'
import { useToastStore } from '../store/useToastStore'
import { extractApiError, formatINR } from '../utils/format'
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
import { F2IntelligencePanel } from '../components/subscriptions/F2IntelligencePanel'

export const SpendingBehaviourPage: React.FC = () => {
  const navigate = useNavigate()
  const toast = useToastStore()
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const res = await insightsApi.behaviour()
      setData(res.data)
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleConfirmSub = async (id: string, confirm: boolean, dismiss = false) => {
    try {
      await insightsApi.confirmSubscription(id, confirm, dismiss)
      toast.push('success', dismiss ? 'Recurring entry dismissed.' : 'Subscription status confirmed.')
      load()
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  if (loading && !data) {
    return (
      <PageTransition>
        <PageHeader
          eyebrow="Behavioural Analytics"
          title="Spending Behaviour & Subscriptions"
          subtitle="Clustering spending patterns and recurring payments..."
        />
        <PageLoadingSkeleton cards={3} rows={2} />
      </PageTransition>
    )
  }

  const wv = data?.weekend_vs_weekday || { weekend: 0, weekday: 0, weekend_count: 0, weekday_count: 0 }
  const hasAnyBehaviour = Boolean(
    wv.weekday_count > 0 ||
      wv.weekend_count > 0 ||
      data?.clusters?.length > 0 ||
      data?.recurring_subscriptions?.length > 0
  )

  const splitChartData = [
    { label: 'Weekday Spend', amount: wv.weekday, count: wv.weekday_count, fill: '#3978FF' },
    { label: 'Weekend Spend', amount: wv.weekend, count: wv.weekend_count, fill: '#D8F34A' },
  ]

  return (
    <PageTransition className="space-y-7">
      <PageHeader
        eyebrow="Behavioural Analytics"
        title="Spending Behaviour & Subscriptions"
        subtitle="Statistical cadence, spending concentration, K-Means segmentation, and recurring payment intelligence."
      />

      {!hasAnyBehaviour ? (
        <div className="space-y-6">
          <F2IntelligencePanel onDataMutated={load} />
          <EmptyState
            icon={<Activity className="h-6 w-6" />}
            title="Not Enough Behaviour History Yet"
            description="Import statements or record expenses to uncover weekday vs weekend habits, K-Means clusters, and recurring subscriptions."
            action={
              <Button variant="lime" onClick={() => navigate('/app/upload')}>
                <UploadCloud className="h-4 w-4" /> Upload Bank Statement
              </Button>
            }
          />
        </div>
      ) : (
        <>
          <F2IntelligencePanel onDataMutated={load} />
          <div className="grid sm:grid-cols-3 gap-4">
            <MetricCard
              label={`Weekday Spending (${wv.weekday_count} txns)`}
              value={formatINR(wv.weekday)}
              accent="blue"
              icon={<CalendarClock className="h-4 w-4" />}
              subtitle="Monday through Friday activity"
            />
            <MetricCard
              label={`Weekend Spending (${wv.weekend_count} txns)`}
              value={<span className="text-[#D8F34A]">{formatINR(wv.weekend)}</span>}
              accent="lime"
              icon={<Activity className="h-4 w-4" />}
              subtitle="Saturday & Sunday outflow"
            />
            <MetricCard
              label="Top-3 Concentration"
              value={`${data?.spending_concentration?.top3_share_percent?.toFixed(1) || 0}%`}
              accent="purple"
              icon={<Layers className="h-4 w-4" />}
              subtitle="Share held by top 3 categories"
            />
          </div>

          {/* Weekday vs Weekend Visual + Pattern Clusters */}
          <div className="grid lg:grid-cols-3 gap-6">
            <GlassCard>
              <SectionHeading title="Weekday vs Weekend Split" subtitle="Spend cadence comparison" />
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={splitChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                    <XAxis dataKey="label" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                    <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                    <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
                    <Bar dataKey="amount" name="Spend" radius={[6, 6, 0, 0]}>
                      {splitChartData.map((entry) => (
                        <Cell key={entry.label} fill={entry.fill} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </GlassCard>

            <GlassCard elevated className="lg:col-span-2">
              <SectionHeading
                title="Spending Pattern Segments"
                subtitle={data?.clustering_note || 'Statistical & K-Means grouping'}
              />
              {data?.clusters?.length ? (
                <div className="grid sm:grid-cols-2 gap-3.5">
                  {data.clusters.map((cl: any) => (
                    <div
                      key={cl.cluster_id}
                      className="p-4 rounded-xl bg-white/[0.03] border border-white/[0.07] hover:border-white/[0.15] transition-colors"
                    >
                      <div className="flex items-center justify-between gap-2 mb-1.5">
                        <span className="text-xs text-[#D8F34A] font-semibold uppercase tracking-wider">{cl.label}</span>
                        <Badge tone="neutral">{cl.transaction_count} txn(s)</Badge>
                      </div>
                      <div className="font-display text-xl font-bold text-[#F8FAFC] tabular-nums">
                        {formatINR(cl.total_amount)}
                      </div>
                      <div className="text-xs text-[#94A3B8] mt-1 tabular-nums">
                        Avg {formatINR(cl.average_amount)} · Dominant: <span className="text-[#F8FAFC]">{cl.dominant_category}</span>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-[#94A3B8]">More transactions are needed to form meaningful spending clusters.</p>
              )}
            </GlassCard>
          </div>

          {/* Recurring Subscriptions & Repeated Merchants */}
          <div className="grid lg:grid-cols-2 gap-6">
            <GlassCard elevated>
              <SectionHeading
                title={
                  <span className="flex items-center gap-2">
                    <Repeat className="h-4 w-4 text-[#D8F34A]" />
                    Subscription Intelligence
                  </span>
                }
                subtitle="Detected recurring cadences requiring verification"
                right={<Badge tone="lime">Est. {formatINR(data?.estimated_monthly_subscription_total)}/mo</Badge>}
              />
              {data?.recurring_subscriptions?.length === 0 ? (
                <p className="text-xs text-[#94A3B8] py-2">
                  No recurring merchant payments detected yet (requires 2+ periodic occurrences).
                </p>
              ) : (
                <div className="space-y-3">
                  {data?.recurring_subscriptions?.map((sub: any) => (
                    <div
                      key={sub.recurring_id}
                      className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.07] flex items-center justify-between gap-3"
                    >
                      <div className="min-w-0">
                        <div className="text-sm font-medium text-[#F8FAFC] flex flex-wrap items-center gap-2">
                          <span className="truncate">{sub.merchant}</span>
                          <Badge tone={sub.confirmed_by_user ? 'green' : 'amber'}>
                            {sub.confirmed_by_user ? 'Confirmed' : 'Needs Confirmation'}
                          </Badge>
                        </div>
                        <div className="text-xs text-[#94A3B8] mt-1 tabular-nums">
                          {sub.frequency} · ~{formatINR(sub.estimated_amount)} · Last: {sub.last_detected_date} ({sub.occurrence_count}x)
                        </div>
                      </div>
                      {!sub.confirmed_by_user && (
                        <div className="flex gap-1.5 shrink-0">
                          <Button size="sm" variant="lime" onClick={() => handleConfirmSub(sub.recurring_id, true, false)}>
                            <Check className="h-3.5 w-3.5" />
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => handleConfirmSub(sub.recurring_id, false, true)}>
                            <X className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </GlassCard>

            <GlassCard>
              <SectionHeading title="Repeated Merchant Payments" subtitle="Most frequent counterparties" />
              {data?.repeated_merchants?.length === 0 ? (
                <p className="text-xs text-[#94A3B8] py-2">No repeated merchants found yet.</p>
              ) : (
                <div className="space-y-2.5">
                  {data?.repeated_merchants?.map((m: any) => (
                    <div
                      key={m.merchant}
                      className="flex items-center justify-between py-2.5 border-b border-white/[0.06] last:border-0 text-sm"
                    >
                      <div className="min-w-0 pr-3">
                        <div className="text-[#F8FAFC] font-medium truncate">{m.merchant}</div>
                        <div className="text-xs text-[#94A3B8] tabular-nums">{m.count} transactions</div>
                      </div>
                      <div className="font-semibold text-[#F8FAFC] tabular-nums shrink-0">{formatINR(m.total_amount)}</div>
                    </div>
                  ))}
                </div>
              )}
            </GlassCard>
          </div>
        </>
      )}
    </PageTransition>
  )
}
