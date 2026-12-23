import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Layers, RefreshCw, Sparkles, UploadCloud } from 'lucide-react'
import {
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
import { analyticsApi } from '../api/endpoints'
import { useToastStore } from '../store/useToastStore'
import { extractApiError, formatINR } from '../utils/format'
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

export const CategoriesPage: React.FC = () => {
  const navigate = useNavigate()
  const toast = useToastStore()
  const [catData, setCatData] = useState<{
    categories: Array<{ category: string; amount: number; count: number; percentage: number; color: string }>
    uncategorized_count: number
    needs_verification_count: number
    total_expenses: number
  } | null>(null)
  const [mlMeta, setMlMeta] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [retraining, setRetraining] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const [cRes, mRes] = await Promise.all([analyticsApi.categories(), analyticsApi.mlMetrics()])
      setCatData(cRes.data)
      setMlMeta(mRes.data.model)
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleRetrain = async () => {
    setRetraining(true)
    try {
      const res = await analyticsApi.mlRetrain()
      setMlMeta(res.data.model)
      toast.push(
        'success',
        `Model v${res.data.model.version} retrained with ${res.data.model.user_corrections_included} confirmed correction(s).`
      )
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setRetraining(false)
    }
  }

  return (
    <PageTransition className="space-y-7">
      <PageHeader
        eyebrow="Spending Intelligence"
        title="Expense Categories & AI Engine"
        subtitle="17-category classification breakdown powered by TF-IDF vectorisation and Logistic Regression."
        actions={
          <Button variant="lime" onClick={handleRetrain} loading={retraining}>
            <RefreshCw className="h-4 w-4" /> Retrain Model with Corrections
          </Button>
        }
      />

      {/* ML Evaluation Card */}
      {mlMeta && (
        <GlassCard elevated>
          <SectionHeading
            title={
              <span className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-[#D8F34A]" />
                Active Classifier: {mlMeta.algorithm} (v{mlMeta.version})
              </span>
            }
            subtitle="Controlled training with zero evaluation leakage"
            right={<Badge tone="blue">Held-Out Evaluation Set ({mlMeta.eval_samples} samples)</Badge>}
          />
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-center tabular-nums">
            <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.07]">
              <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">Accuracy</div>
              <div className="font-display text-xl font-bold text-[#D8F34A] mt-1">
                {(mlMeta.metrics.accuracy * 100).toFixed(1)}%
              </div>
            </div>
            <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.07]">
              <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">Macro Precision</div>
              <div className="font-display text-xl font-bold text-[#F8FAFC] mt-1">
                {(mlMeta.metrics.precision_macro * 100).toFixed(1)}%
              </div>
            </div>
            <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.07]">
              <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">Macro Recall</div>
              <div className="font-display text-xl font-bold text-[#F8FAFC] mt-1">
                {(mlMeta.metrics.recall_macro * 100).toFixed(1)}%
              </div>
            </div>
            <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.07]">
              <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">Macro F1</div>
              <div className="font-display text-xl font-bold text-[#F8FAFC] mt-1">
                {(mlMeta.metrics.f1_macro * 100).toFixed(1)}%
              </div>
            </div>
            <div className="p-3.5 rounded-xl bg-white/[0.03] border border-white/[0.07]">
              <div className="text-[11px] uppercase tracking-wider text-[#94A3B8]">User Corrections</div>
              <div className="font-display text-xl font-bold text-[#7BA4FF] mt-1">
                {mlMeta.user_corrections_included}
              </div>
            </div>
          </div>
        </GlassCard>
      )}

      {loading && !catData ? (
        <PageLoadingSkeleton cards={3} rows={2} />
      ) : !catData || catData.categories.length === 0 ? (
        <EmptyState
          icon={<Layers className="h-6 w-6" />}
          title="No Categorised Expenses Yet"
          description="Upload a statement or add transactions to inspect category distributions and model performance."
          action={
            <Button variant="lime" onClick={() => navigate('/app/upload')}>
              <UploadCloud className="h-4 w-4" /> Upload Statement
            </Button>
          }
        />
      ) : (
        <>
          {/* Category Visualisations: Donut + Horizontal Comparison */}
          <div className="grid lg:grid-cols-2 gap-6">
            <GlassCard>
              <SectionHeading title="Category Share Distribution" subtitle="Proportional breakdown of ordinary outflows" />
              <div className="h-64 relative">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={catData.categories.slice(0, 8)}
                      dataKey="amount"
                      nameKey="category"
                      innerRadius={62}
                      outerRadius={92}
                      paddingAngle={3}
                      stroke="rgba(5,6,10,0.6)"
                      strokeWidth={2}
                    >
                      {catData.categories.slice(0, 8).map((c) => (
                        <Cell key={c.category} fill={c.color} />
                      ))}
                    </Pie>
                    <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
                  </PieChart>
                </ResponsiveContainer>
                <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
                  <span className="text-[10px] uppercase tracking-[0.14em] text-[#94A3B8]">Total Spend</span>
                  <span className="font-display text-base font-bold text-[#F8FAFC] tabular-nums">
                    {formatINR(catData.total_expenses, true)}
                  </span>
                </div>
              </div>
            </GlassCard>

            <GlassCard>
              <SectionHeading title="Top Categories Comparison" subtitle="Ranked expenditure magnitude (INR)" />
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={catData.categories.slice(0, 6)} layout="vertical" margin={{ left: 16, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.08)" horizontal={false} />
                    <XAxis type="number" stroke="#94A3B8" fontSize={11} tickLine={false} axisLine={false} />
                    <YAxis
                      type="category"
                      dataKey="category"
                      width={110}
                      stroke="#94A3B8"
                      fontSize={11}
                      tickLine={false}
                      axisLine={false}
                    />
                    <Tooltip contentStyle={VAULT_TOOLTIP_STYLE} formatter={(v: number) => formatINR(v)} />
                    <Bar dataKey="amount" name="Spend" radius={[0, 6, 6, 0]}>
                      {catData.categories.slice(0, 6).map((c) => (
                        <Cell key={c.category} fill={c.color} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </GlassCard>
          </div>

          {/* Categories Detail Grid */}
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {catData.categories.map((c) => (
              <GlassCard key={c.category} hoverLift>
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span className="h-3 w-3 rounded-full shrink-0" style={{ backgroundColor: c.color }} />
                    <span className="font-display font-semibold text-[#F8FAFC] truncate">{c.category}</span>
                  </div>
                  <Badge tone="neutral">{c.count} txn(s)</Badge>
                </div>
                <div className="font-display text-2xl font-bold text-[#F8FAFC] tabular-nums mb-3">
                  {formatINR(c.amount)}
                </div>
                <div className="w-full h-1.5 bg-white/[0.08] rounded-full overflow-hidden mb-2.5">
                  <div
                    className="h-full rounded-full transition-all duration-500"
                    style={{ width: `${Math.min(100, c.percentage)}%`, backgroundColor: c.color }}
                  />
                </div>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-[#94A3B8] tabular-nums">{c.percentage.toFixed(1)}% of ordinary expenses</span>
                  <button
                    onClick={() => navigate(`/app/transactions?category=${encodeURIComponent(c.category)}`)}
                    className="text-[#7BA4FF] hover:underline font-medium"
                  >
                    Ledger →
                  </button>
                </div>
              </GlassCard>
            ))}
          </div>
        </>
      )}
    </PageTransition>
  )
}
