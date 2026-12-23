import React, { useState } from 'react'
import { Brain, Radar, Sparkles, ArrowRight, ShieldCheck, GraduationCap, UserCheck, AlertCircle } from 'lucide-react'
import { BrandLogo } from '../components/UiPrimitives'
import { useAuth } from '../context/AuthContext'

export function AuthPage({ onSuccess }: { onSuccess: () => void }) {
  const { login, register, demoLogin } = useAuth()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [role, setRole] = useState<'student' | 'teacher'>('student')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [gradeLevel, setGradeLevel] = useState('B.Tech Year 2')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (mode === 'login') {
        await login(email, password)
      } else {
        await register({ name, email, password, role, grade_level: gradeLevel })
      }
      onSuccess()
    } catch (err: any) {
      setError(err.message || 'Authentication failed.')
    } finally {
      setBusy(false)
    }
  }

  const handleDemo = async (demoRole: 'student' | 'teacher') => {
    setError('')
    setBusy(true)
    try {
      await demoLogin(demoRole)
      onSuccess()
    } catch (err: any) {
      setError(err.message || 'Demo login failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="relative min-h-screen overflow-hidden holo-grid px-4 py-8 flex items-center justify-center">
      {/* Subtle Ambient Halos */}
      <div className="pointer-events-none absolute -top-24 left-1/4 h-96 w-96 rounded-full bg-sky-500/15 blur-[110px]" />
      <div className="pointer-events-none absolute bottom-0 right-1/4 h-96 w-96 rounded-full bg-purple-600/15 blur-[120px]" />
      <div className="pointer-events-none absolute top-1/2 left-1/2 h-80 w-80 -translate-x-1/2 -translate-y-1/2 rounded-full bg-amber-500/8 blur-[120px]" />

      <div className="relative z-10 grid w-full max-w-6xl grid-cols-1 gap-8 lg:grid-cols-12 lg:items-center">
        {/* Left Hero Column */}
        <div className="space-y-7 lg:col-span-7">
          <BrandLogo />
          <div className="space-y-4">
            <div className="inline-flex items-center gap-2 rounded-full border border-sky-400/30 bg-sky-500/10 px-3.5 py-1 font-mono-tech text-[11px] uppercase tracking-[0.2em] text-sky-300">
              <Sparkles className="h-3.5 w-3.5" />
              GVP Infinity Hackathon · Adaptive AI EdTech
            </div>
            <h1 className="font-display text-4xl font-bold leading-tight tracking-tight text-white sm:text-5xl xl:text-6xl">
              Three Intelligences.
              <br />
              <span className="text-sky-400">One Learning Revolution.</span>
            </h1>
            <p className="max-w-xl text-base leading-relaxed text-slate-300">
              TRINIVEX fuses Bayesian Knowledge Tracing, distractor-level misconception
              fingerprinting, and entropy-based question selection into a single closed-loop
              diagnostic platform built for personalized mastery.
            </p>
          </div>

          {/* Three Engine Pillars */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="glass-panel-stark rounded-2xl p-4">
              <Brain className="h-5 w-5 text-sky-300" />
              <div className="mt-2.5 font-mono-tech text-xs font-semibold tracking-wider text-sky-300">ENGINE 01 · STARK</div>
              <div className="mt-1 text-xs leading-relaxed text-slate-300">
                Estimates concept mastery & predicts correctness with BKT.
              </div>
            </div>
            <div className="glass-panel-loki rounded-2xl p-4">
              <Radar className="h-5 w-5 text-purple-300" />
              <div className="mt-2.5 font-mono-tech text-xs font-semibold tracking-wider text-purple-300">ENGINE 02 · LOKI</div>
              <div className="mt-1 text-xs leading-relaxed text-slate-300">
                Uncovers conceptual misconceptions behind wrong distractors.
              </div>
            </div>
            <div className="glass-panel-strange rounded-2xl p-4">
              <Sparkles className="h-5 w-5 text-amber-300" />
              <div className="mt-2.5 font-mono-tech text-xs font-semibold tracking-wider text-amber-300">ENGINE 03 · STRANGE</div>
              <div className="mt-1 text-xs leading-relaxed text-slate-300">
                Selects the highest information-gain next best question.
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-6 pt-1 text-xs text-slate-400">
            <span className="flex items-center gap-1.5"><ShieldCheck className="h-4 w-4 text-emerald-400" /> 142 Diagnostic MCQs</span>
            <span className="flex items-center gap-1.5"><GraduationCap className="h-4 w-4 text-sky-400" /> 5 Subjects · 20 Concepts</span>
            <span className="flex items-center gap-1.5"><UserCheck className="h-4 w-4 text-purple-400" /> 40 Misconception Rules</span>
          </div>
        </div>

        {/* Right Auth Card */}
        <div className="lg:col-span-5">
          <div className="glass-panel rounded-3xl border border-slate-700/60 p-6 sm:p-8">
            <div className="mb-6 flex rounded-xl border border-slate-800 bg-slate-950/70 p-1">
              <button
                type="button"
                onClick={() => { setMode('login'); setError('') }}
                className={`flex-1 rounded-lg py-2 text-sm font-medium transition-all ${
                  mode === 'login' ? 'bg-sky-500/20 text-sky-200 border border-sky-400/30' : 'text-slate-400 hover:text-white'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => { setMode('register'); setError('') }}
                className={`flex-1 rounded-lg py-2 text-sm font-medium transition-all ${
                  mode === 'register' ? 'bg-sky-500/20 text-sky-200 border border-sky-400/30' : 'text-slate-400 hover:text-white'
                }`}
              >
                Create Account
              </button>
            </div>

            {error && (
              <div className="mb-4 flex items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200">
                <AlertCircle className="h-4 w-4 shrink-0" />
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === 'register' && (
                <>
                  <div>
                    <label className="mb-1.5 block text-xs font-medium text-slate-300">Full Name</label>
                    <input
                      required
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="e.g., Arjun Mehta"
                      className="w-full rounded-xl border border-slate-700/80 bg-slate-950/75 px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-sky-400/70 focus:outline-none"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-slate-300">Role</label>
                      <select
                        value={role}
                        onChange={(e) => setRole(e.target.value as 'student' | 'teacher')}
                        className="w-full rounded-xl border border-slate-700/80 bg-slate-950/75 px-3 py-2.5 text-sm text-white focus:border-sky-400/70 focus:outline-none"
                      >
                        <option value="student">Student</option>
                        <option value="teacher">Educator</option>
                        
                      </select>
                    </div>
                    <div>
                      <label className="mb-1.5 block text-xs font-medium text-slate-300">Program / Grade</label>
                      <input
                        value={gradeLevel}
                        onChange={(e) => setGradeLevel(e.target.value)}
                        className="w-full rounded-xl border border-slate-700/80 bg-slate-950/75 px-3 py-2.5 text-sm text-white focus:border-sky-400/70 focus:outline-none"
                      />
                    </div>
                  </div>

                </>
              )}

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">Email Address</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="aarav.demo@trinivex.ai"
                  className="w-full rounded-xl border border-slate-700/80 bg-slate-950/75 px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-sky-400/70 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">Password</label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-slate-700/80 bg-slate-950/75 px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-sky-400/70 focus:outline-none"
                />
              </div>

              <button
                type="submit"
                disabled={busy}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 via-blue-500 to-indigo-500 py-3 text-sm font-semibold text-white shadow-[0_0_24px_rgba(56,189,248,0.3)] transition-all hover:brightness-110 disabled:opacity-60"
              >
                {busy ? 'Authenticating...' : mode === 'login' ? 'Enter Command Center' : 'Initialize Neural Profile'}
                <ArrowRight className="h-4 w-4" />
              </button>
            </form>

            {/* Judge Demo Access */}
            <div className="mt-6 border-t border-slate-800/80 pt-5">
              <div className="mb-3 text-center font-mono-tech text-[10px] uppercase tracking-[0.2em] text-amber-300/90">
                Quick Demo Access · Hackathon Judges
              </div>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                <button
                  id="demo-student-btn"
                  type="button"
                  disabled={busy}
                  onClick={() => handleDemo('student')}
                  className="flex flex-col items-center rounded-xl border border-sky-400/35 bg-sky-500/10 px-3 py-2.5 text-center transition-all hover:bg-sky-500/20 disabled:opacity-60"
                >
                  <span className="text-xs font-semibold text-sky-200">Demo Student</span>
                  <span className="text-[10px] text-slate-400">Aarav Sharma</span>
                </button>
                <button
                  id="demo-teacher-btn"
                  type="button"
                  disabled={busy}
                  onClick={() => handleDemo('teacher')}
                  className="flex flex-col items-center rounded-xl border border-amber-400/35 bg-amber-500/10 px-3 py-2.5 text-center transition-all hover:bg-amber-500/20 disabled:opacity-60"
                >
                  <span className="text-xs font-semibold text-amber-200">Demo Educator</span>
                  <span className="text-[10px] text-slate-400">Dr. Kavya Rao</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

export function OnboardingModal({ onDone }: { onDone: () => void }) {
  const { user, completeOnboarding } = useAuth()
  const [grade, setGrade] = useState(user?.grade_level || 'B.Tech Year 2')
  const [goal, setGoal] = useState(user?.learning_goal || 'Master Core STEM Concepts')
  const [pref, setPref] = useState<string>(user?.preferred_difficulty || 'adaptive')
  const [busy, setBusy] = useState(false)

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    try {
      await completeOnboarding({ grade_level: grade, learning_goal: goal, preferred_difficulty: pref })
      onDone()
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-md">
      <div className="glass-panel w-full max-w-lg rounded-3xl border border-sky-400/30 p-7">
        <div className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-sky-300">
          Student Calibration · Onboarding
        </div>
        <h2 className="mt-2 font-display text-2xl font-bold text-white">
          Welcome, {user?.name}
        </h2>
        <p className="mt-1.5 text-sm text-slate-400">
          Personalize your starting profile so STARK and STRANGE can tune your diagnostic pathway.
        </p>

        <form onSubmit={handleSave} className="mt-6 space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Current Level / Year</label>
            <input
              value={grade}
              onChange={(e) => setGrade(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white focus:border-sky-400 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Primary Learning Goal</label>
            <input
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white focus:border-sky-400 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Diagnostic Pacing Preference</label>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {['adaptive', 'easy', 'medium', 'hard'].map((opt) => (
                <button
                  key={opt}
                  type="button"
                  onClick={() => setPref(opt)}
                  className={`rounded-xl border py-2 text-xs font-semibold capitalize transition-all ${
                    pref === opt
                      ? 'border-sky-400 bg-sky-500/20 text-sky-200'
                      : 'border-slate-700 bg-slate-900/60 text-slate-400 hover:text-white'
                  }`}
                >
                  {opt}
                </button>
              ))}
            </div>
          </div>
          <button
            type="submit"
            disabled={busy}
            className="mt-2 w-full rounded-xl bg-gradient-to-r from-sky-500 to-indigo-500 py-3 text-sm font-semibold text-white hover:brightness-110 disabled:opacity-60"
          >
            {busy ? 'Calibrating...' : 'Launch TRINIVEX Dashboard'}
          </button>
        </form>
      </div>
    </div>
  )
}
