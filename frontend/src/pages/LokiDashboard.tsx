import { useEffect, useState } from 'react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
} from 'recharts'
import { Radar, AlertTriangle, CheckCircle2, Info, Lightbulb, Target } from 'lucide-react'
import { api } from '../api'
import { EngineBadge, MetricCard } from '../components/UiPrimitives'
import type { PageRoute } from '../types'

const PURPLE_COLORS = ['#a855f7', '#c084fc', '#818cf8', '#f59e0b', '#38bdf8', '#ec4899']

export function LokiDashboard({
  onNavigate, studentId,
}: {
  studentId?: number
  onNavigate: (route: PageRoute, opts?: { conceptId?: number }) => void
}) {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const load = () => {
    setLoading(true)
    api.lokiOverview(studentId).then(setData).catch(err => setError(err.message)).finally(() => setLoading(false))
  }

  useEffect(() => {
    load()
  }, [])

  const handleTargetedReview = async (m: any) => {
    setError('')
    try { await api.startAssessment({concept_id:m.concept_id,detection_id:m.id,target_questions:6,educator_practice:true}); onNavigate('assessment') }
    catch (err: any) { setError(err.message || 'Complete guided practice first.') }
  }

  if (error && !data) return <div role="alert" className="glass-panel p-5 text-rose-300">{error}</div>
  if (loading || !data) {
    return <div className="h-64 animate-pulse rounded-2xl border border-purple-400/20 bg-slate-900/60" />
  }

  const { model_metadata, fingerprint, detected_misconceptions, frequency_chart, incorrect_patterns } = data

  return (
    <div className="space-y-6">
      <div>
        <EngineBadge engine="LOKI" />
        <h1 className="mt-2 font-display text-2xl font-bold text-white sm:text-3xl">
          LOKI — Misconception Detection Engine
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Identifies the conceptual misunderstanding behind wrong distractors rather than marking answers merely incorrect.
        </p>
      </div>

      {/* Transparency Note */}
      <div className="glass-panel-loki rounded-2xl p-4 flex items-start gap-3">
        <Info className="h-5 w-5 text-purple-300 shrink-0 mt-0.5" />
        <div className="text-xs text-slate-300">
          <strong className="text-purple-200">Method Label:</strong>{' '}
          <span className="font-mono-tech text-purple-300">{model_metadata.model_type}</span>.{' '}
          {model_metadata.transparency_note}
        </div>
      </div>

      {/* Fingerprint KPIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Total Triggers" value={fingerprint.total_detections} subtext="Cumulative distractor hits" accent="violet" icon={Radar} />
        <MetricCard label="Active Signatures" value={fingerprint.active_unique} subtext="Unresolved conceptual gaps" accent="gold" icon={AlertTriangle} />
        <MetricCard label="Recurring Patterns" value={fingerprint.recurring_count} subtext="Triggered 2+ times in history" accent="blue" icon={AlertTriangle} />
        <MetricCard label="Dominant Error Class" value={fingerprint.dominant_category.split(' ')[0]} subtext={fingerprint.dominant_category} accent="violet" icon={Lightbulb} />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="glass-panel rounded-2xl p-5 xl:col-span-7">
          <h2 className="font-display text-base font-semibold text-white">Misconception Frequency</h2>
          <p className="mb-4 text-xs text-slate-400">Most frequent conceptual traps mapped by LOKI</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={frequency_chart} layout="vertical" margin={{ left: 10, right: 16 }}>
                <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" allowDecimals={false} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="label" tick={{ fill: '#e2e8f0', fontSize: 10 }} axisLine={false} tickLine={false} width={160} />
                <Tooltip contentStyle={{ backgroundColor: '#120a24', border: '1px solid rgba(168,85,247,0.45)', borderRadius: 12, fontSize: 12 }} />
                <Bar dataKey="occurrences" name="Occurrences" fill="#a855f7" radius={[0, 8, 8, 0]} barSize={18} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5 xl:col-span-5">
          <h2 className="font-display text-base font-semibold text-white">Error Category Fingerprint</h2>
          <p className="mb-4 text-xs text-slate-400">Distribution across cognitive error families</p>
          <div className="h-64 flex flex-col">
            <div className="flex-1 min-h-0">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={fingerprint.category_distribution}
                    dataKey="count"
                    nameKey="category"
                    cx="50%"
                    cy="50%"
                    innerRadius={48}
                    outerRadius={78}
                    paddingAngle={3}
                  >
                    {fingerprint.category_distribution.map((_: any, i: number) => (
                      <Cell key={i} fill={PURPLE_COLORS[i % PURPLE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={{ backgroundColor: '#120a24', border: '1px solid rgba(168,85,247,0.45)', borderRadius: 12, fontSize: 12 }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-2 flex flex-wrap justify-center gap-x-3 gap-y-1">
              {fingerprint.category_distribution.slice(0, 6).map((c: any, i: number) => (
                <span key={c.category} className="inline-flex items-center gap-1.5 text-[10px] text-slate-300">
                  <span className="h-2 w-2 rounded-full" style={{ backgroundColor: PURPLE_COLORS[i % PURPLE_COLORS.length] }} />
                  {c.category} ({c.count})
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Detected Misconceptions Detail List */}
      <div className="glass-panel rounded-2xl p-5">
        <h2 className="mb-4 font-display text-base font-semibold text-white">Identified Misconceptions & Corrective Exercises</h2>
        {error && <p role="alert" className="mb-3 text-xs text-rose-300">{error}</p>}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {detected_misconceptions.map((m: any) => (
            <div
              key={m.id}
              className={`rounded-2xl border p-4 transition-all ${
                m.resolved
                  ? 'border-emerald-400/20 bg-slate-950/40 opacity-75'
                  : 'border-purple-400/30 bg-purple-950/20'
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-display text-sm font-semibold text-white">{m.title}</span>
                    {m.occurrences >= 2 && !m.resolved && (
                      <span className="rounded-full border border-rose-400/40 bg-rose-500/15 px-2 py-0.5 text-[10px] font-semibold uppercase text-rose-200">
                        Recurring
                      </span>
                    )}
                  </div>
                  <div className="mt-0.5 text-[11px] text-purple-300">
                    {m.subject_name} · {m.concept_name} · {m.category}
                  </div>
                </div>
                <span className="rounded-full border border-purple-400/30 bg-purple-500/15 px-2.5 py-0.5 font-mono-tech text-[11px] text-purple-200">
                  {m.occurrences}×
                </span>
              </div>

              <p className="mt-2.5 text-xs leading-relaxed text-slate-300">
                <strong className="text-slate-200">Why it happens:</strong> {m.why_it_happens}
              </p>
              <div className="mt-2.5 rounded-xl border border-purple-400/20 bg-slate-950/70 p-3 text-xs text-purple-100">
                <strong>Corrective Strategy:</strong> {m.corrective_tip}
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-end gap-2">
                {studentId === undefined && <button
                  onClick={() => m.resolved ? onNavigate('assessment', { conceptId: m.concept_id }) : handleTargetedReview(m)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-amber-400/35 bg-amber-500/12 px-3 py-1.5 text-[11px] font-semibold text-amber-200 hover:bg-amber-500/22"
                >
                  <Target className="h-3.5 w-3.5" /> {m.resolved ? 'Drill Concept' : 'Targeted Review'}
                </button>}
                {!m.resolved && m.remediation_active ? (
                  <span className="text-[11px] text-purple-200">{m.remediation_reviewed ? 'Review confirmed' : 'Review required'} · {m.remediation_progress}/2 correct</span>
                ) : !m.resolved ? (
                  <span className="text-[11px] text-amber-200">Evidence needed</span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-[11px] text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5" /> Recovery evidence
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Incorrect Answer Pattern Log */}
      <div className="glass-panel rounded-2xl p-5">
        <h2 className="mb-4 font-display text-base font-semibold text-white">Recent Incorrect Answer Patterns Analyzed</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="pb-2.5 pr-3 font-medium">Concept</th>
                <th className="pb-2.5 pr-3 font-medium">Choice</th>
                <th className="pb-2.5 pr-3 font-medium">Misconception Trigger</th>
                <th className="pb-2.5 font-medium">Category</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {incorrect_patterns.map((p: any) => (
                <tr key={p.id} className="hover:bg-slate-800/30">
                  <td className="py-2.5 pr-3 font-medium text-white">{p.concept_name}</td>
                  <td className="py-2.5 pr-3 font-mono-tech">
                    <span className="text-rose-300">{p.selected_option}</span>
                    <span className="text-slate-500"> (ans: {p.correct_option})</span>
                  </td>
                  <td className="py-2.5 pr-3 text-purple-200">{p.misconception_title || 'Unmapped Error'}</td>
                  <td className="py-2.5 text-slate-400">{p.category || 'General'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
