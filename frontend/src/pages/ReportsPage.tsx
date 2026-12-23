import React, { useEffect, useState } from 'react'
import { Download, FileBarChart, FileSpreadsheet, FileText } from 'lucide-react'
import { reportsApi } from '../api/endpoints'
import type { FinancialReport } from '../types'
import { useToastStore } from '../store/useToastStore'
import { ALL_CATEGORIES, extractApiError, formatINR } from '../utils/format'
import {
  Badge,
  Button,
  EmptyState,
  GlassCard,
  PageHeader,
  PageLoadingSkeleton,
  PageTransition,
  SectionHeading,
} from '../components/ui/DesignSystem'

export const ReportsPage: React.FC = () => {
  const toast = useToastStore()
  const [reports, setReports] = useState<FinancialReport[]>([])
  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [form, setForm] = useState({
    report_type: 'monthly',
    format: 'pdf',
    month: '',
    year: '',
    category: '',
  })

  const load = async () => {
    setLoading(true)
    try {
      const res = await reportsApi.list()
      setReports(res.data.reports)
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [])

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault()
    setGenerating(true)
    try {
      const payload: Record<string, unknown> = {
        report_type: form.report_type,
        format: form.format,
      }
      if (form.month) payload.month = form.month
      if (form.year) payload.year = Number(form.year)
      if (form.category) payload.category = form.category

      await reportsApi.generate(payload)
      toast.push('success', 'Financial report generated.')
      load()
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setGenerating(false)
    }
  }

  const handleDownload = async (r: FinancialReport) => {
    try {
      const res = await reportsApi.download(r.report_id)
      const url = window.URL.createObjectURL(new Blob([res.data]))
      const a = document.createElement('a')
      a.href = url
      a.download = `vaultsense_${r.report_type}.${r.format}`
      a.click()
      window.URL.revokeObjectURL(url)
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  return (
    <PageTransition className="space-y-7">
      <PageHeader
        eyebrow="Executive Reporting"
        title="Financial Reports & Statements"
        subtitle="Generate branded VaultSense PDF, Excel (XLSX), and CSV statements directly from live ledger data."
      />

      {/* Report Builder Console */}
      <GlassCard elevated>
        <SectionHeading
          title="Generate Executive Report"
          subtitle="Select scope, timeframe, and export document format"
        />
        <form onSubmit={handleGenerate} className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3.5 items-end">
          <div>
            <label className="block text-xs text-[#94A3B8] mb-1.5">Report Type</label>
            <select
              value={form.report_type}
              onChange={(e) => setForm({ ...form, report_type: e.target.value })}
              className="vs-input w-full px-3 py-2.5 text-xs"
            >
              <option value="monthly">Monthly Report</option>
              <option value="quarterly">Quarterly Report</option>
              <option value="yearly">Yearly Report</option>
              <option value="category_wise">Category-Wise Report</option>
              <option value="income_expense">Income & Expense Report</option>
              <option value="budget_performance">Budget Performance Report</option>
              <option value="savings">Savings Report</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-[#94A3B8] mb-1.5">Export Format</label>
            <select
              value={form.format}
              onChange={(e) => setForm({ ...form, format: e.target.value })}
              className="vs-input w-full px-3 py-2.5 text-xs"
            >
              <option value="pdf">PDF (Branded)</option>
              <option value="xlsx">Excel (.xlsx)</option>
              <option value="csv">CSV (.csv)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-[#94A3B8] mb-1.5">Month (Optional)</label>
            <input
              type="month"
              value={form.month}
              onChange={(e) => setForm({ ...form, month: e.target.value })}
              className="vs-input w-full px-3 py-2.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs text-[#94A3B8] mb-1.5">Category (Optional)</label>
            <select
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
              className="vs-input w-full px-3 py-2.5 text-xs"
            >
              <option value="">All Categories</option>
              {ALL_CATEGORIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
          <Button type="submit" variant="lime" loading={generating} size="md">
            <FileBarChart className="h-4 w-4" /> Generate Report
          </Button>
        </form>
      </GlassCard>

      {/* Report Archive */}
      <GlassCard>
        <SectionHeading
          title="Generated Reports"
          subtitle="Downloadable financial statements archived in your vault"
          right={<Badge tone="neutral">{reports.length} report(s)</Badge>}
        />
        {loading && reports.length === 0 ? (
          <PageLoadingSkeleton cards={0} rows={2} />
        ) : reports.length === 0 ? (
          <EmptyState
            icon={<FileText className="h-6 w-6" />}
            title="No Reports Generated Yet"
            description="Configure a report type and format above to build your first downloadable VaultSense statement."
          />
        ) : (
          <div className="space-y-3">
            {reports.map((r) => (
              <div
                key={r.report_id}
                className="p-4 rounded-2xl bg-white/[0.025] hover:bg-white/[0.04] border border-white/[0.07] flex flex-col sm:flex-row sm:items-center justify-between gap-4 transition-colors"
              >
                <div className="flex items-start gap-3.5 min-w-0">
                  <div className="h-10 w-10 rounded-xl bg-[#3978FF]/15 border border-[#3978FF]/30 flex items-center justify-center shrink-0 text-[#7BA4FF]">
                    {r.format === 'pdf' ? <FileText className="h-5 w-5" /> : <FileSpreadsheet className="h-5 w-5" />}
                  </div>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-display font-semibold text-[#F8FAFC] capitalize">
                        {r.report_type.replace('_', ' ')} Report
                      </span>
                      <Badge tone={r.format === 'pdf' ? 'purple' : r.format === 'xlsx' ? 'green' : 'blue'}>
                        {r.format.toUpperCase()}
                      </Badge>
                      {r.month && <Badge tone="neutral">{r.month}</Badge>}
                    </div>
                    <div className="text-xs text-[#94A3B8] mt-1.5 tabular-nums">
                      Income: <span className="text-[#F8FAFC]">{formatINR(r.summary_snapshot?.total_income)}</span> · Expenses:{' '}
                      <span className="text-[#F8FAFC]">{formatINR(r.summary_snapshot?.total_expenses)}</span> · Savings:{' '}
                      <span className="text-[#D8F34A]">{formatINR(r.summary_snapshot?.net_savings)}</span>
                    </div>
                  </div>
                </div>
                <Button size="sm" variant="secondary" onClick={() => handleDownload(r)}>
                  <Download className="h-3.5 w-3.5" /> Download
                </Button>
              </div>
            ))}
          </div>
        )}
      </GlassCard>
    </PageTransition>
  )
}
