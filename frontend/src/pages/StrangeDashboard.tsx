import { useEffect, useState } from 'react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from 'recharts'
import { Sparkles, Target, Compass, ArrowRight, Info, Layers } from 'lucide-react'
import { api } from '../api'
import { EngineBadge, DifficultyBadge, MasteryBar, MetricCard, LearningStateBadge } from '../components/UiPrimitives'
import type { PageRoute } from '../types'

export function StrangeDashboard({
  onNavigate, studentId,
}: {
  studentId?: number
  onNavigate: (route: PageRoute, opts?: { conceptId?: number }) => void
}) {
  const [data, setData] = useState<any>(null)
  const [benchmark, setBenchmark] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api.strangeOverview(studentId).then(setData).catch(err => setError(err.message)).finally(() => setLoading(false))
    api.benchmark().then(setBenchmark).catch(() => {})
  }, [])

  if (error) return <div role="alert" className="glass-panel p-5 text-rose-300">{error}</div>
  if (loading || !data) {
    return <div className="h-64 animate-pulse rounded-2xl border border-amber-400/20 bg-slate-900/60" />
  }

  const { model_metadata, next_best_question, ranked_candidates, roadmap } = data
  const topScore = next_best_question?.score_breakdown

  const chartData = ranked_candidates.map((c: any, idx: number) => ({
    label: `#${idx + 1} ${c.concept_name.split(' ')[0]}`,
    eig: Number((c.expected_information_gain * 100).toFixed(1)),
    score: Number((c.total_score * 100).toFixed(1)),
  }))

  return (
    <div className="space-y-6">
      <div>
        <EngineBadge engine="STRANGE" />
        <h1 className="mt-2 font-display text-2xl font-bold text-white sm:text-3xl">
          STRANGE — Intelligent Question Selection Engine
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Selects the highest-utility next question using binary entropy Expected Information Gain (EIG) and adaptive ZPD difficulty matching.
        </p>
      </div>

      {/* Formula Card */}
      <div className="glass-panel-strange rounded-2xl p-4 flex items-start gap-3">
        <Info className="h-5 w-5 text-amber-300 shrink-0 mt-0.5" />
        <div className="text-xs text-slate-300">
          <strong className="text-amber-200">Selection Policy:</strong>{' '}
          <code className="rounded bg-slate-950/70 px-2 py-0.5 font-mono-tech text-[11px] text-amber-300">
            {model_metadata.formula}
          </code>
        </div>
      </div>

      {benchmark?.selection && (
        <div className="glass-panel rounded-2xl p-5">
          <h2 className="font-display font-semibold text-white">Diagnostic efficiency benchmark</h2>
          <p className="mt-1 text-xs text-amber-200">{benchmark.dataset} Same {benchmark.selection.budget} Easy-item budget for {benchmark.selection.students} profiles.</p>
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {([["STRANGE",benchmark.selection.strange],["Random eligible (mean)",benchmark.selection.random]] as const).map(([label,m]) => (
              <div key={label} className="rounded-xl bg-slate-950/60 p-3">
                <p className="text-xs text-slate-400">{label}</p>
                <strong className="text-lg text-amber-200">{(m.accuracy*100).toFixed(1)}% held-out accuracy</strong>
                <p className="text-xs text-slate-300">Entropy reduction {m.mean_entropy_reduction_bits.toFixed(3)} bits · Brier {m.brier.toFixed(3)}</p>
              </div>
            ))}
          </div>
          <p className="mt-3 text-xs text-slate-300">{benchmark.selection.method}</p>
          <p className="mt-1 text-xs text-slate-400">{benchmark.limitation}</p>
        </div>
      )}

      {/* Top KPIs */}
      {topScore && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <MetricCard label="Top Expected Info Gain" value={`${topScore.expected_information_gain.toFixed(3)}`} subtext="Expected entropy drop (bits)" accent="gold" icon={Sparkles} />
          <MetricCard label="Adaptive Difficulty" value={topScore.difficulty.toUpperCase()} subtext="Matched to Zone of Proximal Dev" accent="blue" icon={Layers} />
          <MetricCard label="Predicted P(Correct)" value={`${(topScore.predicted_p_correct * 100).toFixed(0)}%`} subtext="Sweet spot target ≈ 62%" accent="emerald" icon={Target} />
          <MetricCard
            label="Remediation Concepts"
            value={roadmap.filter((r: any) => r.remediation_active).length}
            subtext="Locked ahead of EIG ranking"
            accent="violet"
            icon={Compass}
          />
        </div>
      )}

      {/* Next Best Question Spotlight */}
      {next_best_question && (
        <div className="glass-panel-strange rounded-3xl p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-amber-300">
                Top-Ranked Next Best Question · Q#{next_best_question.question.id}
              </div>
              <h2 className="mt-1 font-display text-xl font-bold text-white">
                {next_best_question.question.concept_name}
              </h2>
            </div>
            <div className="flex items-center gap-2">
              <DifficultyBadge difficulty={next_best_question.question.difficulty} />
              {studentId === undefined && <button
                onClick={() => onNavigate('assessment', { conceptId: next_best_question.question.concept_id })}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:brightness-110"
              >
                Answer Now <ArrowRight className="h-3.5 w-3.5" />
              </button>}
            </div>
          </div>

          <div className="mt-4 rounded-2xl border border-amber-400/25 bg-slate-950/70 p-4 text-sm text-slate-100">
            {next_best_question.question.question_text}
          </div>

          <p className="mt-3 text-xs leading-relaxed text-amber-100/90">
            <strong>Explainable Reasoning:</strong> {topScore.reason}
          </p>

          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-5">
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
              <div className="text-[10px] text-slate-400 uppercase">Current H(L)</div>
              <div className="mt-1 font-mono-tech text-base font-bold text-white">{topScore.current_entropy.toFixed(3)}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
              <div className="text-[10px] text-slate-400 uppercase">Exp. H(L) After</div>
              <div className="mt-1 font-mono-tech text-base font-bold text-sky-300">{topScore.expected_entropy_after.toFixed(3)}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
              <div className="text-[10px] text-slate-400 uppercase">Info Gain (EIG)</div>
              <div className="mt-1 font-mono-tech text-base font-bold text-amber-300">{topScore.expected_information_gain.toFixed(3)}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
              <div className="text-[10px] text-slate-400 uppercase">Misc Boost</div>
              <div className="mt-1 font-mono-tech text-base font-bold text-purple-300">+{topScore.misconception_boost.toFixed(2)}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
              <div className="text-[10px] text-slate-400 uppercase">Total Score</div>
              <div className="mt-1 font-mono-tech text-base font-bold text-emerald-300">{topScore.total_score.toFixed(3)}</div>
            </div>
          </div>
        </div>
      )}

      {/* Candidate Comparison Chart & Table */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="glass-panel rounded-2xl p-5 xl:col-span-5">
          <h2 className="font-display text-base font-semibold text-white">Top Candidates Utility Comparison</h2>
          <p className="mb-4 text-xs text-slate-400">Composite STRANGE score (×100) across top 6 unanswered items</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: '#141108', border: '1px solid rgba(245,158,11,0.45)', borderRadius: 12, fontSize: 12 }} />
                <Bar dataKey="score" name="Utility Score (×100)" fill="#f59e0b" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5 xl:col-span-7 overflow-x-auto">
          <h2 className="mb-4 font-display text-base font-semibold text-white">Candidate Score Breakdown</h2>
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="pb-2 pr-3 font-medium">Concept</th>
                <th className="pb-2 pr-3 font-medium">Diff</th>
                <th className="pb-2 pr-3 font-medium">EIG</th>
                <th className="pb-2 pr-3 font-medium">Weak</th>
                <th className="pb-2 pr-3 font-medium">ZPD</th>
                <th className="pb-2 pr-3 font-medium">Misc</th>
                <th className="pb-2 font-medium">Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {ranked_candidates.map((c: any) => (
                <tr key={c.question_id} className="hover:bg-slate-800/30">
                  <td className="py-2.5 pr-3 font-medium text-white">{c.concept_name}</td>
                  <td className="py-2.5 pr-3"><DifficultyBadge difficulty={c.difficulty} /></td>
                  <td className="py-2.5 pr-3 font-mono-tech text-amber-300">{c.expected_information_gain.toFixed(3)}</td>
                  <td className="py-2.5 pr-3 font-mono-tech text-slate-300">{c.weakness_priority.toFixed(2)}</td>
                  <td className="py-2.5 pr-3 font-mono-tech text-sky-300">{c.difficulty_match.toFixed(2)}</td>
                  <td className="py-2.5 pr-3 font-mono-tech text-purple-300">+{c.misconception_boost.toFixed(2)}</td>
                  <td className="py-2.5 font-mono-tech font-bold text-emerald-300">{c.total_score.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Personalised Learning Roadmap */}
      <div className="glass-panel rounded-2xl p-5">
        <h2 className="mb-4 font-display text-base font-semibold text-white">Personalised Learning Roadmap (All 20 Concepts)</h2>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {roadmap.slice(0, 10).map((item: any, idx: number) => (
            <div key={item.concept_id} className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono-tech text-xs text-amber-300">#{idx + 1}</span>
                    <span className="text-sm font-semibold text-white">{item.concept_name}</span>
                    <DifficultyBadge difficulty={item.recommended_difficulty} />
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-400">{item.subject_name} · {item.recommended_action}</div>
                </div>
                <LearningStateBadge state={item.learning_state || (item.is_assessed ? 'learning' : 'not_assessed')} />
              </div>
              <div className="mt-3 flex items-center gap-3">
                <div className="flex-1">
                  {item.is_assessed && item.mastery_prob !== null ? (
                    <MasteryBar value={item.mastery_prob * 100} color={item.remediation_active ? '#a855f7' : '#f59e0b'} />
                  ) : (
                    <div className="h-2 w-full rounded-full bg-slate-800/60" />
                  )}
                </div>
                <span className="font-mono-tech text-xs text-slate-200">
                  {item.is_assessed && item.mastery_prob !== null ? `${(item.mastery_prob * 100).toFixed(0)}%` : 'Not Assessed'}
                </span>
                <span className="text-[10px] text-slate-500">~{item.estimated_questions_to_mastery} Qs</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
