import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  AlertCircle,
  CheckCircle2,
  FileSpreadsheet,
  FileText,
  Lock,
  ShieldCheck,
  Sparkles,
  Trash2,
  UploadCloud,
} from 'lucide-react'
import { statementsApi } from '../api/endpoints'
import type { BankStatement, CandidateTransaction } from '../types'
import { useToastStore } from '../store/useToastStore'
import { ALL_CATEGORIES, extractApiError, formatINR } from '../utils/format'
import {
  Badge,
  Button,
  EmptyState,
  GlassCard,
  PageHeader,
  PageTransition,
  SectionHeading,
} from '../components/ui/DesignSystem'

export const UploadStatementPage: React.FC = () => {
  const navigate = useNavigate()
  const toast = useToastStore()
  const [file, setFile] = useState<File | null>(null)
  const [pdfPassword, setPdfPassword] = useState('')
  const [dragActive, setDragActive] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [progress, setProgress] = useState(0)
  const [activeStatement, setActiveStatement] = useState<BankStatement | null>(null)
  const [previewRows, setPreviewRows] = useState<CandidateTransaction[]>([])
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'VALIDATED' | 'NEEDS_REVIEW' | 'REJECTED'>('ALL')
  const [confirming, setConfirming] = useState(false)
  const [history, setHistory] = useState<BankStatement[]>([])
  const [csvHeaders, setCsvHeaders] = useState<string[]>([])
  const [colMap, setColMap] = useState<Record<string, number>>({})
  const [showColumnMapper, setShowColumnMapper] = useState(false)

  const loadHistory = async () => {
    try {
      const res = await statementsApi.list()
      setHistory(res.data.statements)
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    loadHistory()
  }, [])

  const handleFileSelect = async (selected: File | null) => {
    if (!selected) return
    const ext = selected.name.split('.').pop()?.toLowerCase()
    if (!ext || !['pdf', 'csv', 'xlsx'].includes(ext)) {
      toast.push('error', 'Only PDF, CSV, and XLSX statements are supported.')
      return
    }
    if (selected.size > 10 * 1024 * 1024) {
      toast.push('error', 'File exceeds the 10 MB size limit.')
      return
    }
    setFile(selected)
    setCsvHeaders([])
    setColMap({})
    setShowColumnMapper(false)

    if (ext === 'csv' || ext === 'xlsx') {
      try {
        const res = await statementsApi.inspectColumns(selected)
        setCsvHeaders(res.data.headers || [])
        setColMap(res.data.detected_mapping || {})
      } catch {
        // Upload step will surface any validation details cleanly
      }
    }
  }

  const handleUpload = async () => {
    if (!file) return
    setUploading(true)
    setProgress(0)
    try {
      const mappingPayload = showColumnMapper && Object.keys(colMap).length > 0 ? colMap : undefined
      const res = await statementsApi.upload(file, pdfPassword || undefined, setProgress, mappingPayload)
      const stmt = res.data.statement
      setActiveStatement(stmt)
      setPreviewRows(stmt.preview_rows || [])
      setStatusFilter('ALL')
      const report = stmt.extraction_report
      toast.push(
        'success',
        report
          ? `Detected ${report.total_rows_detected} row(s): ${report.valid_count} validated, ${report.needs_review_count} need review.`
          : `Extracted ${stmt.extracted_count} candidate transactions for review.`
      )
      await loadHistory()
    } catch (err) {
      toast.push('error', extractApiError(err, 'Statement upload failed'))
    } finally {
      setUploading(false)
    }
  }

  const importableRows = previewRows.filter((r) => r.review_status !== 'REJECTED')
  const unresolvedCount = importableRows.filter(
    (r) => r.transaction_type === 'unknown' || !r.amount || r.amount <= 0 || !r.transaction_date
  ).length

  const handleConfirm = async () => {
    if (!activeStatement) return
    if (unresolvedCount > 0) {
      toast.push(
        'error',
        `Please resolve ${unresolvedCount} row(s) missing Debit/Credit direction or valid amount (or remove them) before importing.`
      )
      setStatusFilter('NEEDS_REVIEW')
      return
    }
    setConfirming(true)
    try {
      const res = await statementsApi.confirm(activeStatement.statement_id, importableRows)
      const confirmed = res.data.statement
      if (confirmed.imported_count === 0 && confirmed.duplicate_count === 0) {
        toast.push('error', 'No transactions were stored.')
        return
      }
      toast.push(
        'success',
        `Imported ${confirmed.imported_count} transaction(s) (${confirmed.duplicate_count} duplicate(s) skipped).`
      )
      setActiveStatement(null)
      setPreviewRows([])
      setFile(null)
      setPdfPassword('')
      await loadHistory()
      navigate('/app/overview')
    } catch (err) {
      toast.push('error', extractApiError(err, 'Confirmation failed'))
    } finally {
      setConfirming(false)
    }
  }

  const handleDeleteStatement = async (id: string) => {
    try {
      await statementsApi.remove(id)
      toast.push('info', 'Statement record removed.')
      if (activeStatement?.statement_id === id) {
        setActiveStatement(null)
        setPreviewRows([])
      }
      await loadHistory()
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const visibleRows = previewRows.filter((r) =>
    statusFilter === 'ALL' ? true : (r.review_status || 'VALIDATED') === statusFilter
  )

  const report = activeStatement?.extraction_report
  const pipelineStep = confirming ? 4 : activeStatement ? 3 : uploading ? 2 : file ? 1 : 0

  return (
    <PageTransition className="space-y-7">
      <PageHeader
        eyebrow="Document Workspace"
        title="Upload Bank Statement"
        subtitle="Coordinate-aware PDF extraction, OCR fallback, CSV & XLSX normalisation with human-in-the-loop verification."
      />

      {/* Processing Status Timeline */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          { step: 1, title: 'Validate & Decrypt', desc: 'MIME, size & optional PDF key' },
          { step: 2, title: 'Extract & Normalise', desc: 'PyMuPDF columns & Decimal parser' },
          { step: 3, title: 'Review & Verify', desc: 'Resolve ambiguous rows safely' },
          { step: 4, title: 'ML Categorisation', desc: 'TF-IDF inference & persistence' },
        ].map((item) => {
          const active = pipelineStep === item.step
          const completed = pipelineStep > item.step
          return (
            <div
              key={item.step}
              className={`rounded-2xl px-4 py-3 border transition-all ${
                active
                  ? 'bg-[#3978FF]/[0.12] border-[#3978FF]/45 shadow-[0_0_24px_rgba(57,120,255,0.12)]'
                  : completed
                  ? 'bg-emerald-500/[0.06] border-emerald-500/25'
                  : 'bg-[#0D1422]/75 border-white/[0.08]'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-[#94A3B8] tabular-nums">
                  Stage 0{item.step}
                </span>
                {completed ? (
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                ) : active ? (
                  <span className="h-2 w-2 rounded-full bg-[#D8F34A] animate-pulse" />
                ) : null}
              </div>
              <div className="text-xs font-semibold text-[#F8FAFC]">{item.title}</div>
              <div className="text-[11px] text-[#94A3B8] mt-0.5">{item.desc}</div>
            </div>
          )
        })}
      </div>

      {/* Upload Dropzone */}
      <GlassCard elevated className="relative overflow-hidden">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 h-48 w-96 rounded-full bg-[#3978FF]/15 blur-3xl"
        />
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragActive(true)
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragActive(false)
            handleFileSelect(e.dataTransfer.files?.[0] || null)
          }}
          className={`relative border-2 border-dashed rounded-2xl p-8 sm:p-10 text-center transition-all ${
            dragActive
              ? 'border-[#D8F34A] bg-[#D8F34A]/[0.06] scale-[1.005]'
              : 'border-white/[0.14] hover:border-[#3978FF]/55 bg-[#090D18]/45'
          }`}
        >
          <div className="h-14 w-14 rounded-2xl bg-gradient-to-br from-[#3978FF]/20 to-[#805AD5]/20 border border-[#3978FF]/35 flex items-center justify-center mx-auto mb-4 shadow-[0_0_28px_rgba(57,120,255,0.22)]">
            <UploadCloud className="h-7 w-7 text-[#7BA4FF]" />
          </div>
          <p className="font-display text-lg font-semibold text-[#F8FAFC] mb-1">
            {file ? file.name : 'Drag & drop your bank statement here'}
          </p>
          <p className="text-xs text-[#94A3B8] mb-5 tabular-nums">
            {file
              ? `${(file.size / 1024).toFixed(1)} KB staged for extraction`
              : 'Zero raw account numbers exposed · Maximum file size 10 MB'}
          </p>

          <div className="flex flex-wrap items-center justify-center gap-2 mb-5">
            <Badge tone="blue">PDF · Table & Coordinate</Badge>
            <Badge tone="purple">OCR Scanned Fallback</Badge>
            <Badge tone="neutral">CSV</Badge>
            <Badge tone="neutral">XLSX</Badge>
          </div>

          <label className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white/[0.06] hover:bg-white/[0.11] border border-white/[0.12] text-sm font-medium text-[#F8FAFC] cursor-pointer transition-all">
            <FileSpreadsheet className="h-4 w-4 text-[#7BA4FF]" />
            Select Statement File
            <input
              type="file"
              accept=".pdf,.csv,.xlsx"
              className="hidden"
              onChange={(e) => handleFileSelect(e.target.files?.[0] || null)}
            />
          </label>
        </div>

        <div className="mt-5 flex flex-col sm:flex-row gap-3 items-stretch sm:items-end">
          <div className="flex-1 w-full">
            <label className="flex items-center gap-1.5 text-xs text-[#94A3B8] mb-1.5">
              <Lock className="h-3.5 w-3.5 text-[#7BA4FF]" /> PDF Password (only if statement is encrypted)
            </label>
            <input
              type="password"
              value={pdfPassword}
              onChange={(e) => setPdfPassword(e.target.value)}
              placeholder="Optional PDF unlock password"
              className="vs-input w-full px-3.5 py-2.5 text-sm"
            />
          </div>
          <Button onClick={handleUpload} loading={uploading} disabled={!file} size="lg" variant="primary">
            <Sparkles className="h-4 w-4" /> Extract & Preview
          </Button>
        </div>

        {csvHeaders.length > 0 && (
          <div className="mt-4 p-4 rounded-xl bg-[#090D18]/85 border border-white/[0.08]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-xs text-[#94A3B8]">
                Detected <strong className="text-[#F8FAFC]">{csvHeaders.length}</strong> tabular columns:{' '}
                <span className="text-[#7BA4FF]">{csvHeaders.join(', ')}</span>
              </div>
              <button
                type="button"
                onClick={() => setShowColumnMapper((v) => !v)}
                className="text-xs font-medium text-[#D8F34A] hover:underline"
              >
                {showColumnMapper ? 'Hide Column Mapping' : 'Customize Column Mapping'}
              </button>
            </div>
            {showColumnMapper && (
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 mt-3 pt-3 border-t border-white/[0.07]">
                {(['date', 'description', 'amount', 'debit', 'credit', 'type'] as const).map((role) => (
                  <div key={role}>
                    <label className="block text-[10px] uppercase tracking-wider text-[#94A3B8] mb-1">
                      {role === 'description' ? 'Payee / Description' : role}
                    </label>
                    <select
                      value={colMap[role] ?? ''}
                      onChange={(e) => {
                        const val = e.target.value
                        setColMap((prev) => {
                          const next = { ...prev }
                          if (val === '') delete next[role]
                          else next[role] = Number(val)
                          return next
                        })
                      }}
                      className="vs-input w-full px-2 py-1.5 text-xs"
                    >
                      <option value="">Auto / None</option>
                      {csvHeaders.map((h, i) => (
                        <option key={`${h}-${i}`} value={i}>
                          {h || `Column ${i + 1}`}
                        </option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {uploading && (
          <div className="mt-5 p-3.5 rounded-xl bg-[#090D18]/80 border border-white/[0.08]">
            <div className="flex justify-between text-xs text-[#94A3B8] mb-1.5 tabular-nums">
              <span>Validating structure and extracting transactions...</span>
              <span className="text-[#D8F34A] font-medium">{progress}%</span>
            </div>
            <div className="w-full h-1.5 bg-white/10 rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-[#3978FF] to-[#D8F34A] transition-all"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        )}
      </GlassCard>

      {/* Extraction Quality Report + Review Table */}
      {activeStatement && (
        <GlassCard elevated>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-5">
            <div>
              <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#7BA4FF]">
                Verification Workspace
              </span>
              <h2 className="font-display text-lg font-semibold text-[#F8FAFC] mt-0.5">
                {activeStatement.original_filename}
              </h2>
              <p className="text-xs text-[#94A3B8] tabular-nums mt-0.5">
                {activeStatement.masked_account_number && `Account: ${activeStatement.masked_account_number} · `}
                {activeStatement.opening_balance !== null &&
                  activeStatement.opening_balance !== undefined &&
                  `Opening: ${formatINR(activeStatement.opening_balance)} · `}
                {activeStatement.closing_balance !== null &&
                  activeStatement.closing_balance !== undefined &&
                  `Closing: ${formatINR(activeStatement.closing_balance)}`}
              </p>
            </div>
            <Button
              variant="lime"
              onClick={handleConfirm}
              loading={confirming}
              disabled={importableRows.length === 0}
            >
              <CheckCircle2 className="h-4 w-4" /> Confirm & Import ({importableRows.length})
            </Button>
          </div>

          {/* Extraction Quality Report */}
          {report && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-5 tabular-nums">
              <div className="p-3 rounded-xl bg-white/[0.03] border border-white/[0.07]">
                <div className="text-[10px] uppercase tracking-wider text-[#94A3B8]">Total Rows</div>
                <div className="font-display text-base font-bold text-[#F8FAFC] mt-0.5">{report.total_rows_detected}</div>
              </div>
              <div className="p-3 rounded-xl bg-emerald-500/[0.07] border border-emerald-500/20">
                <div className="text-[10px] uppercase tracking-wider text-emerald-300">Validated</div>
                <div className="font-display text-base font-bold text-emerald-400 mt-0.5">{report.valid_count}</div>
              </div>
              <div className="p-3 rounded-xl bg-amber-500/[0.07] border border-amber-500/20">
                <div className="text-[10px] uppercase tracking-wider text-amber-300">Needs Review</div>
                <div className="font-display text-base font-bold text-amber-400 mt-0.5">{report.needs_review_count}</div>
              </div>
              <div className="p-3 rounded-xl bg-rose-500/[0.07] border border-rose-500/20">
                <div className="text-[10px] uppercase tracking-wider text-rose-300">Rejected</div>
                <div className="font-display text-base font-bold text-rose-400 mt-0.5">{report.rejected_count}</div>
              </div>
              <div className="p-3 rounded-xl bg-white/[0.03] border border-white/[0.07]">
                <div className="text-[10px] uppercase tracking-wider text-[#94A3B8]">Duplicates</div>
                <div className="font-display text-base font-bold text-[#94A3B8] mt-0.5">{report.duplicate_count}</div>
              </div>
              <div className="p-3 rounded-xl bg-white/[0.03] border border-white/[0.07]">
                <div className="text-[10px] uppercase tracking-wider text-[#94A3B8]">Total Debit</div>
                <div className="font-display text-sm font-bold text-[#F8FAFC] mt-0.5">{formatINR(report.total_debit)}</div>
              </div>
              <div className="p-3 rounded-xl bg-white/[0.03] border border-white/[0.07]">
                <div className="text-[10px] uppercase tracking-wider text-[#94A3B8]">Total Credit</div>
                <div className="font-display text-sm font-bold text-[#D8F34A] mt-0.5">{formatINR(report.total_credit)}</div>
              </div>
              <div className="p-3 rounded-xl bg-white/[0.03] border border-white/[0.07]">
                <div className="text-[10px] uppercase tracking-wider text-[#94A3B8]">Balance Check</div>
                <div className="mt-1">
                  {report.running_balance_verified === true ? (
                    <Badge tone="green">
                      <ShieldCheck className="h-3 w-3 mr-1" /> Verified
                    </Badge>
                  ) : report.running_balance_verified === false ? (
                    <Badge tone="amber">Mismatch</Badge>
                  ) : (
                    <Badge tone="neutral">N/A</Badge>
                  )}
                </div>
              </div>
            </div>
          )}

          {activeStatement.warnings.length > 0 && (
            <div className="mb-4 p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 space-y-1.5">
              {activeStatement.warnings.map((w, idx) => (
                <div key={idx} className="flex items-start gap-2 text-xs text-amber-200">
                  <AlertCircle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
                  <span>{w}</span>
                </div>
              ))}
            </div>
          )}

          {/* Review Filter Tabs */}
          <div className="flex flex-wrap gap-2 mb-3">
            {(['ALL', 'VALIDATED', 'NEEDS_REVIEW', 'REJECTED'] as const).map((tab) => (
              <button
                key={tab}
                onClick={() => setStatusFilter(tab)}
                className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition-colors ${
                  statusFilter === tab
                    ? 'bg-[#3978FF]/20 border-[#3978FF]/50 text-[#F8FAFC]'
                    : 'bg-white/[0.03] border-white/[0.08] text-[#94A3B8] hover:text-[#F8FAFC]'
                }`}
              >
                {tab.replace('_', ' ')}
              </button>
            ))}
          </div>

          <div className="overflow-x-auto max-h-[480px] rounded-xl border border-white/[0.07] bg-[#090D18]/70">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 z-10 bg-[#0D1422] border-b border-white/[0.08] text-[#94A3B8]">
                <tr>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3">Date</th>
                  <th className="py-2.5 px-3">Description / Original Text</th>
                  <th className="py-2.5 px-3">Merchant</th>
                  <th className="py-2.5 px-3">Type</th>
                  <th className="py-2.5 px-3">Amount</th>
                  <th className="py-2.5 px-3">Balance</th>
                  <th className="py-2.5 px-3">Category</th>
                  <th className="py-2.5 px-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05]">
                {visibleRows.map((row) => {
                  const realIdx = previewRows.findIndex((p) => p.row_index === row.row_index)
                  const rStatus = row.review_status || 'VALIDATED'
                  return (
                    <tr key={row.row_index} className={rStatus === 'REJECTED' ? 'opacity-60' : 'hover:bg-white/[0.02]'}>
                      <td className="py-2.5 px-3 whitespace-nowrap">
                        <Badge
                          tone={
                            rStatus === 'VALIDATED' ? 'green' : rStatus === 'NEEDS_REVIEW' ? 'amber' : 'red'
                          }
                        >
                          {rStatus}
                        </Badge>
                        {row.extraction_confidence !== undefined && (
                          <div className="text-[10px] text-[#94A3B8] mt-1 tabular-nums">
                            Conf: {(row.extraction_confidence * 100).toFixed(0)}%
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 px-3 whitespace-nowrap">
                        <input
                          value={row.transaction_date}
                          onChange={(e) => {
                            const next = [...previewRows]
                            next[realIdx] = { ...row, transaction_date: e.target.value }
                            setPreviewRows(next)
                          }}
                          className="vs-input px-2 py-1 text-xs tabular-nums w-28"
                        />
                      </td>
                      <td className="py-2.5 px-3 max-w-xs">
                        <input
                          value={row.description}
                          onChange={(e) => {
                            const next = [...previewRows]
                            next[realIdx] = { ...row, description: e.target.value }
                            setPreviewRows(next)
                          }}
                          className="vs-input px-2 py-1 text-xs w-56"
                        />
                        {row.raw_text && (
                          <div className="text-[10px] text-[#64748B] truncate max-w-[220px] mt-0.5" title={row.raw_text}>
                            Raw: {row.raw_text}
                          </div>
                        )}
                        {row.review_reason && (
                          <div className="text-[10px] text-amber-300 mt-0.5">{row.review_reason}</div>
                        )}
                      </td>
                      <td className="py-2.5 px-3">
                        <input
                          value={row.merchant}
                          onChange={(e) => {
                            const next = [...previewRows]
                            next[realIdx] = { ...row, merchant: e.target.value }
                            setPreviewRows(next)
                          }}
                          className="vs-input px-2 py-1 text-xs w-28"
                        />
                      </td>
                      <td className="py-2.5 px-3">
                        <select
                          value={row.transaction_type}
                          onChange={(e) => {
                            const val = e.target.value as 'debit' | 'credit' | 'unknown'
                            const next = [...previewRows]
                            next[realIdx] = {
                              ...row,
                              transaction_type: val,
                              review_status:
                                val !== 'unknown' && row.amount && row.amount > 0 ? 'VALIDATED' : 'NEEDS_REVIEW',
                            }
                            setPreviewRows(next)
                          }}
                          className={`vs-input px-2 py-1 text-xs ${
                            row.transaction_type === 'unknown' ? '!border-amber-400' : ''
                          }`}
                        >
                          <option value="debit">debit</option>
                          <option value="credit">credit</option>
                          {row.transaction_type === 'unknown' && <option value="unknown">Select...</option>}
                        </select>
                      </td>
                      <td className="py-2.5 px-3 font-medium text-[#F8FAFC] whitespace-nowrap">
                        <input
                          type="number"
                          step="0.01"
                          value={row.amount ?? ''}
                          onChange={(e) => {
                            const num = Number(e.target.value)
                            const next = [...previewRows]
                            next[realIdx] = {
                              ...row,
                              amount: Number.isFinite(num) ? num : null,
                              review_status:
                                num > 0 && row.transaction_type !== 'unknown' ? 'VALIDATED' : row.review_status,
                            }
                            setPreviewRows(next)
                          }}
                          className="vs-input px-2 py-1 text-xs tabular-nums w-24"
                        />
                      </td>
                      <td className="py-2.5 px-3 text-[#94A3B8] whitespace-nowrap tabular-nums">
                        {row.balance !== null && row.balance !== undefined ? formatINR(row.balance) : '—'}
                      </td>
                      <td className="py-2.5 px-3">
                        <select
                          value={row.category || 'Uncategorized'}
                          onChange={(e) => {
                            const next = [...previewRows]
                            next[realIdx] = { ...row, category: e.target.value }
                            setPreviewRows(next)
                          }}
                          className="vs-input px-2 py-1 text-xs"
                        >
                          {ALL_CATEGORIES.map((c) => (
                            <option key={c} value={c}>{c}</option>
                          ))}
                        </select>
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <button
                          onClick={() => setPreviewRows((rows) => rows.filter((_, i) => i !== realIdx))}
                          className="p-1.5 rounded-lg text-[#94A3B8] hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
                          title="Exclude row"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </GlassCard>
      )}

      {/* Statement History */}
      <GlassCard>
        <SectionHeading
          title="Uploaded Statements"
          subtitle="Archived ingestion history & pending extraction previews"
          right={<Badge tone="neutral">{history.length} file(s)</Badge>}
        />
        {history.length === 0 ? (
          <EmptyState
            icon={<FileText className="h-6 w-6" />}
            title="No Uploaded Statements"
            description="Drop a bank statement above to extract and verify your financial transactions."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-white/[0.08] text-[#94A3B8]">
                <tr>
                  <th className="py-2.5 pr-4">File</th>
                  <th className="py-2.5 pr-4">Type</th>
                  <th className="py-2.5 pr-4">Extracted</th>
                  <th className="py-2.5 pr-4">Imported</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05] tabular-nums">
                {history.map((st) => (
                  <tr key={st.statement_id} className="hover:bg-white/[0.02]">
                    <td className="py-3 pr-4 font-medium text-[#F8FAFC] flex items-center gap-2.5">
                      <FileText className="h-4 w-4 text-[#7BA4FF] shrink-0" />
                      <span className="truncate max-w-xs">{st.original_filename}</span>
                    </td>
                    <td className="py-3 pr-4 uppercase text-[#94A3B8]">{st.file_type}</td>
                    <td className="py-3 pr-4 text-[#F8FAFC]">{st.extracted_count}</td>
                    <td className="py-3 pr-4 text-[#F8FAFC]">{st.imported_count}</td>
                    <td className="py-3 pr-4">
                      <Badge tone={st.status === 'confirmed' ? 'green' : 'amber'}>{st.status}</Badge>
                    </td>
                    <td className="py-3 text-right">
                      <div className="inline-flex items-center gap-3">
                        {st.status === 'pending_preview' && (
                          <button
                            onClick={async () => {
                              const res = await statementsApi.get(st.statement_id)
                              setActiveStatement(res.data.statement)
                              setPreviewRows(res.data.statement.preview_rows || [])
                            }}
                            className="text-[#7BA4FF] hover:underline font-medium"
                          >
                            Resume Preview
                          </button>
                        )}
                        <button
                          onClick={() => handleDeleteStatement(st.statement_id)}
                          className="text-[#94A3B8] hover:text-rose-400 transition-colors"
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </GlassCard>
    </PageTransition>
  )
}
