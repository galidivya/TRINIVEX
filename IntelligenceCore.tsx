import { Brain, Radar, Sparkles } from 'lucide-react'

interface IntelligenceCoreProps {
  activeStage?: 'idle' | 'stark' | 'loki' | 'strange' | 'complete'
  masteryPct?: number | null
  activeMisconceptions?: number
  nextEig?: number
  compact?: boolean
  statusMessage?: string
}

export function IntelligenceCore({
  activeStage = 'idle',
  masteryPct = null,
  activeMisconceptions = 0,
  nextEig = 0.21,
  compact = false,
  statusMessage,
}: IntelligenceCoreProps) {
  const isStark = activeStage === 'stark' || activeStage === 'complete'
  const isLoki = activeStage === 'loki' || activeStage === 'complete'
  const isStrange = activeStage === 'strange' || activeStage === 'complete'
  const isAssessed = masteryPct !== null && masteryPct !== undefined

  return (
    <div className={`glass-panel relative overflow-hidden rounded-2xl border border-sky-400/20 ${compact ? 'p-4' : 'p-6'}`}>
      <div className="pointer-events-none absolute inset-0 holo-grid opacity-55" />
      <div className="relative flex flex-col items-center gap-5 lg:flex-row lg:justify-between">
        {/* Left: Orbital Tri-Engine Core */}
        <div className={`relative flex shrink-0 items-center justify-center ${compact ? 'h-36 w-36' : 'h-48 w-48'}`}>
          {/* Outer rotating gold ring */}
          <svg
            viewBox="0 0 200 200"
            className="absolute inset-0 h-full w-full animate-orbit-slow opacity-70"
            aria-hidden="true"
          >
            <circle
              cx="100"
              cy="100"
              r="90"
              fill="none"
              stroke="url(#strangeGrad)"
              strokeWidth="1.2"
              strokeDasharray="10 14"
            />
            <defs>
              <linearGradient id="strangeGrad" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="#f59e0b" />
                <stop offset="50%" stopColor="#38bdf8" stopOpacity="0.2" />
                <stop offset="100%" stopColor="#a855f7" />
              </linearGradient>
            </defs>
          </svg>

          {/* Mid rotating ring */}
          <svg
            viewBox="0 0 200 200"
            className="absolute inset-0 h-full w-full animate-orbit"
            aria-hidden="true"
          >
            <circle
              cx="100"
              cy="100"
              r="70"
              fill="none"
              stroke={activeStage === 'loki' ? '#a855f7' : activeStage === 'strange' ? '#f59e0b' : '#38bdf8'}
              strokeWidth="1.5"
              strokeOpacity="0.55"
              strokeDasharray="34 22 6 14"
            />
            {/* Connecting orbital nodes */}
            <circle cx="100" cy="30" r="5" fill="#38bdf8" />
            <circle cx="160" cy="135" r="5" fill="#a855f7" />
            <circle cx="40" cy="135" r="5" fill="#f59e0b" />
          </svg>

          {/* Triangular neural link lines */}
          <svg viewBox="0 0 200 200" className="absolute inset-0 h-full w-full opacity-55" aria-hidden="true">
            <polygon
              points="100,44 152,134 48,134"
              fill="none"
              stroke="rgba(148,163,184,0.35)"
              strokeWidth="1"
            />
          </svg>

          {/* Core Pulse */}
          <div
            className={`relative z-10 flex flex-col items-center justify-center rounded-full border bg-slate-950/90 text-center transition-all duration-500 animate-pulse-glow ${
              compact ? 'h-20 w-20' : 'h-24 w-24'
            } ${
              activeStage === 'loki'
                ? 'border-purple-400/70 shadow-[0_0_38px_rgba(168,85,247,0.48)]'
                : activeStage === 'strange'
                ? 'border-amber-400/70 shadow-[0_0_38px_rgba(245,158,11,0.45)]'
                : 'border-sky-400/70 shadow-[0_0_38px_rgba(56,189,248,0.45)]'
            }`}
          >
            <span className="font-mono-tech text-[9px] tracking-[0.22em] text-slate-400 uppercase">CORE</span>
            <span className={`font-display font-bold text-white ${isAssessed ? 'text-xl' : 'text-xs leading-tight px-1'}`}>
              {isAssessed ? `${masteryPct!.toFixed(0)}%` : 'Not Assessed'}
            </span>
            <span className="font-mono-tech text-[8px] text-sky-300/80 uppercase">
              {activeStage === 'idle' ? 'SYNCED' : activeStage}
            </span>
          </div>
        </div>

        {/* Right: Three Engine Live Readouts */}
        <div className="w-full flex-1 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <div className="font-mono-tech text-[10px] uppercase tracking-[0.22em] text-sky-300/80">
                TRINIVEX INTELLIGENCE CORE
              </div>
              <h3 className="font-display text-lg font-semibold text-white">
                {statusMessage || 'Tri-Engine Collaborative Pipeline Active'}
              </h3>
            </div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/30 bg-emerald-500/10 px-2.5 py-1 text-[10px] font-mono-tech uppercase tracking-wider text-emerald-300">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
              Live DB Sync
            </span>
          </div>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            <div
              className={`rounded-xl border p-3 transition-all duration-300 ${
                isStark
                  ? 'border-sky-400/70 bg-sky-500/15 shadow-[0_0_20px_rgba(56,189,248,0.2)]'
                  : 'border-sky-400/20 bg-slate-900/60'
              }`}
            >
              <div className="flex items-center gap-2 text-sky-300">
                <Brain className="h-4 w-4" />
                <span className="font-mono-tech text-[11px] font-semibold tracking-wider">01 STARK</span>
              </div>
              <div className="mt-1.5 font-display text-lg font-bold text-white">
                {isAssessed ? `${masteryPct!.toFixed(1)}%` : 'Not Assessed'}
              </div>
              <div className="text-[11px] text-slate-400">
                {isAssessed ? 'Demonstrated Mastery (BKT)' : 'Awaiting first response'}
              </div>
            </div>

            <div
              className={`rounded-xl border p-3 transition-all duration-300 ${
                isLoki
                  ? 'border-purple-400/70 bg-purple-500/15 shadow-[0_0_20px_rgba(168,85,247,0.2)]'
                  : 'border-purple-400/20 bg-slate-900/60'
              }`}
            >
              <div className="flex items-center gap-2 text-purple-300">
                <Radar className="h-4 w-4" />
                <span className="font-mono-tech text-[11px] font-semibold tracking-wider">02 LOKI</span>
              </div>
              <div className="mt-1.5 font-display text-lg font-bold text-white">{activeMisconceptions}</div>
              <div className="text-[11px] text-slate-400">Active Misconceptions</div>
            </div>

            <div
              className={`rounded-xl border p-3 transition-all duration-300 ${
                isStrange
                  ? 'border-amber-400/70 bg-amber-500/15 shadow-[0_0_20px_rgba(245,158,11,0.2)]'
                  : 'border-amber-400/20 bg-slate-900/60'
              }`}
            >
              <div className="flex items-center gap-2 text-amber-300">
                <Sparkles className="h-4 w-4" />
                <span className="font-mono-tech text-[11px] font-semibold tracking-wider">03 STRANGE</span>
              </div>
              <div className="mt-1.5 font-display text-lg font-bold text-white">{nextEig.toFixed(3)}</div>
              <div className="text-[11px] text-slate-400">Next Best EIG (bits)</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
