import { CheckCircle2, Brain, Radar, Sparkles, ArrowRight } from 'lucide-react'
import type { EngineTrace } from '../types'

export function ProcessingPipeline({
  stage,
  trace,
}: {
  stage: 'stark' | 'loki' | 'strange' | 'complete'
  trace?: EngineTrace | null
}) {
  const steps = [
    {
      key: 'stark',
      label: 'STARK',
      sub: 'BKT Mastery Update',
      icon: Brain,
      done: ['loki', 'strange', 'complete'].includes(stage),
      active: stage === 'stark',
      color: 'text-sky-300 border-sky-400/50 bg-sky-500/12',
      detail: trace
        ? `${trace.stark.previously_assessed === false ? 'Not Assessed' : `${(trace.stark.mastery_before * 100).toFixed(1)}%`} → ${(trace.stark.mastery_after * 100).toFixed(1)}% (${trace.stark.mastery_delta >= 0 ? '+' : ''}${(trace.stark.mastery_delta * 100).toFixed(1)}%)`
        : 'Updating Bayesian posterior...',
    },
    {
      key: 'loki',
      label: 'LOKI',
      sub: 'Misconception Scan',
      icon: Radar,
      done: ['strange', 'complete'].includes(stage),
      active: stage === 'loki',
      color: 'text-purple-300 border-purple-400/50 bg-purple-500/12',
      detail: trace
        ? trace.loki.misconception_detected
          ? `Flagged: ${trace.loki.title}`
          : 'No misconception triggered'
        : 'Mapping distractor rules...',
    },
    {
      key: 'strange',
      label: 'STRANGE',
      sub: 'EIG Question Select',
      icon: Sparkles,
      done: stage === 'complete',
      active: stage === 'strange',
      color: 'text-amber-300 border-amber-400/50 bg-amber-500/12',
      detail: trace?.strange
        ? `${trace.strange.selected.concept_name} (${trace.strange.selected.difficulty}, EIG ${trace.strange.selected.expected_information_gain.toFixed(3)})`
        : 'Maximizing entropy reduction...',
    },
  ]

  return (
    <div className="glass-panel rounded-2xl border border-slate-700/60 p-4">
      <div className="mb-3 flex items-center justify-between">
        <span className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-slate-400">
          LIVE ENGINE COLLABORATION PIPELINE
        </span>
        <span className="font-mono-tech text-[10px] text-emerald-300">
          {stage === 'complete' ? 'DECISION READY' : `PROCESSING ${stage.toUpperCase()}...`}
        </span>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-[1fr_auto_1fr_auto_1fr] md:items-center">
        {steps.map((s, idx) => {
          const Icon = s.icon
          return (
            <div key={s.key} className="contents">
              <div
                className={`rounded-xl border p-3 transition-all duration-300 ${
                  s.done || s.active ? s.color : 'border-slate-800 bg-slate-900/50 text-slate-500'
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Icon className={`h-4 w-4 ${s.active ? 'animate-pulse' : ''}`} />
                    <span className="font-mono-tech text-xs font-semibold tracking-wider">{s.label}</span>
                  </div>
                  {s.done && <CheckCircle2 className="h-4 w-4 text-emerald-400" />}
                </div>
                <div className="mt-1 text-[11px] opacity-80">{s.sub}</div>
                <div className="mt-1.5 truncate text-xs font-medium text-white">{s.detail}</div>
              </div>
              {idx < steps.length - 1 && (
                <ArrowRight className="hidden h-4 w-4 text-slate-500 md:block" />
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
