import { useEffect, useState } from 'react'
import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts'
import { BarChart3 } from 'lucide-react'
import { api } from '../api'

const PIE_COLORS = ['#a855f7', '#38bdf8', '#f59e0b', '#34d399', '#ec4899', '#818cf8']

export function AnalyticsPage() {
  const [data, setData] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.analyticsOverview().then(setData).finally(() => setLoading(false))
  }, [])

  if (loading || !data) {
    return <div className="h-64 animate-pulse rounded-2xl border border-slate-800 bg-slate-900/60" />
  }

  return (
    <div className="space-y-6">
      <div>
        <div className="inline-flex items-center gap-2 font-mono-tech text-[11px] uppercase tracking-[0.2em] text-cyan-300">
          <BarChart3 className="h-3.5 w-3.5" /> {data.scope}
        </div>
        <h1 className="mt-1 font-display text-2xl font-bold text-white sm:text-3xl">
          Diagnostic Learning Analytics
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          All visualizations are computed live from SQLite response records and engine outputs.
        </p>
      </div>

      {/* Top Row: Progression + Correct vs Incorrect */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="glass-panel rounded-2xl p-5 xl:col-span-8">
          <h2 className="font-display text-base font-semibold text-white">Learning Improvement Over Time</h2>
          <p className="mb-4 text-xs text-slate-400">Estimated BKT mastery trend across sequential diagnostic records</p>
          <div className="h-72">
            {data.progression.length === 0 ? (
              <div className="flex h-full items-center justify-center rounded-xl border border-dashed border-slate-700/70 bg-slate-950/40 text-xs text-slate-400">
                Not Assessed yet — complete your first diagnostic question to chart learning progress.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.progression}>
                  <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 3" />
                  <XAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} unit="%" />
                  <Tooltip contentStyle={{ backgroundColor: '#070f24', border: '1px solid rgba(56,189,248,0.4)', borderRadius: 12, fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Line type="monotone" dataKey="overall_mastery" name="Mastery %" stroke="#38bdf8" strokeWidth={2.5} dot={{ r: 3 }} />
                  {data.progression?.[0]?.accuracy !== undefined && (
                    <Line type="monotone" dataKey="accuracy" name="Accuracy %" stroke="#f59e0b" strokeWidth={2} dot={{ r: 2.5 }} />
                  )}
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5 xl:col-span-4">
          <h2 className="font-display text-base font-semibold text-white">Correct vs Incorrect</h2>
          <p className="mb-4 text-xs text-slate-400">Cumulative diagnostic response split</p>
          <div className="h-72 flex flex-col items-center justify-center">
            <ResponsiveContainer width="100%" height="85%">
              <PieChart>
                <Pie
                  data={data.correct_vs_incorrect}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={56}
                  outerRadius={90}
                  paddingAngle={4}
                >
                  {data.correct_vs_incorrect.map((entry: any, i: number) => (
                    <Cell key={i} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ backgroundColor: '#070f24', border: '1px solid rgba(148,163,184,0.35)', borderRadius: 12, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Bottom Row: Subject Perf + Misconception Dist + Difficulty Breakdown */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="glass-panel rounded-2xl p-5 xl:col-span-5">
          <h2 className="font-display text-base font-semibold text-white">Subject-Wise Performance</h2>
          <p className="mb-4 text-xs text-slate-400">Comparing STARK Mastery vs Raw Accuracy</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.subject_performance}>
                <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="subject_name" tick={{ fill: '#cbd5e1', fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} unit="%" />
                <Tooltip contentStyle={{ backgroundColor: '#070f24', border: '1px solid rgba(56,189,248,0.4)', borderRadius: 12, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="mastery_pct" name="Mastery %" fill="#38bdf8" radius={[5, 5, 0, 0]} />
                <Bar dataKey="accuracy_pct" name="Accuracy %" fill="#a855f7" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5 xl:col-span-4">
          <h2 className="font-display text-base font-semibold text-white">Misconception Distribution</h2>
          <p className="mb-4 text-xs text-slate-400">By LOKI cognitive error category</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.misconception_distribution}
                  dataKey="count"
                  nameKey="category"
                  cx="50%"
                  cy="50%"
                  outerRadius={82}
                  paddingAngle={2}
                >
                  {data.misconception_distribution.map((_: any, i: number) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ backgroundColor: '#120a24', border: '1px solid rgba(168,85,247,0.4)', borderRadius: 12, fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5 xl:col-span-3">
          <h2 className="font-display text-base font-semibold text-white">By Difficulty Tier</h2>
          <p className="mb-4 text-xs text-slate-400">Correct vs Incorrect counts</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.difficulty_breakdown}>
                <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="difficulty" tick={{ fill: '#cbd5e1', fontSize: 11 }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ backgroundColor: '#070f24', border: '1px solid rgba(245,158,11,0.4)', borderRadius: 12, fontSize: 12 }} />
                <Bar dataKey="correct" name="Correct" stackId="a" fill="#34d399" radius={[0, 0, 0, 0]} />
                <Bar dataKey="incorrect" name="Incorrect" stackId="a" fill="#f59e0b" radius={[5, 5, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  )
}
