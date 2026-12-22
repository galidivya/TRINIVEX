import { useState } from 'react'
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
          {effectiveRoute === 'assessment' && (
            <AdaptiveAssessment
              initialSubjectId={assessmentOpts.subjectId}
              initialConceptId={assessmentOpts.conceptId}
              onNavigate={handleNavigate}
            />
          )}
          {effectiveRoute === 'stark' && <StarkDashboard />}
          {effectiveRoute === 'loki' && <LokiDashboard onNavigate={handleNavigate} />}
          {effectiveRoute === 'strange' && <StrangeDashboard onNavigate={handleNavigate} />}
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
