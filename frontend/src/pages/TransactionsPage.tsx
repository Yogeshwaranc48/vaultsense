import React, { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ArrowDownLeft, ArrowUpRight, Download, Plus, Receipt, Search, ShieldAlert, Trash2 } from 'lucide-react'
import { transactionsApi } from '../api/endpoints'
import type { Transaction } from '../types'
import { useToastStore } from '../store/useToastStore'
import { ALL_CATEGORIES, extractApiError, formatINR } from '../utils/format'
import {
  Badge,
  Button,
  EmptyState,
  GlassCard,
  Modal,
  PageHeader,
  PageTransition,
} from '../components/ui/DesignSystem'

export const TransactionsPage: React.FC = () => {
  const toast = useToastStore()
  const [searchParams] = useSearchParams()
  const [items, setItems] = useState<Transaction[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [pages, setPages] = useState(1)
  const [loading, setLoading] = useState(true)

  const [search, setSearch] = useState('')
  const [category, setCategory] = useState(searchParams.get('category') || 'All')
  const [txType, setTxType] = useState('all')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [onlyVerify, setOnlyVerify] = useState(searchParams.get('needs_verification') === 'true')
  const [sortBy, setSortBy] = useState('transaction_date')
  const [sortOrder, setSortOrder] = useState('desc')

  const [showAdd, setShowAdd] = useState(false)
  const [newTx, setNewTx] = useState({
    transaction_date: new Date().toISOString().slice(0, 10),
    description: '',
    merchant: '',
    amount: '',
    transaction_type: 'debit',
    category: '',
  })
  const [selectedTx, setSelectedTx] = useState<Transaction | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Transaction | null>(null)

  const load = async () => {
    setLoading(true)
    try {
      const params: Record<string, unknown> = {
        page,
        limit: 20,
        sort_by: sortBy,
        sort_order: sortOrder,
      }
      if (search.trim()) params.search = search.trim()
      if (category !== 'All') params.category = category
      if (txType !== 'all') params.transaction_type = txType
      if (startDate) params.start_date = startDate
      if (endDate) params.end_date = endDate
      if (onlyVerify) params.needs_verification = true

      const res = await transactionsApi.list(params)
      setItems(res.data.items)
      setTotal(res.data.total)
      setPages(res.data.pages)
    } catch (err) {
      toast.push('error', extractApiError(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [page, category, txType, startDate, endDate, onlyVerify, sortBy, sortOrder])

  const handleCategoryChange = async (txId: string, newCat: string) => {
    try {
      const res = await transactionsApi.update(txId, { category: newCat })
      setItems((prev) => prev.map((t) => (t.transaction_id === txId ? res.data.transaction : t)))
      toast.push('success', `Category updated to ${newCat} and saved for ML retraining.`)
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      await transactionsApi.create({
        transaction_date: newTx.transaction_date,
        description: newTx.description,
        merchant: newTx.merchant || undefined,
        amount: Number(newTx.amount),
        transaction_type: newTx.transaction_type,
        category: newTx.category || undefined,
      })
      toast.push('success', 'Manual transaction added.')
      setShowAdd(false)
      setNewTx({
        transaction_date: new Date().toISOString().slice(0, 10),
        description: '',
        merchant: '',
        amount: '',
        transaction_type: 'debit',
        category: '',
      })
      load()
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const handleDelete = async () => {
    if (!deleteTarget) return
    try {
      await transactionsApi.remove(deleteTarget.transaction_id)
      toast.push('info', 'Transaction deleted (original bank statement preserved).')
      setDeleteTarget(null)
      load()
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const handleExportCsv = async () => {
    try {
      const params: Record<string, unknown> = {}
      if (search.trim()) params.search = search.trim()
      if (category !== 'All') params.category = category
      if (txType !== 'all') params.transaction_type = txType
      if (startDate) params.start_date = startDate
      if (endDate) params.end_date = endDate
      const res = await transactionsApi.exportCsv(params)
      const url = window.URL.createObjectURL(new Blob([res.data]))
      const a = document.createElement('a')
      a.href = url
      a.download = 'vaultsense_transactions.csv'
      a.click()
      window.URL.revokeObjectURL(url)
    } catch (err) {
      toast.push('error', extractApiError(err))
    }
  }

  const pageInflow = items.filter((t) => t.transaction_type === 'credit').reduce((acc, t) => acc + t.amount, 0)
  const pageOutflow = items.filter((t) => t.transaction_type === 'debit').reduce((acc, t) => acc + t.amount, 0)
  const pageVerifyCount = items.filter((t) => t.categorisation_source !== 'manual' && t.confidence_tier !== 'high').length

  return (
    <PageTransition className="space-y-6">
      <PageHeader
        eyebrow="Activity Terminal"
        title="Transaction History"
        subtitle={
          <span>
            <span className="text-[#F8FAFC] font-medium tabular-nums">{total}</span> matching ledger record(s) across your isolated vault
          </span>
        }
        actions={
          <div className="flex items-center gap-2.5">
            <Button variant="secondary" onClick={handleExportCsv}>
              <Download className="h-4 w-4" /> Export CSV
            </Button>
            <Button variant="lime" onClick={() => setShowAdd(true)}>
              <Plus className="h-4 w-4" /> Add Manual Entry
            </Button>
          </div>
        }
      />

      {/* Activity Summary Strip (derived strictly from current loaded page) */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5 tabular-nums">
        <div className="glass-panel rounded-2xl px-4 py-3 flex items-center justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-[0.12em] text-[#94A3B8]">Page Inflows</div>
            <div className="font-display text-lg font-bold text-emerald-400 mt-0.5">{formatINR(pageInflow)}</div>
          </div>
          <div className="h-8 w-8 rounded-xl bg-emerald-500/10 border border-emerald-500/25 flex items-center justify-center text-emerald-400">
            <ArrowDownLeft className="h-4 w-4" />
          </div>
        </div>
        <div className="glass-panel rounded-2xl px-4 py-3 flex items-center justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-[0.12em] text-[#94A3B8]">Page Outflows</div>
            <div className="font-display text-lg font-bold text-[#F8FAFC] mt-0.5">{formatINR(pageOutflow)}</div>
          </div>
          <div className="h-8 w-8 rounded-xl bg-[#3978FF]/10 border border-[#3978FF]/25 flex items-center justify-center text-[#7BA4FF]">
            <ArrowUpRight className="h-4 w-4" />
          </div>
        </div>
        <div className="glass-panel rounded-2xl px-4 py-3 flex items-center justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-[0.12em] text-[#94A3B8]">Awaiting Review (Page)</div>
            <div className="font-display text-lg font-bold text-amber-400 mt-0.5">{pageVerifyCount}</div>
          </div>
          <div className="h-8 w-8 rounded-xl bg-amber-500/10 border border-amber-500/25 flex items-center justify-center text-amber-400">
            <ShieldAlert className="h-4 w-4" />
          </div>
        </div>
      </div>

      {/* Filters */}
      <GlassCard>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
          <div className="lg:col-span-2 relative">
            <Search className="h-4 w-4 text-[#94A3B8] absolute left-3 top-2.5" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && load()}
              placeholder="Search merchant or description..."
              className="vs-input w-full pl-9 pr-3 py-2 text-xs"
            />
          </div>

          <select
            value={category}
            onChange={(e) => {
              setPage(1)
              setCategory(e.target.value)
            }}
            className="vs-input px-3 py-2 text-xs"
          >
            <option value="All">All Categories</option>
            {ALL_CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>

          <select
            value={txType}
            onChange={(e) => {
              setPage(1)
              setTxType(e.target.value)
            }}
            className="vs-input px-3 py-2 text-xs"
          >
            <option value="all">Debit & Credit</option>
            <option value="debit">Debit Only</option>
            <option value="credit">Credit Only</option>
          </select>

          <input
            type="date"
            value={startDate}
            onChange={(e) => {
              setPage(1)
              setStartDate(e.target.value)
            }}
            className="vs-input px-3 py-2 text-xs"
          />
          <input
            type="date"
            value={endDate}
            onChange={(e) => {
              setPage(1)
              setEndDate(e.target.value)
            }}
            className="vs-input px-3 py-2 text-xs"
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 mt-3.5 pt-3.5 border-t border-white/[0.06] text-xs">
          <label className="flex items-center gap-2 text-[#94A3B8] hover:text-[#F8FAFC] cursor-pointer transition-colors">
            <input
              type="checkbox"
              checked={onlyVerify}
              onChange={(e) => {
                setPage(1)
                setOnlyVerify(e.target.checked)
              }}
              className="rounded accent-[#3978FF]"
            />
            Show only transactions awaiting verification
          </label>
          <div className="flex items-center gap-2">
            <span className="text-[#94A3B8]">Sort:</span>
            <select
              value={`${sortBy}:${sortOrder}`}
              onChange={(e) => {
                const [sb, so] = e.target.value.split(':')
                setSortBy(sb)
                setSortOrder(so)
              }}
              className="vs-input px-2.5 py-1.5 text-xs"
            >
              <option value="transaction_date:desc">Newest First</option>
              <option value="transaction_date:asc">Oldest First</option>
              <option value="amount:desc">Highest Amount</option>
              <option value="amount:asc">Lowest Amount</option>
            </select>
            <Button size="sm" variant="secondary" onClick={() => { setPage(1); load() }}>
              Apply
            </Button>
          </div>
        </div>
      </GlassCard>

      {/* Table */}
      <GlassCard elevated padding="p-0" className="overflow-hidden">
        {loading ? (
          <div className="p-5 space-y-3">
            {Array.from({ length: 6 }).map((_, idx) => (
              <div key={idx} className="h-11 rounded-xl vs-skeleton" />
            ))}
          </div>
        ) : items.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={<Receipt className="h-6 w-6" />}
              title="No Matching Transactions"
              description="Adjust your search query or filters, or add a manual entry."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#090D18]/90 border-b border-white/[0.08] text-[#94A3B8] uppercase tracking-[0.08em] text-[11px]">
                <tr>
                  <th className="py-3.5 px-4">Date</th>
                  <th className="py-3.5 px-4">Merchant / Description</th>
                  <th className="py-3.5 px-4">Category</th>
                  <th className="py-3.5 px-4">ML Confidence</th>
                  <th className="py-3.5 px-4 text-right">Amount</th>
                  <th className="py-3.5 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05]">
                {items.map((tx) => (
                  <tr key={tx.transaction_id} className="hover:bg-white/[0.025] transition-colors">
                    <td className="py-3.5 px-4 whitespace-nowrap text-[#94A3B8] tabular-nums">{tx.transaction_date}</td>
                    <td className="py-3.5 px-4">
                      <button onClick={() => setSelectedTx(tx)} className="text-left group">
                        <div className="font-medium text-[#F8FAFC] group-hover:text-[#7BA4FF] transition-colors">
                          {tx.merchant || 'Unknown'}
                        </div>
                        <div className="text-[11px] text-[#94A3B8] max-w-sm truncate">{tx.description}</div>
                      </button>
                    </td>
                    <td className="py-3.5 px-4">
                      <select
                        value={tx.category}
                        onChange={(e) => handleCategoryChange(tx.transaction_id, e.target.value)}
                        className="vs-input px-2.5 py-1.5 text-xs"
                      >
                        {ALL_CATEGORIES.map((c) => (
                          <option key={c} value={c}>{c}</option>
                        ))}
                      </select>
                    </td>
                    <td className="py-3.5 px-4">
                      {tx.categorisation_source === 'manual' ? (
                        <Badge tone="lime">Verified</Badge>
                      ) : (
                        <Badge tone={tx.confidence_tier === 'high' ? 'green' : tx.confidence_tier === 'medium' ? 'amber' : 'red'}>
                          <span className="tabular-nums">
                            {tx.confidence_score ? `${(tx.confidence_score * 100).toFixed(0)}%` : 'N/A'} · {tx.confidence_tier}
                          </span>
                        </Badge>
                      )}
                    </td>
                    <td
                      className={`py-3.5 px-4 font-semibold whitespace-nowrap text-right tabular-nums ${
                        tx.transaction_type === 'credit' ? 'text-emerald-400' : 'text-[#F8FAFC]'
                      }`}
                    >
                      {tx.transaction_type === 'credit' ? '+' : '-'}{formatINR(tx.amount)}
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <button
                        onClick={() => setDeleteTarget(tx)}
                        className="p-1.5 text-[#94A3B8] hover:text-rose-400 hover:bg-rose-500/10 rounded-lg transition-colors"
                        title="Delete transaction"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="flex items-center justify-between px-4 py-3 border-t border-white/[0.06] text-xs text-[#94A3B8] tabular-nums">
          <span>Page {page} of {pages}</span>
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
              Previous
            </Button>
            <Button size="sm" variant="secondary" disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>
              Next
            </Button>
          </div>
        </div>
      </GlassCard>

      {/* Manual Add Modal */}
      <Modal open={showAdd} onClose={() => setShowAdd(false)} title="Add Manual Transaction">
        <form onSubmit={handleCreate} className="space-y-3.5">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1">Date</label>
              <input
                type="date"
                required
                value={newTx.transaction_date}
                onChange={(e) => setNewTx({ ...newTx, transaction_date: e.target.value })}
                className="vs-input w-full px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1">Type</label>
              <select
                value={newTx.transaction_type}
                onChange={(e) => setNewTx({ ...newTx, transaction_type: e.target.value })}
                className="vs-input w-full px-3 py-2 text-sm"
              >
                <option value="debit">Debit (Expense)</option>
                <option value="credit">Credit (Income)</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs text-[#94A3B8] mb-1">Description / Narration</label>
            <input
              required
              value={newTx.description}
              onChange={(e) => setNewTx({ ...newTx, description: e.target.value })}
              placeholder="UPI/SWIGGY/Lunch order"
              className="vs-input w-full px-3 py-2 text-sm"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1">Merchant (Optional)</label>
              <input
                value={newTx.merchant}
                onChange={(e) => setNewTx({ ...newTx, merchant: e.target.value })}
                placeholder="Auto-extracted if blank"
                className="vs-input w-full px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs text-[#94A3B8] mb-1">Amount (INR ₹)</label>
              <input
                type="number"
                step="0.01"
                min="1"
                required
                value={newTx.amount}
                onChange={(e) => setNewTx({ ...newTx, amount: e.target.value })}
                className="vs-input w-full px-3 py-2 text-sm tabular-nums"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-[#94A3B8] mb-1">Category (Leave blank for AI auto-categorisation)</label>
            <select
              value={newTx.category}
              onChange={(e) => setNewTx({ ...newTx, category: e.target.value })}
              className="vs-input w-full px-3 py-2 text-sm"
            >
              <option value="">Auto-detect via ML Model</option>
              {ALL_CATEGORIES.filter((c) => c !== 'Uncategorized').map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="ghost" type="button" onClick={() => setShowAdd(false)}>Cancel</Button>
            <Button variant="lime" type="submit">Save Transaction</Button>
          </div>
        </form>
      </Modal>

      {/* Details Modal */}
      <Modal open={!!selectedTx} onClose={() => setSelectedTx(null)} title="Transaction Details">
        {selectedTx && (
          <div className="space-y-2.5 text-xs">
            <div className="flex justify-between py-1.5 border-b border-white/[0.06]"><span className="text-[#94A3B8]">Transaction ID</span><span className="tabular-nums text-[#F8FAFC]">{selectedTx.transaction_id}</span></div>
            <div className="flex justify-between py-1.5 border-b border-white/[0.06]"><span className="text-[#94A3B8]">Date</span><span className="tabular-nums text-[#F8FAFC]">{selectedTx.transaction_date}</span></div>
            <div className="flex justify-between py-1.5 border-b border-white/[0.06]"><span className="text-[#94A3B8]">Merchant</span><span className="text-[#F8FAFC]">{selectedTx.merchant}</span></div>
            <div className="flex justify-between py-1.5 border-b border-white/[0.06]"><span className="text-[#94A3B8]">Amount</span><span className="font-semibold tabular-nums text-[#F8FAFC]">{formatINR(selectedTx.amount)} ({selectedTx.transaction_type})</span></div>
            <div className="flex justify-between py-1.5 border-b border-white/[0.06]"><span className="text-[#94A3B8]">Assigned Category</span><span className="text-[#F8FAFC]">{selectedTx.category}</span></div>
            <div className="flex justify-between py-1.5 border-b border-white/[0.06]"><span className="text-[#94A3B8]">ML Prediction</span><span className="tabular-nums text-[#F8FAFC]">{selectedTx.predicted_category || 'N/A'} ({selectedTx.confidence_score ? `${(selectedTx.confidence_score * 100).toFixed(1)}%` : '—'})</span></div>
            <div className="flex justify-between py-1.5 border-b border-white/[0.06]"><span className="text-[#94A3B8]">Model Version</span><span className="text-[#F8FAFC]">{selectedTx.model_version || 'N/A'}</span></div>
            <div className="pt-1">
              <div className="text-[#94A3B8] mb-1">Full Masked Description</div>
              <div className="p-2.5 rounded-lg bg-[#090D18] border border-white/10 text-[#F8FAFC] break-all">{selectedTx.description}</div>
            </div>
          </div>
        )}
      </Modal>

      {/* Delete Confirm Modal */}
      <Modal open={!!deleteTarget} onClose={() => setDeleteTarget(null)} title="Confirm Deletion">
        <p className="text-sm text-[#94A3B8] mb-5">
          Delete transaction <strong className="text-[#F8FAFC]">{deleteTarget?.merchant}</strong> ({formatINR(deleteTarget?.amount)})?
          This updates your analytics while preserving the original uploaded bank statement.
        </p>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setDeleteTarget(null)}>Cancel</Button>
          <Button variant="danger" onClick={handleDelete}>Delete Transaction</Button>
        </div>
      </Modal>
    </PageTransition>
  )
}
