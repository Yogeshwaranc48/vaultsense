import React, { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, RefreshCw, ShieldAlert, ShieldCheck, XCircle } from 'lucide-react'
import { anomaliesApi } from '../api/endpoints'
import type { AnomalyAlert } from '../types'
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
} from '../components/ui/DesignSystem'

export const AnomalyDetectionPage: React.FC = () => {
  const toast = useToastStore()
  const [anomalies, setAnomalies] = useState<AnomalyAlert[]>([])
  const [loading, setLoading] = useState(true)
  const [scanning, setScanning] = useState(false)
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'active' | 'resolved'>('ALL')

  const load = async () => {
    setLoading(true)
    try {
      const res = await anomaliesApi.list()
      setAnomalies(res.data.anomalies)
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleScan = async () => {
    setScanning(true)
    try {
      const res = await anomaliesApi.scan()
      setAnomalies(res.data.anomalies)
      toast.push('success', 'Isolation Forest anomaly scan completed.')
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setScanning(false)
    }
  }

  const handleAction = async (id: string, status: 'dismissed' | 'expected') => {
    try {
      const res = await anomaliesApi.dismiss(id, status)
      setAnomalies((prev) => prev.map((a) => (a.alert_id === id ? res.data.anomaly : a)))
      toast.push('info', `Alert marked as ${status}.`)
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const activeCount = anomalies.filter((a) => a.status === 'active').length
  const highSeverityActive = anomalies.filter((a) => a.status === 'active' && a.severity === 'high').length
  const resolvedCount = anomalies.filter((a) => a.status !== 'active').length
  const filtered = anomalies.filter((a) => {
    if (statusFilter === 'active') return a.status === 'active'
    if (statusFilter === 'resolved') return a.status !== 'active'
    return true
  })

  return (
    <PageTransition className="space-y-7">
      <PageHeader
        eyebrow="Financial Security Center"
        title="Unusual Expense Detection"
        subtitle="Isolation Forest & personal baseline anomaly monitoring. Flagged items invite review and are never labelled fraud automatically."
        actions={
          <Button variant="lime" onClick={handleScan} loading={scanning}>
            <RefreshCw className="h-4 w-4" /> Run Anomaly Scan
          </Button>
        }
      />

      {loading ? (
        <PageLoadingSkeleton cards={3} rows={2} />
      ) : anomalies.length === 0 ? (
        <EmptyState
          icon={<ShieldCheck className="h-6 w-6 text-emerald-400" />}
          title="No Unusual Expenses Flagged"
          description="At least 6 debit transactions are required to establish personal spending baselines and detect statistical deviations."
          action={
            <Button variant="secondary" onClick={handleScan} loading={scanning}>
              <RefreshCw className="h-4 w-4" /> Re-run Isolation Forest Scan
            </Button>
          }
        />
      ) : (
        <>
          {/* Detection Summary */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <MetricCard
              label="Active Review Queue"
              value={activeCount}
              accent={activeCount > 0 ? 'rose' : 'emerald'}
              icon={<ShieldAlert className="h-4 w-4" />}
              subtitle="Pending user confirmation"
            />
            <MetricCard
              label="High-Deviation Flags"
              value={highSeverityActive}
              accent={highSeverityActive > 0 ? 'rose' : 'blue'}
              icon={<AlertTriangle className="h-4 w-4" />}
              subtitle="Active alerts with high deviation"
            />
            <MetricCard
              label="Reviewed / Expected"
              value={resolvedCount}
              accent="lime"
              icon={<CheckCircle2 className="h-4 w-4" />}
              subtitle="Marked expected or dismissed"
            />
          </div>

          {/* Filter Pills */}
          <div className="flex flex-wrap items-center gap-2">
            {(
              [
                { id: 'ALL', label: `All (${anomalies.length})` },
                { id: 'active', label: `Active (${activeCount})` },
                { id: 'resolved', label: `Reviewed (${resolvedCount})` },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                onClick={() => setStatusFilter(tab.id)}
                className={`px-3.5 py-1.5 rounded-xl text-xs font-medium border transition-colors ${
                  statusFilter === tab.id
                    ? 'bg-[#3978FF]/20 border-[#3978FF]/50 text-[#F8FAFC]'
                    : 'bg-white/[0.03] border-white/[0.08] text-[#94A3B8] hover:text-[#F8FAFC]'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="space-y-4">
            {filtered.map((a) => (
              <GlassCard
                key={a.alert_id}
                elevated={a.status === 'active'}
                className={`relative overflow-hidden ${
                  a.status === 'active'
                    ? a.severity === 'high'
                      ? 'border-rose-500/35'
                      : 'border-amber-500/30'
                    : 'opacity-70'
                }`}
              >
                <div
                  aria-hidden="true"
                  className={`absolute left-0 top-4 bottom-4 w-1 rounded-r-full ${
                    a.status !== 'active'
                      ? 'bg-slate-600'
                      : a.severity === 'high'
                      ? 'bg-rose-400'
                      : 'bg-amber-400'
                  }`}
                />
                <div className="pl-3 flex flex-col md:flex-row md:items-start justify-between gap-4">
                  <div className="space-y-2.5 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <AlertTriangle
                        className={`h-4 w-4 shrink-0 ${
                          a.severity === 'high' ? 'text-rose-400' : 'text-amber-400'
                        }`}
                      />
                      <span className="font-display font-semibold text-[#F8FAFC]">{a.transaction.merchant}</span>
                      <Badge tone={a.severity === 'high' ? 'red' : a.severity === 'medium' ? 'amber' : 'blue'}>
                        {a.severity} severity
                      </Badge>
                      <Badge tone={a.status === 'active' ? 'lime' : 'neutral'}>{a.status}</Badge>
                      <span className="text-xs text-[#94A3B8] tabular-nums">
                        {a.transaction.transaction_date} · {a.transaction.category}
                      </span>
                    </div>

                    <p className="text-xs text-[#94A3B8] break-words">{a.transaction.description}</p>
                    <ul className="space-y-1 text-xs text-amber-200/90 list-disc list-inside">
                      {a.reasons.map((r, idx) => (
                        <li key={idx}>{r}</li>
                      ))}
                    </ul>
                  </div>

                  <div className="flex flex-col md:items-end gap-2.5 shrink-0">
                    <div className="font-display text-2xl font-bold text-[#F8FAFC] tabular-nums">
                      {formatINR(a.transaction.amount)}
                    </div>
                    {a.status === 'active' && (
                      <div className="flex flex-wrap gap-2">
                        <Button size="sm" variant="secondary" onClick={() => handleAction(a.alert_id, 'expected')}>
                          <CheckCircle2 className="h-3.5 w-3.5" /> Mark Expected
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => handleAction(a.alert_id, 'dismissed')}>
                          <XCircle className="h-3.5 w-3.5" /> Dismiss
                        </Button>
                      </div>
                    )}
                  </div>
                </div>
              </GlassCard>
            ))}
          </div>
        </>
      )}
    </PageTransition>
  )
}
