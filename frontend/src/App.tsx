import { useEffect, useState } from 'react'
import { api } from './api'
import { Menu } from 'lucide-react'
import { AuthProvider, useAuth } from './context/AuthContext'
import { Sidebar } from './components/Sidebar'
import { BrandLogo } from './components/UiPrimitives'
import { AuthPage, OnboardingModal } from './pages/AuthPage'
import { StudentDashboard } from './pages/StudentDashboard'
import { AdaptiveAssessment } from './pages/AdaptiveAssessment'
import { StarkDashboard } from './pages/StarkDashboard'
import { LokiDashboard } from './pages/LokiDashboard'
import { StrangeDashboard } from './pages/StrangeDashboard'
import { TeacherDashboard } from './pages/TeacherDashboard'
import { AnalyticsPage } from './pages/AnalyticsPage'
import type { PageRoute } from './types'

function Shell() {
  const { user, loading, logout } = useAuth()
  const [route, setRoute] = useState<PageRoute>(() => sessionStorage.getItem('trinivex_route') === 'assessment' ? 'assessment' : 'dashboard')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [roster, setRoster] = useState<{id: number;name: string}[]>([])
  const [selectedStudent, setSelectedStudent] = useState<number | undefined>(undefined)
  const [rosterError, setRosterError] = useState('')
  const [rosterLoading, setRosterLoading] = useState(false)

  useEffect(() => {
    let active = true
    setRoster([]); setSelectedStudent(undefined); setRosterError('')
    if (user?.role !== 'teacher') { setRosterLoading(false); return }
    setRosterLoading(true)
    api.teacherOverview().then(data => {
      if (!active) return
      const students = data.students || []
      setRoster(students)
      setSelectedStudent(students[0]?.id)
    }).catch(err => { if(active) setRosterError(err.message) })
      .finally(() => { if(active) setRosterLoading(false) })
    return () => { active = false }
  }, [user?.id, user?.role])
  const [assessmentOpts, setAssessmentOpts] = useState<{ subjectId?: number | null; conceptId?: number | null }>({})

  const handleNavigate = (nextRoute: PageRoute, opts?: { subjectId?: number; conceptId?: number }) => {
    if (nextRoute === 'assessment') {
      setAssessmentOpts({ subjectId: opts?.subjectId ?? null, conceptId: opts?.conceptId ?? null })
    }
    sessionStorage.setItem('trinivex_route', nextRoute)
    setRoute(nextRoute)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  if (loading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-[#030712]">
        <BrandLogo />
        <div className="font-mono-tech text-xs uppercase tracking-[0.22em] text-sky-300 animate-pulse">
          Initializing Intelligence Core...
        </div>
      </div>
    )
  }

  if (!user) {
    return <AuthPage onSuccess={() => { sessionStorage.removeItem('trinivex_route'); setRoute('dashboard') }} />
  }

  const effectiveRoute: PageRoute =
    user.role === 'teacher' && route === 'dashboard' ? 'teacher' : route

  return (
    <div className="min-h-screen text-slate-100">
      <Sidebar
        route={effectiveRoute}
        onNavigate={handleNavigate}
        user={user}
        onLogout={async () => { await logout(); sessionStorage.removeItem('trinivex_route'); setRoute('dashboard') }}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      {/* Mobile Topbar */}
      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-800/80 bg-[#040918]/90 px-4 py-3 backdrop-blur-xl lg:hidden">
        <button
          onClick={() => setMobileOpen(true)}
          className="rounded-lg border border-slate-800 p-2 text-slate-300 hover:bg-slate-800"
          aria-label="Open menu"
        >
          <Menu className="h-5 w-5" />
        </button>
        <BrandLogo compact />
        <div className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-sky-500 via-purple-500 to-amber-500 font-display text-xs font-bold text-slate-950">
          {user.avatar_initials}
        </div>
      </header>

      <main className="lg:pl-68">
        <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {effectiveRoute === 'dashboard' && <StudentDashboard onNavigate={handleNavigate} />}
          {user.role === 'teacher' && effectiveRoute === 'assessment' && <p className="glass-panel mb-5 rounded-xl p-3 text-sm text-amber-200">Educator practice: this assessment belongs to your account and does not change your students’ records.</p>}
          {effectiveRoute === 'assessment' && (
            <AdaptiveAssessment
              initialSubjectId={assessmentOpts.subjectId}
              initialConceptId={assessmentOpts.conceptId}
              onNavigate={handleNavigate}
            />
          )}
          {user.role === 'teacher' && ['stark','loki','strange'].includes(effectiveRoute) && (
            <div className="glass-panel mb-5 rounded-2xl p-4">
              <label className="block mb-2 text-sm font-semibold text-amber-200">View authorized learner intelligence</label>
              <select disabled={rosterLoading} value={selectedStudent ?? ''} onChange={e => setSelectedStudent(e.target.value ? Number(e.target.value) : undefined)} className="w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-slate-100">
                <option value="">My educator practice (account-specific)</option>
                {roster.map(student => <option key={student.id} value={student.id}>{student.name}</option>)}
              </select>
              <p className="mt-2 text-xs text-slate-400">{rosterLoading ? 'Loading assigned roster...' : selectedStudent !== undefined ? 'Read-only student insights. Student progress cannot be changed here.' : 'Your own practice state is separate from student records.'}</p>
              {rosterError && <p role="alert" className="mt-1 text-xs text-rose-300">{rosterError}</p>}
            </div>
          )}
          {effectiveRoute === 'stark' && <StarkDashboard key={selectedStudent ?? 'own'} studentId={user.role === 'teacher' ? selectedStudent : undefined} />}
          {effectiveRoute === 'loki' && <LokiDashboard key={selectedStudent ?? 'own'} studentId={user.role === 'teacher' ? selectedStudent : undefined} onNavigate={handleNavigate} />}
          {effectiveRoute === 'strange' && <StrangeDashboard key={selectedStudent ?? 'own'} studentId={user.role === 'teacher' ? selectedStudent : undefined} onNavigate={handleNavigate} />}
          {effectiveRoute === 'teacher' && <TeacherDashboard />}
          {effectiveRoute === 'analytics' && <AnalyticsPage />}
        </div>
      </main>

      {user.role === 'student' && !user.onboarded && (
        <OnboardingModal onDone={() => setRoute('dashboard')} />
      )}
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <Shell />
    </AuthProvider>
  )
}
