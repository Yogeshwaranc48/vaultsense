import React from 'react'
import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  Activity,
  ArrowRight,
  Bot,
  CheckCircle2,
  FileSpreadsheet,
  Lock,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react'
import { VaultLogo } from '../components/ui/DesignSystem'
import { Vault3DCanvas } from '../components/three/Vault3DCanvas'

const FEATURES = [
  {
    icon: <FileSpreadsheet className="h-5 w-5 text-[#D8F34A]" />,
    accent: 'from-[#D8F34A]/20 to-[#3978FF]/10 border-[#D8F34A]/25',
    title: 'Multi-Format Statement Engine',
    desc: 'Parses PDF (including encrypted & OCR fallback), CSV, and XLSX statements with preview before import and duplicate prevention.',
  },
  {
    icon: <Sparkles className="h-5 w-5 text-[#3978FF]" />,
    accent: 'from-[#3978FF]/20 to-[#123BFF]/10 border-[#3978FF]/30',
    title: 'ML Expense Categorisation',
    desc: 'TF-IDF + Logistic Regression trained on Indian UPI/NEFT/POS narratives with confidence tiers and user-corrected retraining.',
  },
  {
    icon: <Activity className="h-5 w-5 text-[#D8F34A]" />,
    accent: 'from-[#D8F34A]/20 to-[#805AD5]/10 border-[#D8F34A]/25',
    title: 'Explainable Anomaly Alerts',
    desc: 'Isolation Forest + category baseline checks flag unusual expenses with clear human-readable explanations.',
  },
  {
    icon: <TrendingUp className="h-5 w-5 text-[#3978FF]" />,
    accent: 'from-[#3978FF]/20 to-[#805AD5]/15 border-[#3978FF]/30',
    title: 'Savings & Budget Forecasting',
    desc: 'Track configurable category budgets and estimate next month’s spending trajectory with explicit uncertainty ranges.',
  },
  {
    icon: <Bot className="h-5 w-5 text-[#B794F4]" />,
    accent: 'from-[#805AD5]/25 to-[#3978FF]/10 border-[#805AD5]/35',
    title: 'Deterministic AI Assistant',
    desc: 'Ask natural questions about your expenses, comparisons, or budgets—backed by live database calculations, never guesswork.',
  },
  {
    icon: <ShieldCheck className="h-5 w-5 text-[#3978FF]" />,
    accent: 'from-[#3978FF]/20 to-[#D8F34A]/10 border-[#3978FF]/30',
    title: 'Health Score & Branded Reports',
    desc: 'Explainable 0–100 financial health breakdown, recurring subscription detection, and downloadable PDF/CSV/XLSX reports.',
  },
]

const STEPS: Array<[string, string, string]> = [
  ['01', 'Upload Statement', 'Drop a PDF, CSV, or XLSX statement. File signatures and sizes are validated before extraction.'],
  ['02', 'Review & Confirm', 'Inspect normalized dates, masked account numbers, and AI-suggested categories before committing.'],
  ['03', 'Analyse & Budget', 'Explore category trends, MoM insights, recurring subscriptions, and budget utilisation thresholds.'],
  ['04', 'Act & Export', 'Detect anomalies, query the AI assistant, forecast savings, and export branded financial reports.'],
]

const SECURITY_PILLARS = [
  'Argon2id Password Hashing',
  'HttpOnly + CSRF Protection',
  'Per-User Data Isolation',
  'Full Data Export & Deletion',
]

const ANSWERED_QUESTIONS = [
  { q: 'Where is my money going each month?', dot: 'bg-[#D8F34A]' },
  { q: 'Which category consumes most of my income?', dot: 'bg-[#3978FF]' },
  { q: 'Am I spending more than last month?', dot: 'bg-[#D8F34A]' },
  { q: 'Which transactions are unusual and why?', dot: 'bg-[#805AD5]' },
  { q: 'How much can I potentially save next month?', dot: 'bg-[#3978FF]' },
]

const SUPPORTS_IN_VIEW = typeof window !== 'undefined' && typeof window.IntersectionObserver === 'function'

const scrollRevealProps = (delay = 0, amount = 0.2) =>
  SUPPORTS_IN_VIEW
    ? {
        initial: { opacity: 0, y: 14 },
        whileInView: { opacity: 1, y: 0 },
        viewport: { once: true, amount },
        transition: { duration: 0.45, delay },
      }
    : {
        initial: { opacity: 0, y: 14 },
        animate: { opacity: 1, y: 0 },
        transition: { duration: 0.45, delay },
      }

export const LandingPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-[#05060A] text-[#F8FAFC] overflow-x-clip relative selection:bg-[#3978FF]/30 selection:text-white">
      {/* Omniscient Deep-Space Atmosphere */}
      <div aria-hidden="true" className="pointer-events-none fixed inset-0 overflow-hidden z-0">
        <div
          className="absolute inset-0 opacity-70"
          style={{
            backgroundImage:
              'radial-gradient(circle at 18% 14%, rgba(57, 120, 255, 0.14), transparent 46%), radial-gradient(circle at 82% 22%, rgba(128, 90, 213, 0.09), transparent 44%), radial-gradient(circle at 50% 88%, rgba(18, 59, 255, 0.08), transparent 52%)',
          }}
        />
        <div
          className="absolute inset-0"
          style={{
            backgroundImage:
              'linear-gradient(to right, rgba(148,163,184,0.035) 1px, transparent 1px), linear-gradient(to bottom, rgba(148,163,184,0.035) 1px, transparent 1px)',
            backgroundSize: '64px 64px',
            maskImage: 'radial-gradient(ellipse 80% 65% at 50% 18%, #000 55%, transparent 100%)',
            WebkitMaskImage: 'radial-gradient(ellipse 80% 65% at 50% 18%, #000 55%, transparent 100%)',
          }}
        />
      </div>

      {/* Command Navigation Bar */}
      <header className="sticky top-0 z-40 border-b border-[rgba(148,163,184,0.12)] bg-[#05060A]/75 backdrop-blur-xl">
        <div className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-[#3978FF]/35 to-transparent pointer-events-none" />
        <div className="max-w-7xl mx-auto px-5 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Link to="/" className="shrink-0 focus:outline-none">
            <VaultLogo />
          </Link>

          <nav className="hidden md:flex items-center gap-8 text-[13px] font-medium tracking-wide text-[#94A3B8]">
            <a href="#features" className="relative py-1 hover:text-[#F8FAFC] transition-colors">
              Features
            </a>
            <a href="#how-it-works" className="relative py-1 hover:text-[#F8FAFC] transition-colors">
              How It Works
            </a>
            <a href="#security" className="relative py-1 hover:text-[#F8FAFC] transition-colors">
              Security
            </a>
          </nav>

          <div className="flex items-center gap-2.5 sm:gap-3 shrink-0">
            <Link
              to="/login"
              className="px-3.5 sm:px-4 py-2 rounded-xl text-[13px] font-medium text-[#94A3B8] hover:text-[#F8FAFC] hover:bg-white/[0.04] transition-all"
            >
              Login
            </Link>
            <Link
              to="/register"
              className="px-4 sm:px-5 py-2 rounded-xl text-[13px] font-semibold bg-gradient-to-r from-[#3978FF] to-[#123BFF] hover:brightness-110 text-white shadow-[0_0_24px_rgba(57,120,255,0.35)] hover:shadow-[0_0_32px_rgba(57,120,255,0.55)] active:scale-[0.98] transition-all"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative z-10 max-w-7xl mx-auto px-5 sm:px-6 pt-14 pb-20 lg:pt-24 lg:pb-28 grid lg:grid-cols-12 gap-12 lg:gap-10 items-center">
        {/* Left Authority Column */}
        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, ease: 'easeOut' }}
          className="lg:col-span-6 min-w-0"
        >
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.45, delay: 0.05 }}
            className="inline-flex items-center gap-2.5 px-3.5 py-1.5 rounded-full bg-[#090D18]/90 border border-[#3978FF]/30 shadow-[0_0_24px_rgba(57,120,255,0.12)] text-xs font-medium text-[#94A3B8] mb-7"
          >
            <Sparkles className="h-3.5 w-3.5 text-[#D8F34A] shrink-0" />
            <span className="text-[#E2E8F0]">AI Personal Finance Intelligence · Built for INR (₹)</span>
          </motion.div>

          <motion.h1
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.12 }}
            className="font-display text-4xl sm:text-5xl lg:text-[62px] xl:text-[68px] font-bold tracking-[-0.03em] leading-[1.03] text-[#F8FAFC] mb-6"
          >
            Your Money.{' '}
            <span className="block sm:inline text-transparent bg-clip-text bg-gradient-to-r from-[#3978FF] via-[#7BA8FF] to-[#D8F34A]">
              Your Intelligence.
            </span>
          </motion.h1>

          <p className="text-base sm:text-[17px] text-[#94A3B8] leading-[1.68] max-w-xl mb-9">
            Upload your PDF, CSV, or Excel bank statements and turn raw UPI, NEFT, IMPS, and card narrations into
            categorised expense intelligence, budget guardrails, anomaly alerts, and verified savings forecasts.
          </p>

          <div className="flex flex-wrap items-center gap-3.5 sm:gap-4">
            <Link
              to="/register"
              className="group inline-flex items-center gap-2.5 px-6 sm:px-7 py-3.5 rounded-xl bg-[#D8F34A] hover:bg-[#E2FA60] text-[#05060A] font-semibold text-sm shadow-[0_12px_32px_-8px_rgba(216,243,74,0.48)] hover:shadow-[0_16px_40px_-6px_rgba(216,243,74,0.62)] active:scale-[0.98] transition-all"
            >
              Get Started
              <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-1" />
            </Link>
            <Link
              to="/login"
              className="inline-flex items-center gap-2 px-6 sm:px-7 py-3.5 rounded-xl bg-[#101725]/90 hover:bg-[#172238] border border-[rgba(148,163,184,0.18)] hover:border-[#3978FF]/45 text-[#F8FAFC] font-medium text-sm active:scale-[0.98] transition-all"
            >
              Login to Vault
            </Link>
          </div>

          <div className="mt-6 flex items-start sm:items-center gap-2.5 text-xs text-[#94A3B8] max-w-lg">
            <ShieldCheck className="h-4 w-4 text-[#3978FF] shrink-0 mt-0.5 sm:mt-0" />
            <span>
              Works exclusively with your uploaded bank statements — zero third-party bank credential sharing required.
            </span>
          </div>
        </motion.div>

        {/* Right Hero Visual Container — Existing 3D Canvas & Pipeline Status Preserved Verbatim */}
        <motion.div
          initial={{ opacity: 0, scale: 0.96 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.6, delay: 0.1 }}
          className="lg:col-span-6 min-w-0 relative"
        >
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -inset-4 rounded-[36px] bg-gradient-to-tr from-[#123BFF]/20 via-[#3978FF]/10 to-[#805AD5]/15 blur-2xl opacity-80"
          />
          <div className="h-[380px] lg:h-[440px] glass-panel rounded-3xl relative overflow-hidden p-4 border border-[rgba(148,163,184,0.18)] shadow-[0_24px_80px_-20px_rgba(18,59,255,0.28)]">
            <Vault3DCanvas />
            <div className="absolute bottom-5 left-5 right-5 glass-panel rounded-2xl p-4 flex items-center justify-between">
              <div>
                <div className="text-xs text-[#8B92A5]">Pipeline Status</div>
                <div className="font-display text-sm font-semibold text-white">
                  TF-IDF Categoriser · Isolation Forest · Decimal Ledger
                </div>
              </div>
              <span className="px-2.5 py-1 rounded-full text-xs font-medium bg-[#D8F34A]/15 text-[#D8F34A] border border-[#D8F34A]/30">
                17 Categories
              </span>
            </div>
          </div>
        </motion.div>
      </section>

      {/* Features */}
      <section id="features" className="relative z-10 max-w-7xl mx-auto px-5 sm:px-6 py-20 lg:py-24 border-t border-[rgba(148,163,184,0.12)]">
        <motion.div
          {...scrollRevealProps(0, 0.2)}
          className="mb-12"
        >
          <div className="inline-flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.16em] text-[#7BA8FF] mb-3">
            <span className="h-1.5 w-1.5 rounded-full bg-[#D8F34A]" />
            Core Intelligence Stack
          </div>
          <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-[#F8FAFC] mb-3">
            Built for Real Financial Clarity
          </h2>
          <p className="text-[#94A3B8] max-w-2xl leading-relaxed">
            Every metric in VaultSense is computed deterministically from your verified statement records.
          </p>
        </motion.div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {FEATURES.map((f, idx) => (
            <motion.div
              key={f.title}
              {...scrollRevealProps(idx * 0.04, 0.15)}
              className="group relative rounded-2xl p-6 bg-gradient-to-b from-[#101725]/90 to-[#090D18]/95 border border-[rgba(148,163,184,0.12)] hover:border-[#3978FF]/40 hover:-translate-y-1 transition-all duration-200 shadow-[0_12px_36px_-16px_rgba(0,0,0,0.75)]"
            >
              <div className="pointer-events-none absolute inset-x-4 top-0 h-px bg-gradient-to-r from-transparent via-[#3978FF]/30 to-transparent opacity-0 group-hover:opacity-100 transition-opacity" />
              <div
                className={`h-11 w-11 rounded-xl bg-gradient-to-br ${f.accent} border flex items-center justify-center mb-5 transition-transform duration-200 group-hover:scale-105`}
              >
                {f.icon}
              </div>
              <h3 className="font-display text-lg font-semibold text-[#F8FAFC] mb-2">{f.title}</h3>
              <p className="text-sm text-[#94A3B8] leading-relaxed">{f.desc}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="relative z-10 max-w-7xl mx-auto px-5 sm:px-6 py-20 lg:py-24 border-t border-[rgba(148,163,184,0.12)]">
        <motion.div
          {...scrollRevealProps(0, 0.2)}
          className="mb-12"
        >
          <div className="inline-flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.16em] text-[#7BA8FF] mb-3">
            <span className="h-1.5 w-1.5 rounded-full bg-[#3978FF]" />
            Operational Pipeline
          </div>
          <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-[#F8FAFC]">
            How VaultSense Works
          </h2>
        </motion.div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {STEPS.map(([num, title, desc], idx) => (
            <motion.div
              key={num}
              {...scrollRevealProps(idx * 0.05, 0.15)}
              className="relative rounded-2xl p-6 bg-gradient-to-b from-[#101725]/85 to-[#090D18]/95 border border-[rgba(148,163,184,0.12)] hover:border-[rgba(148,163,184,0.24)] hover:-translate-y-0.5 transition-all"
            >
              <div className="flex items-center justify-between mb-4">
                <span className="inline-flex items-center justify-center px-2.5 py-1 rounded-lg bg-[#D8F34A]/10 border border-[#D8F34A]/25 font-display text-xs font-bold text-[#D8F34A] tracking-widest tabular-nums">
                  {num}
                </span>
                <span className="h-px flex-1 ml-3 bg-gradient-to-r from-[rgba(148,163,184,0.2)] to-transparent" />
              </div>
              <h3 className="font-display text-lg font-semibold text-[#F8FAFC] mb-2">{title}</h3>
              <p className="text-sm text-[#94A3B8] leading-relaxed">{desc}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* Security */}
      <section id="security" className="relative z-10 max-w-7xl mx-auto px-5 sm:px-6 py-20 lg:py-24 border-t border-[rgba(148,163,184,0.12)]">
        <motion.div
          {...scrollRevealProps(0, 0.2)}
          className="relative rounded-3xl p-7 sm:p-10 lg:p-12 bg-gradient-to-br from-[#101725]/95 via-[#090D18]/95 to-[#05060A] border border-[rgba(148,163,184,0.16)] shadow-[0_24px_70px_-24px_rgba(18,59,255,0.25)] overflow-hidden grid lg:grid-cols-2 gap-8 lg:gap-10 items-center"
        >
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -top-24 -right-24 h-64 w-64 rounded-full bg-[#3978FF]/15 blur-3xl"
          />
          <div className="relative">
            <div className="inline-flex items-center gap-2 text-xs font-semibold text-[#D8F34A] uppercase tracking-[0.14em] mb-3">
              <Lock className="h-4 w-4" /> Security & Privacy Architecture
            </div>
            <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-[#F8FAFC] mb-4">
              Isolated, Audited, Decimal-Safe.
            </h2>
            <p className="text-sm sm:text-[15px] text-[#94A3B8] leading-relaxed mb-7">
              Your financial records belong solely to your authenticated vault. Passwords are hashed with Argon2id,
              sessions use HttpOnly cookies with rotated refresh tokens and CSRF protection, and full account numbers
              are automatically masked before persistence or AI summarization.
            </p>
            <div className="grid sm:grid-cols-2 gap-3 text-xs text-[#E2E8F0]">
              {SECURITY_PILLARS.map((pillar) => (
                <div
                  key={pillar}
                  className="p-3.5 rounded-xl bg-[#090D18]/90 border border-[rgba(148,163,184,0.12)] flex items-center gap-2.5"
                >
                  <CheckCircle2 className="h-4 w-4 text-[#3978FF] shrink-0" />
                  <span>{pillar}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="relative rounded-2xl p-6 sm:p-7 bg-[#090D18]/90 border border-[rgba(148,163,184,0.14)] shadow-inner space-y-4">
            <div className="flex items-center justify-between">
              <div className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#7BA8FF]">
                Questions VaultSense Answers
              </div>
              <span className="h-2 w-2 rounded-full bg-[#D8F34A]" />
            </div>
            <ul className="space-y-3 text-sm text-[#F8FAFC]/90">
              {ANSWERED_QUESTIONS.map((item) => (
                <li
                  key={item.q}
                  className="flex items-center gap-3 p-2.5 rounded-xl bg-white/[0.02] border border-white/[0.05]"
                >
                  <span className={`h-1.5 w-1.5 rounded-full shrink-0 ${item.dot}`} />
                  <span>{item.q}</span>
                </li>
              ))}
            </ul>
          </div>
        </motion.div>
      </section>

      {/* Footer */}
      <footer className="relative z-10 border-t border-[rgba(148,163,184,0.12)] bg-[#05060A]/90 py-9 px-5 sm:px-6">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-[#94A3B8]">
          <div className="flex items-center gap-3">
            <span className="font-display font-semibold tracking-wider text-[#F8FAFC]">VAULTSENSE</span>
            <span className="text-[#64748B]">·</span>
            <span>VaultSense Personal Finance Intelligence Platform · Built with FastAPI, React, MongoDB & Scikit-learn.</span>
          </div>
          <div className="flex items-center gap-5 shrink-0">
            <a href="#features" className="hover:text-[#F8FAFC] transition-colors">Features</a>
            <a href="#how-it-works" className="hover:text-[#F8FAFC] transition-colors">How It Works</a>
            <a href="#security" className="hover:text-[#F8FAFC] transition-colors">Security</a>
          </div>
        </div>
      </footer>
    </div>
  )
}
