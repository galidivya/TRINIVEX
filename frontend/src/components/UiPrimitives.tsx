import { Brain, Radar, Sparkles } from 'lucide-react'

export function BrandLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-3 select-none">
      <div className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-sky-500/25 via-purple-500/20 to-amber-500/25 border border-sky-400/35 shadow-[0_0_24px_rgba(56,189,248,0.22)]">
        <svg viewBox="0 0 36 36" className="h-6 w-6" fill="none" aria-hidden="true">
          <polygon points="18,3 31,26 5,26" stroke="#38bdf8" strokeWidth="1.9" fill="rgba(56,189,248,0.08)" />
          <circle cx="18" cy="19" r="5.5" stroke="#a855f7" strokeWidth="1.8" />
          <circle cx="18" cy="19" r="2.2" fill="#f59e0b" />
          <circle cx="18" cy="3" r="1.8" fill="#38bdf8" />
          <circle cx="31" cy="26" r="1.8" fill="#f59e0b" />
          <circle cx="5" cy="26" r="1.8" fill="#a855f7" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="font-display text-base font-bold tracking-[0.14em] text-white">
            TRINIVEX
          </div>
          <div className="font-mono-tech text-[10px] tracking-[0.2em] text-sky-300/80 uppercase">
            BY STARKTECH
          </div>
        </div>
      )}
    </div>
  )
}

export function EngineBadge({ engine }: { engine: 'STARK' | 'LOKI' | 'STRANGE' }) {
  const styles = {
    STARK: {
      cls: 'bg-sky-500/12 text-sky-300 border-sky-400/35 shadow-[0_0_12px_rgba(56,189,248,0.16)]',
      icon: Brain,
      label: 'STARK · BKT',
    },
    LOKI: {
      cls: 'bg-purple-500/12 text-purple-300 border-purple-400/35 shadow-[0_0_12px_rgba(168,85,247,0.16)]',
      icon: Radar,
      label: 'LOKI · DIAGNOSTIC',
    },
    STRANGE: {
      cls: 'bg-amber-500/12 text-amber-300 border-amber-400/35 shadow-[0_0_12px_rgba(245,158,11,0.16)]',
      icon: Sparkles,
      label: 'STRANGE · EIG',
    },
  }[engine]

  const Icon = styles.icon
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium tracking-wider font-mono-tech ${styles.cls}`}>
      <Icon className="h-3 w-3" />
      {styles.label}
    </span>
  )
}

export function MetricCard({
  label,
  value,
  subtext,
  accent = 'blue',
  icon: Icon,
}: {
  label: string
  value: string | number
  subtext?: string
  accent?: 'blue' | 'violet' | 'gold' | 'emerald'
  icon?: any
}) {
  const palette = {
    blue: 'border-sky-400/25 from-sky-500/12 text-sky-300',
    violet: 'border-purple-400/25 from-purple-500/12 text-purple-300',
    gold: 'border-amber-400/25 from-amber-500/12 text-amber-300',
    emerald: 'border-emerald-400/25 from-emerald-500/12 text-emerald-300',
  }[accent]

  return (
    <div className={`glass-panel relative overflow-hidden rounded-2xl p-5 border ${palette.split(' ')[0]} transition-all duration-300 hover:translate-y-[-2px]`}>
      <div className={`pointer-events-none absolute -right-8 -top-8 h-24 w-24 rounded-full bg-gradient-to-br ${palette.split(' ')[1]} to-transparent blur-2xl`} />
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">{label}</span>
        {Icon && (
          <div className={`rounded-lg bg-slate-900/70 p-2 border border-white/5 ${palette.split(' ')[2]}`}>
            <Icon className="h-4 w-4" />
          </div>
        )}
      </div>
      <div className="mt-2 font-display text-3xl font-bold tracking-tight text-white">
        {value}
      </div>
      {subtext && <div className="mt-1.5 text-xs text-slate-400">{subtext}</div>}
    </div>
  )
}

export function DifficultyBadge({ difficulty }: { difficulty: string }) {
  const d = difficulty.toLowerCase()
  const cls =
    d === 'easy'
      ? 'bg-emerald-500/12 text-emerald-300 border-emerald-400/30'
      : d === 'hard'
      ? 'bg-rose-500/12 text-rose-300 border-rose-400/30'
      : 'bg-amber-500/12 text-amber-300 border-amber-400/30'
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wider ${cls}`}>
      {difficulty}
    </span>
  )
}

export function LearningStateBadge({ state }: { state: string }) {
  const s = (state || 'not_assessed').toLowerCase()
  const config: Record<string, { label: string; cls: string }> = {
    not_assessed: {
      label: 'Not Assessed',
      cls: 'bg-slate-800/80 text-slate-300 border-slate-600/60',
    },
    learning: {
      label: 'Learning',
      cls: 'bg-sky-500/12 text-sky-300 border-sky-400/35',
    },
    remediation: {
      label: 'Remediation',
      cls: 'bg-purple-500/18 text-purple-200 border-purple-400/50',
    },
    developing: {
      label: 'Developing',
      cls: 'bg-amber-500/12 text-amber-300 border-amber-400/35',
    },
    mastered: {
      label: 'Mastered',
      cls: 'bg-emerald-500/14 text-emerald-300 border-emerald-400/40',
    },
  }
  const c = config[s] || config.not_assessed
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${c.cls}`}>
      {s === 'remediation' && <span className="h-1.5 w-1.5 rounded-full bg-purple-300 animate-pulse" />}
      {c.label}
    </span>
  )
}

export function MasteryBar({ value, color = '#38bdf8' }: { value: number; color?: string }) {
  const clamped = Math.max(0, Math.min(100, value))
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800/90">
      <div
        className="h-full rounded-full transition-all duration-700 ease-out"
        style={{ width: `${clamped}%`, background: `linear-gradient(90deg, ${color}bb, ${color})` }}
      />
    </div>
  )
}
