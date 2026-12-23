import {
  LayoutDashboard,
  Target,
  Brain,
  Radar,
  Sparkles,
  Users,
  BarChart3,
  LogOut,
  X,
} from 'lucide-react'
import { BrandLogo } from './UiPrimitives'
import type { PageRoute, User } from '../types'

interface SidebarProps {
  route: PageRoute
  onNavigate: (route: PageRoute) => void
  user: User
  onLogout: () => void
  mobileOpen: boolean
  onCloseMobile: () => void
}

const NAV_ITEMS: Array<{
  id: PageRoute
  label: string
  sub: string
  icon: any
  accent: string
  teacherOnly?: boolean
}> = [
  { id: 'dashboard', label: 'Command Center', sub: 'Student Overview', icon: LayoutDashboard, accent: 'text-sky-300' },
  { id: 'assessment', label: 'Adaptive Quiz', sub: 'Live Diagnostic', icon: Target, accent: 'text-emerald-300' },
  { id: 'stark', label: 'STARK Engine', sub: 'Knowledge BKT', icon: Brain, accent: 'text-sky-300' },
  { id: 'loki', label: 'LOKI Engine', sub: 'Misconceptions', icon: Radar, accent: 'text-purple-300' },
  { id: 'strange', label: 'STRANGE Engine', sub: 'Question Selection', icon: Sparkles, accent: 'text-amber-300' },
  { id: 'analytics', label: 'Analytics', sub: 'Visual Insights', icon: BarChart3, accent: 'text-cyan-300' },
  { id: 'teacher', label: 'Educator Hub', sub: 'Class Insights', icon: Users, accent: 'text-amber-300', teacherOnly: true },
]

export function Sidebar({ route, onNavigate, user, onLogout, mobileOpen, onCloseMobile }: SidebarProps) {
  const visibleItems = NAV_ITEMS.filter((item) => (!item.teacherOnly || user.role === 'teacher') && !(user.role === 'teacher' && item.id === 'dashboard'))

  const sidebarContent = (
    <div className="flex h-full w-68 flex-col border-r border-slate-800/80 bg-[#040918]/95 backdrop-blur-2xl">
      <div className="flex items-center justify-between border-b border-slate-800/70 px-5 py-5">
        <BrandLogo />
        <button
          onClick={onCloseMobile}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-1.5 overflow-y-auto px-3 py-5">
        <div className="mb-2 px-3 font-mono-tech text-[10px] uppercase tracking-[0.22em] text-slate-500">
          Intelligence Modules
        </div>
        {visibleItems.map((item) => {
          const Icon = item.icon
          const active = route === item.id
          return (
            <button
              key={item.id}
              onClick={() => {
                onNavigate(item.id)
                onCloseMobile()
              }}
              className={`group flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-all duration-200 ${
                active
                  ? 'border border-sky-400/35 bg-gradient-to-r from-sky-500/18 via-indigo-500/10 to-transparent text-white shadow-[0_0_20px_rgba(56,189,248,0.12)]'
                  : 'border border-transparent text-slate-400 hover:bg-slate-800/50 hover:text-slate-100'
              }`}
            >
              <div
                className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border transition-colors ${
                  active
                    ? 'border-sky-400/40 bg-slate-900/90 ' + item.accent
                    : 'border-slate-800 bg-slate-900/60 text-slate-400 group-hover:text-white'
                }`}
              >
                <Icon className="h-4 w-4" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-medium">{user.role === 'teacher' && item.id === 'assessment' ? 'Educator Practice' : item.label}</div>
                <div className="truncate text-[11px] text-slate-500">{item.sub}</div>
              </div>
            </button>
          )
        })}
      </nav>

      {/* Bottom Profile Card */}
      <div className="border-t border-slate-800/70 p-4">
        <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-sky-500 via-purple-500 to-amber-500 font-display text-sm font-bold text-slate-950">
              {user.avatar_initials}
            </div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-semibold text-white">{user.name}</div>
              <div className="truncate font-mono-tech text-[10px] uppercase tracking-wider text-sky-300">
                {user.role} · {user.xp_points} XP
              </div>
            </div>
          </div>
          <button
            onClick={onLogout}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700/70 bg-slate-800/50 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:border-rose-400/40 hover:bg-rose-500/10 hover:text-rose-200"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </div>
    </div>
  )

  return (
    <>
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-30 lg:block">
        {sidebarContent}
      </aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/70 backdrop-blur-sm" onClick={onCloseMobile} />
          <div className="relative z-10 h-full">{sidebarContent}</div>
        </div>
      )}
    </>
  )
}
