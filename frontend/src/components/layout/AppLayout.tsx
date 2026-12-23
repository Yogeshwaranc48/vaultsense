import React, { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import {
  Activity,
  AlertTriangle,
  ArrowLeftRight,
  Bell,
  Bot,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  FileBarChart,
  Layers,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  Menu,
  PiggyBank,
  Settings,
  ShieldCheck,
  TrendingUp,
  UploadCloud,
  X,
} from 'lucide-react'
import { useAuthStore } from '../../store/useAuthStore'
import { anomaliesApi } from '../../api/endpoints'
import { VaultLogo } from '../ui/DesignSystem'

const NAV_GROUPS = [
  {
    title: 'Command',
    items: [
      { to: '/app/overview', label: 'Overview', icon: LayoutDashboard },
      { to: '/app/upload', label: 'Upload Statement', icon: UploadCloud },
    ],
  },
  {
    title: 'Ledger & Spend',
    items: [
      { to: '/app/transactions', label: 'Transactions', icon: ArrowLeftRight },
      { to: '/app/categories', label: 'Expense Categories', icon: Layers },
      { to: '/app/budgets', label: 'Budget Manager', icon: PiggyBank },
    ],
  },
  {
    title: 'Deep Intelligence',
    items: [
      { to: '/app/insights', label: 'Monthly Insights', icon: Lightbulb },
      { to: '/app/behaviour', label: 'Spending Behaviour', icon: Activity },
      { to: '/app/assistant', label: 'AI Assistant', icon: Bot },
      { to: '/app/anomalies', label: 'Anomaly Detection', icon: AlertTriangle },
      { to: '/app/predictions', label: 'Savings Prediction', icon: TrendingUp },
    ],
  },
  {
    title: 'Control',
    items: [
      { to: '/app/reports', label: 'Reports', icon: FileBarChart },
      { to: '/app/settings', label: 'Settings', icon: Settings },
    ],
  },
]

const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items)

export const AppLayout: React.FC = () => {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()
  const location = useLocation()
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [activeAnomalies, setActiveAnomalies] = useState(0)
  const [notifOpen, setNotifOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const notifRef = useRef<HTMLDivElement | null>(null)
  const profileRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    anomaliesApi
      .list()
      .then((res) => {
        const count = res.data.anomalies.filter((a) => a.status === 'active').length
        setActiveAnomalies(count)
      })
      .catch(() => {})
  }, [])

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (notifRef.current && !notifRef.current.contains(e.target as Node)) setNotifOpen(false)
      if (profileRef.current && !profileRef.current.contains(e.target as Node)) setProfileOpen(false)
    }
    document.addEventListener('mousedown', handleOutside)
    return () => document.removeEventListener('mousedown', handleOutside)
  }, [])

  const handleLogout = async () => {
    setProfileOpen(false)
    await logout()
    navigate('/login')
  }

  const currentNav = ALL_NAV_ITEMS.find((item) => location.pathname.startsWith(item.to))

  const renderNavLink = (item: (typeof ALL_NAV_ITEMS)[number], isMobile = false) => {
    const Icon = item.icon
    return (
      <NavLink
        key={item.to}
        to={item.to}
        onClick={() => isMobile && setMobileOpen(false)}
        title={collapsed && !isMobile ? item.label : undefined}
        className={({ isActive }) =>
          `group relative flex items-center gap-3 px-3 py-2 rounded-xl text-[13px] font-medium transition-all duration-150 ${
            isActive
              ? 'bg-gradient-to-r from-[#3978FF]/18 via-[#3978FF]/8 to-transparent text-[#F8FAFC] border border-[#3978FF]/30 shadow-[0_6px_20px_-10px_rgba(57,120,255,0.6)]'
              : 'text-[#94A3B8] hover:text-[#F8FAFC] hover:bg-white/[0.04] border border-transparent'
          }`
        }
      >
        {({ isActive }) => (
          <>
            {isActive && (
              <span className="absolute left-0 top-2 bottom-2 w-[3px] rounded-r-full bg-gradient-to-b from-[#D8F34A] to-[#3978FF] shadow-[0_0_10px_rgba(57,120,255,0.8)]" />
            )}
            <Icon
              className={`h-4 w-4 shrink-0 transition-colors ${
                isActive ? 'text-[#D8F34A]' : 'text-[#7BA8FF]/80 group-hover:text-[#7BA8FF]'
              }`}
            />
            {(!collapsed || isMobile) && <span className="truncate">{item.label}</span>}
          </>
        )}
      </NavLink>
    )
  }

  return (
    <div className="min-h-screen bg-[#05060A] text-[#F8FAFC] flex relative overflow-x-clip">
      {/* Subtle ambient deep-intelligence lighting */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden z-0">
        <div className="absolute -top-40 left-48 h-96 w-96 rounded-full bg-[#3978FF]/[0.07] blur-[120px]" />
        <div className="absolute top-20 right-16 h-80 w-80 rounded-full bg-[#805AD5]/[0.06] blur-[120px]" />
      </div>

      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex flex-col sticky top-0 h-screen z-20 border-r border-[rgba(148,163,184,0.12)] bg-[#090D18]/95 backdrop-blur-xl transition-all duration-200 ${
          collapsed ? 'w-[78px]' : 'w-[264px]'
        }`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-[rgba(148,163,184,0.12)]">
          {!collapsed ? (
            <VaultLogo size="sm" />
          ) : (
            <div className="mx-auto h-8 w-8 rounded-xl bg-gradient-to-br from-[#3978FF] to-[#16368A] flex items-center justify-center border border-white/15">
              <ShieldCheck className="h-4 w-4 text-[#D8F34A]" />
            </div>
          )}
          {!collapsed && (
            <button
              onClick={() => setCollapsed(true)}
              aria-label="Toggle sidebar"
              className="p-1.5 rounded-lg text-[#94A3B8] hover:text-white hover:bg-white/[0.06]"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
          )}
        </div>

        {collapsed && (
          <div className="px-3 pt-3 flex justify-center">
            <button
              onClick={() => setCollapsed(false)}
              aria-label="Toggle sidebar"
              className="p-1.5 rounded-lg text-[#94A3B8] hover:text-white hover:bg-white/[0.06]"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        )}

        <nav className="flex-1 px-3 py-3 space-y-3.5 overflow-y-auto">
          {NAV_GROUPS.map((group) => (
            <div key={group.title} className="space-y-0.5">
              {!collapsed && (
                <div className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-[#64748B]">
                  {group.title}
                </div>
              )}
              {group.items.map((item) => renderNavLink(item, false))}
            </div>
          ))}
        </nav>

        <div className="p-3 border-t border-[rgba(148,163,184,0.12)]">
          <button
            onClick={handleLogout}
            className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-[13px] font-medium text-[#94A3B8] hover:text-rose-300 hover:bg-rose-500/10 transition-colors"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!collapsed && <span>Logout</span>}
          </button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden flex">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="fixed inset-0 bg-black/75 backdrop-blur-sm"
              onClick={() => setMobileOpen(false)}
            />
            <motion.aside
              initial={{ x: -264 }}
              animate={{ x: 0 }}
              exit={{ x: -264 }}
              transition={{ duration: 0.2 }}
              className="relative z-10 w-[264px] bg-[#090D18] border-r border-[rgba(148,163,184,0.16)] flex flex-col h-full"
            >
              <div className="h-16 px-4 flex items-center justify-between border-b border-[rgba(148,163,184,0.12)]">
                <VaultLogo size="sm" />
                <button onClick={() => setMobileOpen(false)} className="text-[#94A3B8] hover:text-white p-1">
                  <X className="h-5 w-5" />
                </button>
              </div>
              <nav className="flex-1 p-3 space-y-4 overflow-y-auto">
                {NAV_GROUPS.map((group) => (
                  <div key={group.title} className="space-y-1">
                    <div className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-[#64748B]">
                      {group.title}
                    </div>
                    {group.items.map((item) => renderNavLink(item, true))}
                  </div>
                ))}
              </nav>
              <div className="p-3 border-t border-[rgba(148,163,184,0.12)]">
                <button
                  onClick={handleLogout}
                  className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm text-rose-300 hover:bg-rose-500/10"
                >
                  <LogOut className="h-4 w-4" />
                  <span>Logout</span>
                </button>
              </div>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Main Content Shell */}
      <div className="flex-1 flex flex-col min-w-0 relative z-10">
        <header className="h-16 border-b border-[rgba(148,163,184,0.12)] bg-[#05060A]/75 backdrop-blur-xl px-4 lg:px-8 flex items-center justify-between sticky top-0 z-30">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
              className="lg:hidden p-2 rounded-xl text-[#94A3B8] hover:text-white hover:bg-white/[0.06]"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="flex items-center gap-2.5 text-xs">
              <span className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#0D1422] border border-[rgba(148,163,184,0.14)] text-[#94A3B8]">
                <span className="h-1.5 w-1.5 rounded-full bg-[#3978FF]" />
                {currentNav?.label || 'Workspace'}
              </span>
              <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#0D1422] border border-[rgba(148,163,184,0.14)] text-[#94A3B8]">
                Currency <span className="text-[#D8F34A] font-semibold">{user?.currency || 'INR (₹)'}</span>
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {/* Notifications Dropdown */}
            <div ref={notifRef} className="relative">
              <button
                onClick={() => {
                  setNotifOpen((o) => !o)
                  setProfileOpen(false)
                }}
                title="Anomaly Alerts"
                className="relative p-2.5 rounded-xl bg-[#0D1422] border border-[rgba(148,163,184,0.14)] text-[#94A3B8] hover:text-[#F8FAFC] hover:border-[#3978FF]/40 transition-colors"
              >
                <Bell className="h-4 w-4" />
                {activeAnomalies > 0 && (
                  <span className="absolute -top-1 -right-1 h-4 min-w-[16px] px-1 rounded-full bg-[#D8F34A] text-[#05060A] text-[10px] font-bold flex items-center justify-center shadow">
                    {activeAnomalies}
                  </span>
                )}
              </button>

              <AnimatePresence>
                {notifOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: 6, scale: 0.97 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 6, scale: 0.97 }}
                    transition={{ duration: 0.15 }}
                    className="absolute right-0 mt-2 w-72 vs-surface-elevated rounded-2xl p-4 shadow-2xl z-40"
                  >
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-display text-xs font-semibold uppercase tracking-wider text-[#94A3B8]">
                        Security & Alerts
                      </span>
                      <span className="text-[11px] text-[#D8F34A] font-medium">{activeAnomalies} Active</span>
                    </div>
                    <p className="text-xs text-[#94A3B8] mb-3 leading-relaxed">
                      {activeAnomalies > 0
                        ? `${activeAnomalies} unusual spending alert(s) awaiting your review.`
                        : 'No active anomaly alerts detected in your vault.'}
                    </p>
                    <button
                      onClick={() => {
                        setNotifOpen(false)
                        navigate('/app/anomalies')
                      }}
                      className="w-full py-2 rounded-xl bg-[#3978FF]/15 hover:bg-[#3978FF]/25 border border-[#3978FF]/35 text-xs font-medium text-[#7BA8FF] transition-colors"
                    >
                      Open Security Center
                    </button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* Profile Menu */}
            <div ref={profileRef} className="relative">
              <button
                onClick={() => {
                  setProfileOpen((o) => !o)
                  setNotifOpen(false)
                }}
                className="flex items-center gap-2.5 pl-2 pr-3 py-1.5 rounded-xl bg-[#0D1422] border border-[rgba(148,163,184,0.14)] hover:border-[#3978FF]/40 transition-colors"
              >
                <div className="h-7 w-7 rounded-lg bg-gradient-to-br from-[#3978FF]/30 to-[#805AD5]/30 border border-white/10 text-[#F8FAFC] font-display font-bold text-xs flex items-center justify-center overflow-hidden">
                  {user?.avatar_url ? (
                    <img
                      src={user.avatar_url}
                      alt={user.full_name}
                      referrerPolicy="no-referrer"
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    (user?.full_name || 'U')[0].toUpperCase()
                  )}
                </div>
                <div className="text-left hidden sm:block">
                  <div className="text-xs font-medium text-[#F8FAFC] leading-tight">{user?.full_name}</div>
                  <div className="text-[11px] text-[#94A3B8] leading-tight">{user?.occupation || 'Member'}</div>
                </div>
                <ChevronDown className="h-3.5 w-3.5 text-[#94A3B8] hidden sm:block" />
              </button>

              <AnimatePresence>
                {profileOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: 6, scale: 0.97 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 6, scale: 0.97 }}
                    transition={{ duration: 0.15 }}
                    className="absolute right-0 mt-2 w-60 vs-surface-elevated rounded-2xl p-2 shadow-2xl z-40"
                  >
                    <div className="px-3 py-2 border-b border-[rgba(148,163,184,0.12)] mb-1">
                      <div className="text-xs font-semibold text-[#F8FAFC] truncate">{user?.full_name}</div>
                      <div className="text-[11px] text-[#94A3B8] truncate">{user?.email}</div>
                    </div>
                    <button
                      onClick={() => {
                        setProfileOpen(false)
                        navigate('/app/settings')
                      }}
                      className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs text-[#F8FAFC] hover:bg-white/[0.06] transition-colors"
                    >
                      <Settings className="h-3.5 w-3.5 text-[#7BA8FF]" />
                      Account & Preferences
                    </button>
                    <button
                      onClick={handleLogout}
                      className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs text-rose-300 hover:bg-rose-500/10 transition-colors"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      Sign Out
                    </button>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 lg:px-8 lg:py-8 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
