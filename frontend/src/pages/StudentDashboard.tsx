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
  Cell,
} from 'recharts'
import {
  Brain,
  Flame,
  Radar,
  Sparkles,
  Target,
  Award,
  ArrowRight,
  Clock,
  TrendingUp,
  AlertTriangle,
  Compass,
} from 'lucide-react'
import { api } from '../api'
import { IntelligenceCore } from '../components/IntelligenceCore'
import { MetricCard, MasteryBar, DifficultyBadge, LearningStateBadge } from '../components/UiPrimitives'
import type { PageRoute } from '../types'

interface Props {
  onNavigate: (route: PageRoute, opts?: { subjectId?: number; conceptId?: number }) => void
}

export function StudentDashboard({ onNavigate }: Props) {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let alive = true
    api
      .studentDashboard()
      .then((res) => {
        if (alive) setData(res)
      })
      .catch((err) => {
        if (alive) setError(err.message)
      })
      .finally(() => {
        if (alive) setLoading(false)
      })
    return () => {
      alive = false
    }
  }, [])

  if (loading) {
    return (
      <div className="space-y-5 animate-pulse">
        <div className="h-44 rounded-2xl bg-slate-900/70 border border-slate-800" />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[1, 2, 3, 4].map((i) => <div key={i} className="h-28 rounded-2xl bg-slate-900/70 border border-slate-800" />)}
        </div>
      </div>
    )
  }

  if (error || !data) {
    return <div className="glass-panel rounded-2xl p-6 text-rose-300">{error || 'Unable to load dashboard.'}</div>
  }

  const {
    summary,
    current_topic,
    remediation_concepts = [],
    subject_performance,
    concept_mastery,
    progression,
    detected_misconceptions,
    recommended_activities,
    recent_assessments,
    next_best_question,
    achievements,
    user,
  } = data
  const nextEig = next_best_question?.selected?.expected_information_gain ?? 0.2
  const isAssessed = summary.assessed_concepts_count > 0
  const stateCounts = summary.state_counts || {
    not_assessed: concept_mastery.length,
    learning: 0,
    remediation: 0,
    developing: 0,
    mastered: 0,
  }
  const chartSubjectData = subject_performance.map((s: any) => ({
    ...s,
    chart_mastery: s.mastery_pct,
  }))

  return (
    <div className="space-y-6">
      {/* Header row */}
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-sky-300/80">
            Command Center · {user.grade_level}
          </div>
          <h1 className="mt-1 font-display text-2xl font-bold text-white sm:text-3xl">
            Welcome back, {user.name.split(' ')[0]}
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Goal: {user.learning_goal} — {summary.assessed_concepts_count} of {summary.total_concepts_count} concepts assessed.
          </p>
        </div>
        <button
          id="start-adaptive-cta"
          onClick={() => onNavigate('assessment')}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 via-blue-500 to-indigo-500 px-5 py-3 text-sm font-semibold text-white shadow-[0_0_24px_rgba(56,189,248,0.28)] transition-all hover:brightness-110"
        >
          <Target className="h-4 w-4" />
          Launch Adaptive Diagnostic
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {/* Active Remediation Alert Banner */}
      {remediation_concepts.length > 0 && (
        <div className="rounded-2xl border border-purple-400/50 bg-purple-950/35 p-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <AlertTriangle className="h-5 w-5 text-purple-300 shrink-0 mt-0.5" />
            <div>
              <div className="font-mono-tech text-[11px] font-semibold uppercase tracking-wider text-purple-200">
                Remediation Active ({remediation_concepts.length} Concept{remediation_concepts.length === 1 ? '' : 's'})
              </div>
              <p className="mt-0.5 text-xs text-slate-200">
                Currently remediating{' '}
                <strong className="text-white">{remediation_concepts.map((r: any) => r.concept_name).join(', ')}</strong>.
                Review foundational guidance and complete easier practice to restore progression. Unrelated mastered concepts remain unaffected.
              </p>
            </div>
          </div>
          <button
            onClick={() => onNavigate('assessment', { conceptId: remediation_concepts[0].concept_id })}
            className="shrink-0 inline-flex items-center gap-1.5 rounded-xl border border-purple-300/40 bg-purple-500/25 px-4 py-2 text-xs font-semibold text-purple-100 hover:bg-purple-500/35"
          >
            Resume Remediation <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Signature Intelligence Core */}
      <IntelligenceCore
        activeStage="complete"
        masteryPct={summary.overall_mastery_pct}
        activeMisconceptions={summary.active_misconceptions}
        nextEig={nextEig}
        statusMessage={
          current_topic
            ? `${current_topic.remediation_active ? 'Remediation active' : 'Current topic'}: ${current_topic.concept_name} (${current_topic.current_difficulty})`
            : 'Three engines synchronized for your next session'
        }
      />

      {/* Current Topic, Difficulty & Learning State Overview Strip */}
      <div className="glass-panel rounded-2xl p-4 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-3">
          <Compass className="h-4 w-4 text-sky-300 shrink-0" />
          <span className="text-xs text-slate-400">Current Focus:</span>
          {current_topic ? (
            <>
              <span className="text-sm font-semibold text-white">{current_topic.concept_name}</span>
              <DifficultyBadge difficulty={current_topic.current_difficulty} />
              <LearningStateBadge state={current_topic.learning_state} />
              {current_topic.remediation_active && (
                <span className="font-mono-tech text-[11px] text-purple-200">
                  ({current_topic.remediation_progress}/2 to exit)
                </span>
              )}
            </>
          ) : (
            <span className="text-xs text-slate-300">No topic started yet</span>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2 text-[11px] font-mono-tech">
          <span className="rounded-lg border border-emerald-400/30 bg-emerald-500/10 px-2.5 py-1 text-emerald-300">
            Mastered: {stateCounts.mastered || 0}
          </span>
          <span className="rounded-lg border border-amber-400/30 bg-amber-500/10 px-2.5 py-1 text-amber-300">
            Developing: {stateCounts.developing || 0}
          </span>
          <span className="rounded-lg border border-sky-400/30 bg-sky-500/10 px-2.5 py-1 text-sky-300">
            Learning: {stateCounts.learning || 0}
          </span>
          <span className="rounded-lg border border-purple-400/35 bg-purple-500/15 px-2.5 py-1 text-purple-200">
            Remediation: {stateCounts.remediation || 0}
          </span>
          <span className="rounded-lg border border-slate-600/50 bg-slate-800/60 px-2.5 py-1 text-slate-300">
            Not Assessed: {stateCounts.not_assessed || 0}
          </span>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Overall Mastery (STARK)"
          value={isAssessed && summary.overall_mastery_pct !== null ? `${summary.overall_mastery_pct}%` : 'Not Assessed'}
          subtext={
            isAssessed && summary.predicted_readiness_pct !== null
              ? `${summary.assessed_concepts_count}/${summary.total_concepts_count} concepts assessed · Readiness ${summary.predicted_readiness_pct}%`
              : `0/${summary.total_concepts_count} concepts assessed yet`
          }
          accent="blue"
          icon={Brain}
        />
        <MetricCard
          label="Active Misconceptions (LOKI)"
          value={summary.active_misconceptions}
          subtext={`${summary.remediation_count || 0} concept${(summary.remediation_count || 0) === 1 ? '' : 's'} in remediation`}
          accent="violet"
          icon={Radar}
        />
        <MetricCard
          label="Diagnostic Accuracy"
          value={summary.accuracy_pct !== null ? `${summary.accuracy_pct}%` : '—'}
          subtext={
            summary.total_answered > 0
              ? `${summary.total_correct} / ${summary.total_answered} responses correct`
              : 'No assessment responses submitted yet'
          }
          accent="gold"
          icon={Sparkles}
        />
        <MetricCard
          label="Learning Streak"
          value={`${summary.streak_days} days`}
          subtext={`${summary.xp_points} XP earned across diagnostics`}
          accent="emerald"
          icon={Flame}
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="glass-panel rounded-2xl p-5 xl:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="font-display text-base font-semibold text-white">Mastery Progression Over Time</h2>
              <p className="text-xs text-slate-400">Demonstrated BKT mastery across assessed concepts only</p>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full border border-sky-400/25 bg-sky-500/10 px-2.5 py-0.5 text-[11px] font-mono-tech text-sky-300">
              <TrendingUp className="h-3 w-3" /> BKT Trajectory
            </span>
          </div>
          <div className="h-64">
            {progression.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center rounded-xl border border-dashed border-slate-700/70 bg-slate-950/40 px-6 text-center">
                <Brain className="h-8 w-8 text-slate-500 mb-2" />
                <div className="text-sm font-medium text-slate-200">Not Assessed Yet</div>
                <p className="mt-1 text-xs text-slate-400">
                  No baseline percentage is assumed. Answer your first adaptive question to start tracking demonstrated mastery.
                </p>
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={progression}>
                  <defs>
                    <linearGradient id="masteryGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.42} />
                      <stop offset="95%" stopColor="#38bdf8" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 3" />
                  <XAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} unit="%" />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#070f24', border: '1px solid rgba(56,189,248,0.35)', borderRadius: 12, fontSize: 12 }}
                    labelStyle={{ color: '#e2e8f0' }}
                  />
                  <Area type="monotone" dataKey="overall_mastery" name="Mastery %" stroke="#38bdf8" strokeWidth={2.5} fill="url(#masteryGrad)" />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5 xl:col-span-5">
          <div className="mb-4">
            <h2 className="font-display text-base font-semibold text-white">Subject-Wise Mastery</h2>
            <p className="text-xs text-slate-400">Unassessed subjects remain blank until practiced</p>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartSubjectData} layout="vertical" margin={{ left: 10, right: 16 }}>
                <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} unit="%" />
                <YAxis type="category" dataKey="subject_code" tick={{ fill: '#e2e8f0', fontSize: 11 }} axisLine={false} tickLine={false} width={48} />
                <Tooltip
                  formatter={(value: any, _name: any, props: any) =>
                    props?.payload?.is_assessed ? [`${value}%`, 'Mastery'] : ['Not Assessed', 'Status']
                  }
                  contentStyle={{ backgroundColor: '#070f24', border: '1px solid rgba(168,85,247,0.35)', borderRadius: 12, fontSize: 12 }}
                />
                <Bar dataKey="chart_mastery" name="Mastery %" radius={[0, 8, 8, 0]} barSize={22}>
                  {chartSubjectData.map((entry: any) => (
                    <Cell key={entry.subject_id} fill={entry.is_assessed ? (entry.accent_color || '#38bdf8') : '#334155'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3 flex flex-wrap gap-2" aria-label="Choose a subject to learn">
            {chartSubjectData.map((s: any) => (
              <button key={s.subject_id} onClick={() => onNavigate('assessment', { subjectId: s.subject_id })}
                className="rounded-lg border border-slate-700 bg-slate-950/60 px-2.5 py-1.5 text-xs text-sky-200 hover:border-sky-400"
                aria-label={`Choose ${s.subject_name} topics`}>
                {s.subject_name} <span className="text-slate-400">· {s.assessed_count}/{s.concept_count} assessed</span>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Recommendations + Detected Misconceptions */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        {/* STRANGE Recommended Next Activities */}
        <div className="glass-panel-strange rounded-2xl p-5 xl:col-span-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <div className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-amber-300">STRANGE Pathway</div>
              <h2 className="font-display text-base font-semibold text-white">Recommended Next Activities</h2>
            </div>
            <button onClick={() => onNavigate('strange')} className="text-xs font-medium text-amber-300 hover:underline">
              Full Roadmap →
            </button>
          </div>
          <div className="space-y-3">
            {recommended_activities.slice(0, 4).map((item: any) => (
              <div key={item.concept_id} className="rounded-xl border border-amber-400/20 bg-slate-950/60 p-3.5 transition-colors hover:border-amber-400/45">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-semibold text-white">{item.concept_name}</span>
                      <LearningStateBadge state={item.learning_state || (item.is_assessed ? 'learning' : 'not_assessed')} />
                    </div>
                    <div className="mt-0.5 text-[11px] text-slate-400">{item.subject_name} · {item.recommended_action}</div>
                  </div>
                  <DifficultyBadge difficulty={item.recommended_difficulty} />
                </div>
                <div className="mt-2.5 flex items-center justify-between gap-3">
                  <div className="flex-1">
                    {item.is_assessed && item.mastery_prob !== null ? (
                      <MasteryBar value={item.mastery_prob * 100} color={item.remediation_active ? '#a855f7' : '#f59e0b'} />
                    ) : (
                      <div className="h-2 w-full rounded-full bg-slate-800/70" />
                    )}
                  </div>
                  <span className="font-mono-tech text-[11px] text-amber-200 whitespace-nowrap">
                    {item.is_assessed && item.mastery_prob !== null ? `${(item.mastery_prob * 100).toFixed(0)}%` : 'Not Assessed'}
                  </span>
                  <button
                    onClick={() => onNavigate('assessment', { conceptId: item.concept_id })}
                    className="rounded-lg border border-amber-400/35 bg-amber-500/12 px-2.5 py-1 text-[11px] font-medium text-amber-200 hover:bg-amber-500/22"
                  >
                    {item.remediation_active ? 'Remediate' : 'Practice'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* LOKI Detected Misconceptions */}
        <div className="glass-panel-loki rounded-2xl p-5 xl:col-span-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <div className="font-mono-tech text-[10px] uppercase tracking-[0.18em] text-purple-300">LOKI Fingerprint</div>
              <h2 className="font-display text-base font-semibold text-white">Detected Misconceptions</h2>
            </div>
            <button onClick={() => onNavigate('loki')} className="text-xs font-medium text-purple-300 hover:underline">
              Inspect All →
            </button>
          </div>
          {detected_misconceptions.length === 0 ? (
            <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-6 text-center text-sm text-slate-400">
              No active misconceptions detected yet. Start an adaptive diagnostic to scan your patterns.
            </div>
          ) : (
            <div className="space-y-3">
              {detected_misconceptions.map((m: any) => (
                <div key={m.id} className="rounded-xl border border-purple-400/20 bg-slate-950/60 p-3.5">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-sm font-semibold text-white">{m.title}</div>
                      <div className="text-[11px] text-purple-300">{m.concept_name} · {m.category}</div>
                    </div>
                    <span className="shrink-0 rounded-full border border-purple-400/35 bg-purple-500/15 px-2.5 py-0.5 font-mono-tech text-[10px] text-purple-200">
                      {m.occurrences}× hit
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-400">{m.corrective_tip}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Concept Mastery Matrix — ALL 20 Concepts */}
      <div className="glass-panel rounded-2xl p-5">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="font-display text-base font-semibold text-white">
              Concept-Wise Mastery Profile ({concept_mastery.length} Concepts)
            </h2>
            <p className="text-xs text-slate-400">
              Each concept tracks demonstrated mastery, learning state, difficulty, and remediation independently. Click any concept to practice.
            </p>
          </div>
          <button onClick={() => onNavigate('stark')} className="text-xs font-medium text-sky-300 hover:underline">
            STARK Details →
          </button>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {concept_mastery.map((c: any) => {
            const assessed = c.is_assessed && c.demonstrated_mastery_pct !== null
            return (
              <button
                key={c.concept_id}
                onClick={() => onNavigate('assessment', { conceptId: c.concept_id })}
                className={`rounded-xl border p-3 text-left transition-all hover:border-sky-400/50 ${
                  c.remediation_active
                    ? 'border-purple-400/45 bg-purple-950/25'
                    : 'border-slate-800/80 bg-slate-950/55'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-xs font-semibold text-slate-100">{c.concept_name}</span>
                  <span className={`font-mono-tech text-[11px] shrink-0 ${assessed ? 'text-sky-300' : 'text-slate-400'}`}>
                    {assessed ? `${Math.round(c.demonstrated_mastery_pct)}%` : '—'}
                  </span>
                </div>
                <div className="mt-1.5 flex flex-wrap items-center justify-between gap-1.5">
                  <LearningStateBadge state={c.learning_state || (assessed ? 'learning' : 'not_assessed')} />
                  <DifficultyBadge difficulty={c.current_difficulty || 'easy'} />
                </div>
                <div className="mt-1 text-[10px] text-slate-500">
                  {c.subject_name} · {c.attempts_count} attempt{c.attempts_count === 1 ? '' : 's'}
                  {c.remediation_active && <div className="mt-1 text-purple-200">{c.remediation_reviewed ? 'Review confirmed' : 'Review required'} · {c.remediation_progress}/2 correct</div>}
                </div>
                <div className="mt-2">
                  {assessed ? (
                    <MasteryBar
                      value={c.demonstrated_mastery_pct}
                      color={c.remediation_active ? '#a855f7' : c.learning_state === 'mastered' ? '#34d399' : c.accent_color}
                    />
                  ) : (
                    <div className="h-2 w-full rounded-full bg-slate-800/60" />
                  )}
                </div>
              </button>
            )
          })}
        </div>
      </div>

      {/* Recent Assessments + Achievements */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="glass-panel rounded-2xl p-5 xl:col-span-7">
          <div className="mb-4 flex items-center gap-2">
            <Clock className="h-4 w-4 text-sky-300" />
            <h2 className="font-display text-base font-semibold text-white">Recent Adaptive Assessments</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="pb-2.5 font-medium">Session</th>
                  <th className="pb-2.5 font-medium">Scope</th>
                  <th className="pb-2.5 font-medium">Score</th>
                  <th className="pb-2.5 font-medium">Avg EIG</th>
                  <th className="pb-2.5 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {recent_assessments.map((a: any) => (
                  <tr key={a.id} className="hover:bg-slate-800/30">
                    <td className="py-2.5 font-mono-tech text-slate-300">#{a.id}</td>
                    <td className="py-2.5 text-slate-200">{a.subject_name || 'All Subjects'}</td>
                    <td className="py-2.5 font-medium text-white">{a.correct_count}/{a.answered_count}</td>
                    <td className="py-2.5 font-mono-tech text-amber-300">{Number(a.avg_information_gain || 0).toFixed(3)}</td>
                    <td className="py-2.5">
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-medium uppercase ${
                        a.status === 'completed' ? 'bg-emerald-500/15 text-emerald-300' : 'bg-sky-500/15 text-sky-300'
                      }`}>
                        {a.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5 xl:col-span-5">
          <div className="mb-4 flex items-center gap-2">
            <Award className="h-4 w-4 text-amber-300" />
            <h2 className="font-display text-base font-semibold text-white">Achievements & Milestones</h2>
          </div>
          <div className="space-y-2.5">
            {achievements.map((b: any) => (
              <div key={b.badge_code} className="flex items-start gap-3 rounded-xl border border-slate-800/80 bg-slate-950/60 p-3">
                <div className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border ${
                  b.accent === 'gold'
                    ? 'border-amber-400/40 bg-amber-500/15 text-amber-300'
                    : b.accent === 'violet'
                    ? 'border-purple-400/40 bg-purple-500/15 text-purple-300'
                    : 'border-sky-400/40 bg-sky-500/15 text-sky-300'
                }`}>
                  <Award className="h-4 w-4" />
                </div>
                <div>
                  <div className="text-xs font-semibold text-white">{b.title}</div>
                  <div className="text-[11px] text-slate-400">{b.description}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
