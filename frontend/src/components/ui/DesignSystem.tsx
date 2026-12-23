import React from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertCircle, CheckCircle2, Info, Loader2, ShieldCheck, X } from 'lucide-react'
import { useToastStore } from '../../store/useToastStore'

export const VAULT_TOOLTIP_STYLE: React.CSSProperties = {
  backgroundColor: '#090D18',
  border: '1px solid rgba(148, 163, 184, 0.18)',
  borderRadius: 14,
  boxShadow: '0 16px 36px -8px rgba(0, 0, 0, 0.75)',
  color: '#F8FAFC',
  fontSize: '12px',
}

export const VaultLogo: React.FC<{ size?: 'sm' | 'md' | 'lg' }> = ({ size = 'md' }) => {
  const iconDim = size === 'sm' ? 'h-8 w-8' : size === 'lg' ? 'h-10 w-10' : 'h-9 w-9'
  const textDim = size === 'sm' ? 'text-[15px]' : size === 'lg' ? 'text-2xl' : 'text-lg'
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <div
        className={`${iconDim} rounded-xl bg-gradient-to-br from-[#3978FF] via-[#2656CC] to-[#16368A] flex items-center justify-center border border-white/15 shadow-lg shadow-[#3978FF]/25`}
      >
        <ShieldCheck className="h-4 w-4 text-[#D8F34A]" />
      </div>
      <span className={`font-display font-bold tracking-tight text-[#F8FAFC] ${textDim}`}>
        VAULT<span className="text-[#D8F34A]">SENSE</span>
      </span>
    </div>
  )
}

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'lime' | 'secondary' | 'danger' | 'ghost'
  size?: 'sm' | 'md' | 'lg'
  loading?: boolean
}

export const Button: React.FC<ButtonProps> = ({
  variant = 'primary',
  size = 'md',
  loading = false,
  disabled,
  className = '',
  children,
  ...props
}) => {
  const variants = {
    primary:
      'bg-[#3978FF] hover:bg-[#2E66E3] text-white border border-[#3978FF]/60 shadow-sm shadow-[#3978FF]/25',
    lime: 'bg-[#D8F34A] hover:bg-[#C7E436] text-[#05060A] font-semibold border border-[#D8F34A]/60 shadow-sm shadow-[#D8F34A]/15',
    secondary:
      'bg-[#111B2D] hover:bg-[#172238] text-[#F8FAFC] border border-[rgba(148,163,184,0.16)]',
    danger: 'bg-red-500/12 hover:bg-red-500/22 text-red-300 border border-red-500/30',
    ghost: 'bg-transparent hover:bg-white/[0.06] text-[#94A3B8] hover:text-[#F8FAFC] border border-transparent',
  }
  const sizes = {
    sm: 'px-3 py-1.5 text-xs rounded-xl',
    md: 'px-4 py-2 text-sm rounded-xl',
    lg: 'px-5 py-2.5 text-sm rounded-xl',
  }
  return (
    <button
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 font-medium transition-all duration-150 active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed ${variants[variant]} ${sizes[size]} ${className}`}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  )
}

export const GlassCard: React.FC<{
  children: React.ReactNode
  className?: string
  padding?: string
  elevated?: boolean
  hoverLift?: boolean
}> = ({ children, className = '', padding = 'p-5', elevated = false, hoverLift = false }) => (
  <div
    className={`${elevated ? 'vs-surface-elevated' : 'glass-panel'} rounded-[18px] ${padding} ${
      hoverLift ? 'transition-transform duration-200 hover:-translate-y-0.5 hover:border-[rgba(57,120,255,0.28)]' : ''
    } ${className}`}
  >
    {children}
  </div>
)

export const Badge: React.FC<{
  children: React.ReactNode
  tone?: 'blue' | 'purple' | 'lime' | 'green' | 'amber' | 'red' | 'neutral'
}> = ({ children, tone = 'neutral' }) => {
  const tones = {
    blue: 'bg-[#3978FF]/15 text-[#7BA8FF] border-[#3978FF]/30',
    purple: 'bg-[#805AD5]/15 text-[#C4B5FD] border-[#805AD5]/35',
    lime: 'bg-[#D8F34A]/15 text-[#D8F34A] border-[#D8F34A]/30',
    green: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    amber: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
    red: 'bg-red-500/15 text-red-300 border-red-500/30',
    neutral: 'bg-[#172238]/80 text-[#94A3B8] border-[rgba(148,163,184,0.16)]',
  }
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${tones[tone]}`}>
      {children}
    </span>
  )
}

export const PageTransition: React.FC<{ children: React.ReactNode; className?: string }> = ({
  children,
  className = '',
}) => (
  <motion.div
    initial={{ opacity: 0, y: 8 }}
    animate={{ opacity: 1, y: 0 }}
    transition={{ duration: 0.22, ease: 'easeOut' }}
    className={`space-y-7 ${className}`}
  >
    {children}
  </motion.div>
)

export const PageHeader: React.FC<{
  eyebrow?: string
  title: React.ReactNode
  subtitle: React.ReactNode
  actions?: React.ReactNode
}> = ({ eyebrow, title, subtitle, actions }) => (
  <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-4 pb-5 border-b border-[rgba(148,163,184,0.12)]">
    <div className="space-y-1.5">
      {eyebrow && (
        <div className="inline-flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-[#7BA8FF]">
          <span className="h-1.5 w-1.5 rounded-full bg-[#D8F34A]" />
          {eyebrow}
        </div>
      )}
      <h1 className="font-display text-2xl sm:text-[28px] font-bold tracking-tight text-[#F8FAFC] leading-tight">
        {title}
      </h1>
      <p className="text-sm text-[#94A3B8] max-w-2xl leading-relaxed">{subtitle}</p>
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>}
  </div>
)

export const MetricCard: React.FC<{
  label: string
  value: React.ReactNode
  icon: React.ReactNode
  subtitle?: React.ReactNode
  accent?: 'blue' | 'purple' | 'lime' | 'emerald' | 'rose'
  trend?: { label: string; positive?: boolean }
  onClick?: () => void
}> = ({ label, value, icon, subtitle, accent = 'blue', trend, onClick }) => {
  const accentMap = {
    blue: 'from-[#3978FF]/20 via-transparent to-transparent border-t-[#3978FF]/45',
    purple: 'from-[#805AD5]/20 via-transparent to-transparent border-t-[#805AD5]/45',
    lime: 'from-[#D8F34A]/15 via-transparent to-transparent border-t-[#D8F34A]/45',
    emerald: 'from-emerald-500/18 via-transparent to-transparent border-t-emerald-400/45',
    rose: 'from-rose-500/18 via-transparent to-transparent border-t-rose-400/45',
  }
  const iconBgMap = {
    blue: 'bg-[#3978FF]/15 text-[#7BA8FF] border-[#3978FF]/30',
    purple: 'bg-[#805AD5]/15 text-[#C4B5FD] border-[#805AD5]/30',
    lime: 'bg-[#D8F34A]/15 text-[#D8F34A] border-[#D8F34A]/30',
    emerald: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
    rose: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  }

  return (
    <div
      onClick={onClick}
      className={`glass-panel rounded-[18px] p-5 bg-gradient-to-b ${accentMap[accent]} transition-all duration-200 hover:-translate-y-0.5 hover:border-[rgba(148,163,184,0.24)] ${
        onClick ? 'cursor-pointer' : ''
      }`}
    >
      <div className="flex items-start justify-between gap-3 mb-3">
        <span className="text-xs font-medium text-[#94A3B8] tracking-wide">{label}</span>
        <div className={`h-8 w-8 rounded-xl border flex items-center justify-center shrink-0 ${iconBgMap[accent]}`}>
          {icon}
        </div>
      </div>
      <div className="font-display text-2xl sm:text-[26px] font-bold tracking-tight text-[#F8FAFC] tabular-nums">
        {value}
      </div>
      {(subtitle || trend) && (
        <div className="flex items-center justify-between gap-2 mt-2 text-xs">
          <span className="text-[#94A3B8] truncate">{subtitle}</span>
          {trend && (
            <span
              className={`px-2 py-0.5 rounded-full text-[11px] font-medium shrink-0 ${
                trend.positive ? 'bg-emerald-500/15 text-emerald-300' : 'bg-rose-500/15 text-rose-300'
              }`}
            >
              {trend.label}
            </span>
          )}
        </div>
      )}
    </div>
  )
}

export const SectionHeading: React.FC<{
  title: React.ReactNode
  subtitle?: React.ReactNode
  right?: React.ReactNode
}> = ({ title, subtitle, right }) => (
  <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
    <div>
      <h2 className="font-display text-base sm:text-lg font-semibold text-[#F8FAFC]">{title}</h2>
      {subtitle && <p className="text-xs text-[#94A3B8] mt-0.5">{subtitle}</p>}
    </div>
    {right}
  </div>
)

const SKELETON_COLS: Record<number, string> = {
  1: 'lg:grid-cols-1',
  2: 'lg:grid-cols-2',
  3: 'lg:grid-cols-3',
  4: 'lg:grid-cols-4',
}

export const PageLoadingSkeleton: React.FC<{ cards?: number; rows?: number }> = ({ cards = 4, rows = 2 }) => (
  <div className="space-y-6">
    <div className="space-y-2 pb-5 border-b border-[rgba(148,163,184,0.12)]">
      <div className="h-3 w-28 rounded-full vs-skeleton" />
      <div className="h-8 w-64 rounded-xl vs-skeleton" />
      <div className="h-4 w-96 max-w-full rounded-lg vs-skeleton" />
    </div>
    {cards > 0 && (
      <div className={`grid grid-cols-1 sm:grid-cols-2 ${SKELETON_COLS[Math.min(cards, 4)] || 'lg:grid-cols-3'} gap-4`}>
      {Array.from({ length: cards }).map((_, i) => (
        <div key={i} className="glass-panel rounded-[18px] p-5 space-y-3">
          <div className="h-3 w-24 rounded vs-skeleton" />
          <div className="h-7 w-36 rounded-lg vs-skeleton" />
          <div className="h-3 w-20 rounded vs-skeleton" />
        </div>
      ))}
    </div>
    )}
    {Array.from({ length: rows }).map((_, i) => (
      <div key={i} className="glass-panel rounded-[18px] p-6 h-56 vs-skeleton" />
    ))}
  </div>
)

export const EmptyState: React.FC<{
  icon: React.ReactNode
  title: string
  description: string
  action?: React.ReactNode
}> = ({ icon, title, description, action }) => (
  <div className="glass-panel rounded-[20px] p-10 sm:p-12 text-center flex flex-col items-center justify-center relative overflow-hidden">
    <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-[#3978FF]/40 to-transparent" />
    <div className="h-14 w-14 rounded-2xl bg-gradient-to-br from-[#3978FF]/20 to-[#805AD5]/20 border border-[#3978FF]/30 flex items-center justify-center text-[#7BA8FF] mb-4 shadow-lg shadow-[#3978FF]/10">
      {icon}
    </div>
    <h3 className="font-display text-lg font-semibold text-[#F8FAFC] mb-1.5">{title}</h3>
    <p className="text-sm text-[#94A3B8] max-w-md mb-6 leading-relaxed">{description}</p>
    {action}
  </div>
)

export const Modal: React.FC<{
  open: boolean
  onClose: () => void
  title: string
  children: React.ReactNode
}> = ({ open, onClose, title, children }) => (
  <AnimatePresence>
    {open && (
      <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          className="fixed inset-0 bg-black/75 backdrop-blur-sm"
        />
        <motion.div
          initial={{ opacity: 0, scale: 0.96, y: 8 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.96, y: 8 }}
          className="relative z-10 w-full max-w-lg vs-surface-elevated rounded-[20px] p-6 shadow-2xl"
        >
          <div className="flex items-center justify-between mb-4 pb-3 border-b border-[rgba(148,163,184,0.12)]">
            <h3 className="font-display text-lg font-semibold text-[#F8FAFC]">{title}</h3>
            <button onClick={onClose} className="text-[#94A3B8] hover:text-white p-1 rounded-lg">
              <X className="h-5 w-5" />
            </button>
          </div>
          {children}
        </motion.div>
      </div>
    )}
  </AnimatePresence>
)

export const ToastContainer: React.FC = () => {
  const { toasts, remove } = useToastStore()
  const iconMap = {
    success: <CheckCircle2 className="h-4 w-4 text-emerald-400" />,
    error: <AlertCircle className="h-4 w-4 text-red-400" />,
    warning: <AlertCircle className="h-4 w-4 text-amber-400" />,
    info: <Info className="h-4 w-4 text-[#3978FF]" />,
  }
  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none">
      <AnimatePresence>
        {toasts.map((t) => (
          <motion.div
            key={t.id}
            initial={{ opacity: 0, y: 12, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 12, scale: 0.97 }}
            className="pointer-events-auto vs-surface-elevated rounded-2xl px-4 py-3 flex items-start gap-3 shadow-2xl"
          >
            <div className="mt-0.5">{iconMap[t.type]}</div>
            <p className="text-sm text-[#F8FAFC] flex-1">{t.message}</p>
            <button onClick={() => remove(t.id)} className="text-[#94A3B8] hover:text-white">
              <X className="h-4 w-4" />
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  )
}
