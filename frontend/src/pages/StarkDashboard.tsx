import { useEffect, useState } from 'react'
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import { Brain, Activity, Info, ShieldAlert, Gauge } from 'lucide-react'
import { api } from '../api'
import { MetricCard, MasteryBar, EngineBadge, LearningStateBadge, DifficultyBadge } from '../components/UiPrimitives'

export function StarkDashboard({ studentId }: { studentId?: number }) {
  const [data, setData] = useState<any>(null)
  const [benchmark, setBenchmark] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api.starkOverview(studentId).then(setData).catch(err => setError(err.message)).finally(() => setLoading(false))
    api.benchmark().then(setBenchmark).catch(() => {})
  }, [])

  if (error) return <div role="alert" className="glass-panel p-5 text-rose-300">{error}</div>
  if (loading || !data) {
    return <div className="h-64 animate-pulse rounded-2xl border border-sky-400/20 bg-slate-900/60" />
  }

  const { profile, model_metadata, concept_mastery, progression, recent_updates } = data
  const lr = model_metadata.logreg_status

  const uncertaintyChart = [...concept_mastery]
    .sort((a: any, b: any) => b.uncertainty - a.uncertainty)
    .slice(0, 8)
    .map((c: any) => ({
      name: c.concept_name.length > 16 ? c.concept_name.slice(0, 16) + '…' : c.concept_name,
      uncertainty: Math.round(c.uncertainty * 100),
      mastery: c.is_assessed ? Math.round(c.demonstrated_mastery_pct) : null,
    }))

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <EngineBadge engine="STARK" />
          <h1 className="mt-2 font-display text-2xl font-bold text-white sm:text-3xl">
            STARK — Student Knowledge Prediction Engine
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Analytical Bayesian Knowledge Tracing (BKT) estimating concept mastery, readiness, and epistemic uncertainty.
          </p>
        </div>
      </div>

      {/* Transparency Banner */}
      <div className="glass-panel-stark rounded-2xl p-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <Info className="h-5 w-5 text-sky-300 shrink-0 mt-0.5" />
          <div className="text-xs text-slate-300">
            <strong className="text-sky-200">Model Transparency:</strong> Primary estimator is analytical{' '}
            <span className="font-mono-tech text-sky-300">BKT HMM</span> (per-concept P(L₀), P(T), P(G), P(S)). Secondary predictor is{' '}
            <span className="font-mono-tech text-sky-300">LogisticRegression</span> fit on {lr.sample_count} local synthetic log entries
            {lr.trained ? ` (illustrative in-sample fit: ${(lr.in_sample_fit_rate * 100).toFixed(1)}%, not real-world validated).` : '.'}
          </div>
        </div>
      </div>

      {benchmark?.prediction && (
        <div className="glass-panel rounded-2xl p-5">
          <h2 className="font-display font-semibold text-white">Student-held-out prediction benchmark</h2>
          <p className="mt-1 text-xs text-amber-200">{benchmark.dataset} {benchmark.prediction.students} profiles · {benchmark.prediction.responses} responses.</p>
          <div className="mt-4 grid gap-3 sm:grid-cols-3">
            {([["Training-fold baseline",benchmark.prediction.baseline],["BKT",benchmark.prediction.bkt],["Logistic regression",benchmark.prediction.logistic_regression]] as const).map(([label,m]) => (
              <div key={label} className="rounded-xl bg-slate-950/60 p-3">
                <p className="text-xs text-slate-400">{label}</p><strong className="text-lg text-sky-200">{(m.accuracy*100).toFixed(1)}% accuracy</strong>
                <p className="text-xs text-slate-300">Brier {m.brier.toFixed(3)} (lower is better)</p>
              </div>
            ))}
          </div>
          <p className="mt-3 text-xs text-slate-400">{benchmark.prediction.method}. {benchmark.limitation}</p>
        </div>
      )}

      {/* KPIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Demonstrated Mastery"
          value={profile.overall_mastery_pct !== null ? `${profile.overall_mastery_pct}%` : 'Not Assessed'}
          subtext={`${profile.assessed_concepts_count ?? 0}/${profile.total_concepts_count ?? 20} concepts assessed (priors excluded)`}
          accent="blue"
          icon={Brain}
        />
        <MetricCard
          label="Predicted P(Correct)"
          value={profile.predicted_readiness_pct !== null ? `${profile.predicted_readiness_pct}%` : 'Not Assessed'}
          subtext="Difficulty-adjusted readiness (medium)"
          accent="emerald"
          icon={Gauge}
        />
        <MetricCard label="Avg Uncertainty" value={`${profile.average_uncertainty_pct}%`} subtext="Binary entropy + low-evidence bonus" accent="gold" icon={ShieldAlert} />
        <MetricCard label="Recent Updates" value={recent_updates.length} subtext="Logged Bayesian transitions" accent="violet" icon={Activity} />
      </div>

      {/* Graphs */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="glass-panel rounded-2xl p-5 xl:col-span-7">
          <h2 className="font-display text-base font-semibold text-white">Knowledge Progression Curve</h2>
          <p className="mb-4 text-xs text-slate-400">Overall mastery trajectory across assessed concepts only</p>
          <div className="h-64">
            {progression.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center rounded-xl border border-dashed border-slate-700/70 bg-slate-950/40 px-6 text-center">
                <Brain className="h-8 w-8 text-slate-500 mb-2" />
                <div className="text-sm font-medium text-slate-200">Not Assessed Yet</div>
                <p className="mt-1 text-xs text-slate-400">
                  Internal BKT priors are kept separate from demonstrated knowledge. Complete an assessment question to populate this curve.
                </p>
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={progression}>
                  <defs>
                    <linearGradient id="starkArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#0ea5e9" stopOpacity={0.45} />
                      <stop offset="95%" stopColor="#0ea5e9" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 3" />
                  <XAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} unit="%" />
                  <Tooltip contentStyle={{ backgroundColor: '#060d1f', border: '1px solid rgba(56,189,248,0.4)', borderRadius: 12, fontSize: 12 }} />
                  <Area type="monotone" dataKey="overall_mastery" name="Overall Mastery %" stroke="#38bdf8" strokeWidth={2.5} fill="url(#starkArea)" />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5 xl:col-span-5">
          <h2 className="font-display text-base font-semibold text-white">Highest Uncertainty Concepts</h2>
          <p className="mb-4 text-xs text-slate-400">Concepts where new questions yield the largest information gain</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={uncertaintyChart} layout="vertical" margin={{ left: 10, right: 16 }}>
                <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} unit="%" />
                <YAxis type="category" dataKey="name" tick={{ fill: '#cbd5e1', fontSize: 10 }} axisLine={false} tickLine={false} width={110} />
                <Tooltip contentStyle={{ backgroundColor: '#060d1f', border: '1px solid rgba(56,189,248,0.4)', borderRadius: 12, fontSize: 12 }} />
                <Bar dataKey="uncertainty" name="Uncertainty %" fill="#38bdf8" radius={[0, 6, 6, 0]} barSize={16} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Synthetic LogisticRegression Coefficients */}
      {lr.trained && lr.coefficients && (
        <div className="glass-panel rounded-2xl p-5">
          <h2 className="font-display text-base font-semibold text-white">Secondary Statistical Baseline — LogisticRegression Weights</h2>
          <p className="mt-1 text-xs text-slate-400">{lr.disclaimer}</p>
          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {Object.entries(lr.coefficients).map(([k, v]: any) => (
              <div key={k} className="rounded-xl border border-sky-400/20 bg-slate-950/60 p-3">
                <div className="font-mono-tech text-[10px] uppercase text-slate-400">{k}</div>
                <div className="mt-1 font-display text-xl font-bold text-sky-300">{v >= 0 ? `+${v}` : v}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Concept Table with BKT Parameters */}
      <div className="glass-panel rounded-2xl p-5">
        <h2 className="mb-4 font-display text-base font-semibold text-white">Concept-Level Knowledge Profile & BKT Parameters</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="pb-2.5 pr-4 font-medium">Concept</th>
                <th className="pb-2.5 pr-4 font-medium">State</th>
                <th className="pb-2.5 pr-4 font-medium">Difficulty</th>
                <th className="pb-2.5 pr-4 font-medium w-44">Demonstrated Mastery</th>
                <th className="pb-2.5 pr-4 font-medium">BKT Prior P(L₀)</th>
                <th className="pb-2.5 pr-4 font-medium">P(Correct)</th>
                <th className="pb-2.5 pr-4 font-medium">Attempts</th>
                <th className="pb-2.5 font-medium">BKT (T/G/S)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {concept_mastery.map((c: any) => {
                const assessed = c.is_assessed && c.demonstrated_mastery_pct !== null
                return (
                  <tr key={c.concept_id} className="hover:bg-slate-800/30">
                    <td className="py-3 pr-4">
                      <div className="font-medium text-white">{c.concept_name}</div>
                      <div className="text-[10px] text-slate-500">{c.subject_name}</div>
                    </td>
                    <td className="py-3 pr-4">
                      <LearningStateBadge state={c.learning_state || (assessed ? 'learning' : 'not_assessed')} />
                    </td>
                    <td className="py-3 pr-4">
                      <DifficultyBadge difficulty={c.current_difficulty || 'easy'} />
                    </td>
                    <td className="py-3 pr-4">
                      {assessed ? (
                        <div className="flex items-center gap-2">
                          <div className="flex-1">
                            <MasteryBar value={c.demonstrated_mastery_pct} color={c.remediation_active ? '#a855f7' : '#38bdf8'} />
                          </div>
                          <span className="font-mono-tech text-sky-300 w-9 text-right">
                            {Math.round(c.demonstrated_mastery_pct)}%
                          </span>
                        </div>
                      ) : (
                        <span className="text-[11px] italic text-slate-400">Not Assessed</span>
                      )}
                    </td>
                    <td className="py-3 pr-4 font-mono-tech text-slate-400" title="Internal BKT initialization prior only — not displayed as student mastery">
                      {Math.round((c.bkt_prior ?? c.bkt_p_l0) * 100)}%
                    </td>
                    <td className="py-3 pr-4 font-mono-tech text-emerald-300">
                      {assessed && c.predicted_p_correct !== null ? `${Math.round(c.predicted_p_correct * 100)}%` : '—'}
                    </td>
                    <td className="py-3 pr-4 text-slate-300">{c.correct_count}/{c.attempts_count}</td>
                    <td className="py-3 font-mono-tech text-[11px] text-slate-400">
                      {c.bkt_p_t.toFixed(2)} / {c.bkt_p_g.toFixed(2)} / {c.bkt_p_s.toFixed(2)}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Recent Bayesian Transitions */}
      <div className="glass-panel rounded-2xl p-5">
        <h2 className="mb-4 font-display text-base font-semibold text-white">Recent Bayesian Mastery Updates</h2>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {recent_updates.slice(0, 6).map((u: any) => {
            const delta = (u.mastery_after - u.mastery_before) * 100
            return (
              <div key={u.id} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-xs font-semibold text-white">{u.concept_name}</span>
                  <span className={`font-mono-tech text-xs font-semibold ${delta >= 0 ? 'text-emerald-300' : 'text-rose-300'}`}>
                    {delta >= 0 ? `+${delta.toFixed(1)}%` : `${delta.toFixed(1)}%`}
                  </span>
                </div>
                <div className="mt-1 font-mono-tech text-[11px] text-slate-400">
                  {(u.mastery_before * 100).toFixed(1)}% → {(u.mastery_after * 100).toFixed(1)}% · {u.difficulty}
                </div>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
