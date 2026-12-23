import { useEffect, useState } from 'react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Cell,
} from 'recharts'
import { Users, AlertTriangle, Brain, CheckCircle2, Sparkles } from 'lucide-react'
import { api } from '../api'
import { MetricCard, MasteryBar } from '../components/UiPrimitives'

export function TeacherDashboard() {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .teacherOverview()
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  if (loading) {
    return <div className="h-64 animate-pulse rounded-2xl border border-slate-800 bg-slate-900/60" />
  }
  if (error || !data) {
    return <div className="glass-panel rounded-2xl p-6 text-rose-300">{error || 'Unable to load educator overview.'}</div>
  }

  const { summary, students, at_risk_students, concept_understanding, subject_overview, frequent_misconceptions } = data

  return (
    <div className="space-y-6">
      <div>
        <div className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-amber-300">
          Educator Intelligence Hub
        </div>
        <h1 className="mt-1 font-display text-2xl font-bold text-white sm:text-3xl">
          Class Mastery & Intervention Overview
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Authorized roster: {summary.total_students} learners and {summary.total_responses} logged diagnostic responses.
        </p>
      </div>

      {students.length === 0 && <div className="glass-panel rounded-2xl p-4 text-sm text-amber-200">No learners have been assigned to your educator account yet. Ask your administrator to assign existing students. Educator Practice and your own engine views are still available.</div>}

      {/* KPIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Active Students" value={summary.total_students} subtext="Authorized roster only" accent="blue" icon={Users} />
        <MetricCard
          label="Class Avg Mastery"
          value={summary.class_avg_mastery_pct !== null ? `${summary.class_avg_mastery_pct}%` : 'Not Assessed'}
          subtext="STARK mean across assessed learners"
          accent="emerald"
          icon={Brain}
        />
        <MetricCard
          label="Class Accuracy"
          value={summary.class_avg_accuracy_pct !== null ? `${summary.class_avg_accuracy_pct}%` : '—'}
          subtext={`${summary.total_responses} total responses`}
          accent="gold"
          icon={CheckCircle2}
        />
        <MetricCard label="Need Extra Support" value={summary.at_risk_count} subtext="Flagged for targeted intervention" accent="violet" icon={AlertTriangle} />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="glass-panel rounded-2xl p-5 xl:col-span-5">
          <h2 className="font-display text-base font-semibold text-white">Subject-Wise Class Mastery</h2>
          <p className="mb-4 text-xs text-slate-400">Average BKT mastery across the cohort</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={subject_overview}>
                <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 3" vertical={false} />
                <XAxis
                  dataKey="subject_name"
                  interval={0}
                  tickFormatter={(v: string) => (v === 'Computer Science' ? 'CS' : v === 'Mathematics' ? 'Math' : v)}
                  tick={{ fill: '#cbd5e1', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} unit="%" />
                <Tooltip contentStyle={{ backgroundColor: '#070f24', border: '1px solid rgba(56,189,248,0.4)', borderRadius: 12, fontSize: 12 }} />
                <Bar dataKey="mastery_pct" name="Avg Mastery %" radius={[8, 8, 0, 0]} barSize={32}>
                  {subject_overview.map((s: any, idx: number) => (
                    <Cell key={idx} fill={s.accent_color || '#38bdf8'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5 xl:col-span-7">
          <h2 className="font-display text-base font-semibold text-white">Lowest Concept Mastery Across Class</h2>
          <p className="mb-4 text-xs text-slate-400">Priority concepts recommended for whole-class review</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={concept_understanding.slice(0, 8)} layout="vertical" margin={{ left: 12, right: 16 }}>
                <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} unit="%" />
                <YAxis type="category" dataKey="concept_name" tick={{ fill: '#e2e8f0', fontSize: 10 }} axisLine={false} tickLine={false} width={145} />
                <Tooltip contentStyle={{ backgroundColor: '#070f24', border: '1px solid rgba(245,158,11,0.4)', borderRadius: 12, fontSize: 12 }} />
                <Bar dataKey="avg_mastery_pct" name="Class Mastery %" fill="#f59e0b" radius={[0, 6, 6, 0]} barSize={16} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* At-risk students + Frequent misconceptions */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="glass-panel-strange rounded-2xl p-5 xl:col-span-6">
          <div className="mb-4 flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-300" />
            <h2 className="font-display text-base font-semibold text-white">Students Requiring Additional Support</h2>
          </div>
          <div className="space-y-3">
            {at_risk_students.map((st: any) => (
              <div key={st.id} className="rounded-xl border border-amber-400/25 bg-slate-950/65 p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <div className="text-sm font-semibold text-white">{st.name}</div>
                    <div className="text-[11px] text-slate-400">Weakest: {st.weakest_concept} ({st.weakest_mastery_pct}%) · {st.active_misconceptions} active misconceptions</div>
                  </div>
                  <span className="font-mono-tech text-xs font-bold text-rose-300">{st.overall_mastery_pct}%</span>
                </div>
                <div className="mt-2 flex items-center gap-1.5 text-xs text-amber-200/90">
                  <Sparkles className="h-3.5 w-3.5 shrink-0" />
                  <span>{st.intervention}</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="glass-panel-loki rounded-2xl p-5 xl:col-span-6">
          <h2 className="mb-4 font-display text-base font-semibold text-white">Frequently Occurring Class Misconceptions</h2>
          <div className="space-y-3">
            {frequent_misconceptions.slice(0, 5).map((m: any, idx: number) => (
              <div key={idx} className="rounded-xl border border-purple-400/25 bg-slate-950/65 p-3.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-sm font-semibold text-white">{m.title}</div>
                    <div className="text-[11px] text-purple-300">{m.concept_name} · {m.category}</div>
                  </div>
                  <span className="shrink-0 rounded-full border border-purple-400/35 bg-purple-500/15 px-2.5 py-0.5 font-mono-tech text-[10px] text-purple-200">
                    {m.total_occurrences}× · {m.affected_students} students
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-slate-400">{m.corrective_tip}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Full Student Roster */}
      <div className="glass-panel rounded-2xl p-5 overflow-x-auto">
        <h2 className="mb-4 font-display text-base font-semibold text-white">Cohort Performance Roster ({students.length} Students)</h2>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-slate-400">
              <th className="pb-2.5 pr-4 font-medium">Student</th>
              <th className="pb-2.5 pr-4 font-medium">Program</th>
              <th className="pb-2.5 pr-4 font-medium w-40">Mastery</th>
              <th className="pb-2.5 pr-4 font-medium">Accuracy</th>
              <th className="pb-2.5 pr-4 font-medium">Misc.</th>
              <th className="pb-2.5 pr-4 font-medium">Weakest Concept</th>
              <th className="pb-2.5 font-medium">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {students.map((st: any) => (
              <tr key={st.id} className="hover:bg-slate-800/30">
                <td className="py-3 pr-4">
                  <div className="flex items-center gap-2.5">
                    <span className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-800 font-display text-[11px] font-bold text-sky-300">
                      {st.avatar_initials}
                    </span>
                    <span className="font-medium text-white">{st.name}</span>
                  </div>
                </td>
                <td className="py-3 pr-4 text-slate-400">{st.grade_level}</td>
                <td className="py-3 pr-4">
                  {st.overall_mastery_pct !== null ? (
                    <div className="flex items-center gap-2">
                      <div className="flex-1"><MasteryBar value={st.overall_mastery_pct} color={st.overall_mastery_pct >= 68 ? '#34d399' : st.overall_mastery_pct >= 50 ? '#f59e0b' : '#f43f5e'} /></div>
                      <span className="font-mono-tech text-slate-200 w-10 text-right">{st.overall_mastery_pct}%</span>
                    </div>
                  ) : (
                    <span className="text-[11px] italic text-slate-400">Not Assessed</span>
                  )}
                </td>
                <td className="py-3 pr-4 font-mono-tech text-sky-300">{st.accuracy_pct !== null ? `${st.accuracy_pct}%` : '—'}</td>
                <td className="py-3 pr-4 font-mono-tech text-purple-300">{st.active_misconceptions}</td>
                <td className="py-3 pr-4 text-slate-300">{st.weakest_concept}</td>
                <td className="py-3">
                  <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${
                    st.status === 'On Track'
                      ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-400/30'
                      : st.status === 'Support Needed'
                      ? 'bg-rose-500/15 text-rose-300 border border-rose-400/30'
                      : st.status === 'Not Assessed'
                      ? 'bg-slate-800/80 text-slate-300 border border-slate-600/50'
                      : 'bg-amber-500/15 text-amber-300 border border-amber-400/30'
                  }`}>
                    {st.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
