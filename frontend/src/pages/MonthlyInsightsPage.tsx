import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  CalendarRange,
  Lightbulb,
  Sparkles,
  UploadCloud,
} from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { insightsApi } from '../api/endpoints'
import { formatINR } from '../utils/format'
import {
  Badge,
  Button,
  EmptyState,
  GlassCard,
  PageHeader,
  PageLoadingSkeleton,
  PageTransition,
  SectionHeading,
  VAULT_TOOLTIP_STYLE,
} from '../components/ui/DesignSystem'

export const MonthlyInsightsPage: React.FC = () => {
  const navigate = useNavigate()
  const [month, setMonth] = useState('')
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    insightsApi
      .monthly(month || undefined)
      .then((res) => setData(res.data))
      .finally(() => setLoading(false))
  }, [month])

  if (loading && !data) {
    return (
      <PageTransition>
        <PageHeader
          eyebrow="Intelligence Report"
          title="Monthly Financial Insights"
          subtitle="Synthesising deterministic month-over-month intelligence..."
        />
        <PageLoadingSkeleton cards={3} rows={2} />
      </PageTransition>
    )
  }

  const hasContent = Boolean(
    data &&
      (data.category_changes?.length ||
        data.largest_transactions?.length ||
        data.positive_insights?.length ||
        data.negative_insights?.length ||
        data.smart_alerts?.length)
  )

  return (
    <PageTransition className="space-y-7">
      <PageHeader
        eyebrow="Intelligence Report"
        title="Monthly Financial Insights"
        subtitle={
          <>
            Deterministic month-over-month intelligence{' '}
            {data?.previous_month ? (
              <span className="text-[#F8FAFC] tabular-nums">
                (comparing {data.month} vs {data.previous_month})
              </span>
            ) : (
              ''
            )}
          </>
        }
        actions={
          <input
            type="month"
            value={month}
            onChange={(e) => setMonth(e.target.value)}
            aria-label="Select insights month"
            className="vs-input px-3 py-2 text-xs"
          />
        }
      />

      {!hasContent ? (
        <EmptyState
          icon={<CalendarRange className="h-6 w-6" />}
          title="No Monthly Insights Available"
          description="Upload at least one bank statement (and ideally two months of data for MoM deltas) to generate deterministic intelligence."
          action={
            <Button variant="lime" onClick={() => navigate('/app/upload')}>
              <UploadCloud className="h-4 w-4" /> Upload Statement
            </Button>
          }
        />
      ) : (
        <>
          {/* Smart Alerts */}
          {data?.smart_alerts?.length > 0 && (
            <div className="space-y-2.5">
              {data.smart_alerts.map((a: any, i: number) => (
                <div
                  key={i}
                  className="rounded-2xl px-4 py-3 bg-amber-500/[0.08] border border-amber-500/25 flex items-center gap-3 text-sm text-amber-200"
                >
                  <div className="h-7 w-7 rounded-xl bg-amber-500/15 border border-amber-500/30 flex items-center justify-center shrink-0">
                    <AlertTriangle className="h-4 w-4 text-amber-400" />
                  </div>
                  <span>{a.message}</span>
                </div>
              ))}
            </div>
          )}

          {/* Editorial 3-Column Insights */}
          <div className="grid lg:grid-cols-3 gap-5">
            <GlassCard elevated>
              <div className="flex items-center gap-2 mb-4 text-emerald-400 font-display text-sm font-semibold uppercase tracking-wider">
                <ArrowDownRight className="h-4 w-4" /> Positive Highlights
              </div>
              <div className="space-y-3">
                {data?.positive_insights?.length ? (
                  data.positive_insights.map((ins: any, i: number) => (
                    <div key={i} className="p-3.5 rounded-xl bg-emerald-500/[0.06] border border-emerald-500/20">
                      <div className="flex justify-between items-center gap-2 text-xs font-semibold text-[#F8FAFC] mb-1.5">
                        <span>{ins.title}</span>
                        <Badge tone="green">{ins.metric}</Badge>
                      </div>
                      <p className="text-xs text-[#94A3B8] leading-relaxed">{ins.message}</p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-[#94A3B8] py-2">No positive MoM shifts recorded for this period.</p>
                )}
              </div>
            </GlassCard>

            <GlassCard elevated>
              <div className="flex items-center gap-2 mb-4 text-rose-400 font-display text-sm font-semibold uppercase tracking-wider">
                <ArrowUpRight className="h-4 w-4" /> Spending Increases
              </div>
              <div className="space-y-3">
                {data?.negative_insights?.length ? (
                  data.negative_insights.map((ins: any, i: number) => (
                    <div key={i} className="p-3.5 rounded-xl bg-rose-500/[0.06] border border-rose-500/20">
                      <div className="flex justify-between items-center gap-2 text-xs font-semibold text-[#F8FAFC] mb-1.5">
                        <span>{ins.title}</span>
                        <Badge tone="red">{ins.metric}</Badge>
                      </div>
                      <p className="text-xs text-[#94A3B8] leading-relaxed">{ins.message}</p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-[#94A3B8] py-2">No major category increases detected.</p>
                )}
              </div>
            </GlassCard>

            <GlassCard elevated>
              <div className="flex items-center gap-2 mb-4 text-[#D8F34A] font-display text-sm font-semibold uppercase tracking-wider">
                <Lightbulb className="h-4 w-4" /> Savings Opportunities
              </div>
              <div className="space-y-3">
                {data?.savings_opportunities?.length ? (
                  data.savings_opportunities.map((opp: any, i: number) => (
                    <div key={i} className="p-3.5 rounded-xl bg-[#D8F34A]/[0.05] border border-[#D8F34A]/20">
                      <div className="flex justify-between items-center gap-2 text-xs font-semibold text-[#F8FAFC] mb-1.5">
                        <span>{opp.category}</span>
                        <Badge tone="lime">Est. ~{formatINR(opp.estimated_potential_saving, true)}</Badge>
                      </div>
                      <p className="text-xs text-[#94A3B8] leading-relaxed">{opp.message}</p>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-[#94A3B8] py-2">
                    Upload more discretionary spending history to generate savings opportunities.
                  </p>
                )}
              </div>
            </GlassCard>
          </div>

          {/* Category MoM Chart */}
          {data?.category_changes?.length > 0 && (
            <GlassCard>
              <SectionHeading
                title="Current vs Previous Period by Category"
                subtitle="Visual variance across active expense categories"
                right={
                  <Badge tone="purple">
                    <Sparkles className="h-3 w-3 mr-1" /> {data.month}
                  </Badge>
                }
              />
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.category_changes.slice(0, 8)}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" vertical={false} />
                    <XAxis dataKey="category" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                    <YAxis stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                    <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
                    <Bar dataKey="previous_amount" name="Previous" fill="#334155" radius={[5, 5, 0, 0]} />
                    <Bar dataKey="current_amount" name="Current" fill="#3978FF" radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </GlassCard>
          )}

          {/* Category Changes & Largest Transactions */}
          <div className="grid lg:grid-cols-2 gap-6">
            <GlassCard>
              <SectionHeading title="Category-Wise MoM Comparison" subtitle="Exact delta breakdown" />
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="border-b border-white/[0.08] text-[#94A3B8] uppercase tracking-wider text-[11px]">
                    <tr>
                      <th className="py-2.5 pr-3">Category</th>
                      <th className="py-2.5 pr-3 text-right">Current</th>
                      <th className="py-2.5 pr-3 text-right">Previous</th>
                      <th className="py-2.5 text-right">Change</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.05] tabular-nums">
                    {data?.category_changes?.map((c: any) => (
                      <tr key={c.category} className="hover:bg-white/[0.02]">
                        <td className="py-2.5 pr-3 text-[#F8FAFC] font-medium">{c.category}</td>
                        <td className="py-2.5 pr-3 text-right text-[#F8FAFC]">{formatINR(c.current_amount)}</td>
                        <td className="py-2.5 pr-3 text-right text-[#94A3B8]">{formatINR(c.previous_amount)}</td>
                        <td className={`py-2.5 text-right font-medium ${c.delta > 0 ? 'text-rose-400' : 'text-emerald-400'}`}>
                          {c.delta > 0 ? '+' : ''}
                          {formatINR(c.delta)} ({c.percent_change > 0 ? '+' : ''}
                          {c.percent_change}%)
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </GlassCard>

            <GlassCard>
              <SectionHeading title={`Largest Transactions (${data?.month || ''})`} subtitle="Highest-value single outflows" />
              <div className="space-y-2.5">
                {data?.largest_transactions?.map((t: any) => (
                  <div
                    key={t.transaction_id}
                    className="flex items-center justify-between p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.07]"
                  >
                    <div className="min-w-0 pr-3">
                      <div className="text-sm font-medium text-[#F8FAFC] truncate">{t.merchant}</div>
                      <div className="text-xs text-[#94A3B8] tabular-nums">
                        {t.category} · {t.transaction_date}
                      </div>
                    </div>
                    <div className="font-display font-semibold text-[#F8FAFC] tabular-nums shrink-0">
                      {formatINR(t.amount)}
                    </div>
                  </div>
                ))}
              </div>
            </GlassCard>
          </div>
        </>
      )}
    </PageTransition>
  )
}
