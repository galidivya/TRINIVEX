import { useEffect, useRef, useState } from 'react'
import {
  CheckCircle2,
  XCircle,
  Sparkles,
  Brain,
  Radar,
  ArrowRight,
  RotateCcw,
  Target,
  Award,
  BookOpen,
  AlertTriangle,
  Shuffle,
} from 'lucide-react'
import { api } from '../api'
import { IntelligenceCore } from '../components/IntelligenceCore'
import { ProcessingPipeline } from '../components/ProcessingOverlay'
import { DifficultyBadge, EngineBadge, LearningStateBadge } from '../components/UiPrimitives'
import { useAuth } from '../context/AuthContext'
import type {
  AssessmentMeta,
  AssessmentQuestion,
  ConceptMastery,
  EngineTrace,
  LearningSubjectProgress,
  PageRoute,
  RemediationMaterial,
  StrangeTrace,
  Subject,
} from '../types'

interface Props {
  initialSubjectId?: number | null
  initialConceptId?: number | null
  onNavigate: (route: PageRoute) => void
}

export function AdaptiveAssessment({ initialSubjectId = null, initialConceptId = null, onNavigate }: Props) {
  const { refreshUser, user } = useAuth()
  const [subjects, setSubjects] = useState<Subject[]>([])
  const [concepts, setConcepts] = useState<ConceptMastery[]>([])
  const [selectedSubject, setSelectedSubject] = useState<number | 'all'>(initialSubjectId || 'all')
  const [selectedTopic, setSelectedTopic] = useState<number | null>(initialConceptId)
  const [subjectProgress, setSubjectProgress] = useState<LearningSubjectProgress[]>([])
  const [catalogLoaded, setCatalogLoaded] = useState(false)
  const [targetCount, setTargetCount] = useState(6)

  const [phase, setPhase] = useState<'setup' | 'remediation_intro' | 'active' | 'processing' | 'feedback' | 'summary'>('setup')
  const [assessment, setAssessment] = useState<AssessmentMeta | null>(null)
  const [question, setQuestion] = useState<AssessmentQuestion | null>(null)
  const [strangeReason, setStrangeReason] = useState<StrangeTrace | null>(null)

  const [selectedOption, setSelectedOption] = useState<'A' | 'B' | 'C' | 'D' | null>(null)
  const [evaluation, setEvaluation] = useState<any>(null)
  const [engineTrace, setEngineTrace] = useState<EngineTrace | null>(null)
  const [remediationMaterial, setRemediationMaterial] = useState<RemediationMaterial | null>(null)
  const [nextRemediationMaterial, setNextRemediationMaterial] = useState<RemediationMaterial | null>(null)
  const [difficultyTransition, setDifficultyTransition] = useState<any>(null)
  const [topicTransition, setTopicTransition] = useState<any>(null)
  const [conceptState, setConceptState] = useState<any>(null)
  const [nextQuestion, setNextQuestion] = useState<AssessmentQuestion | null>(null)
  const [nextStrange, setNextStrange] = useState<StrangeTrace | null>(null)
  const [pipelineStage, setPipelineStage] = useState<'stark' | 'loki' | 'strange' | 'complete'>('stark')
  const [overallMasteryPct, setOverallMasteryPct] = useState<number | null>(null)
  const [newBadges, setNewBadges] = useState<any[]>([])
  const [summaryData, setSummaryData] = useState<any>(null)
  const [switchBanner, setSwitchBanner] = useState<string>('')
  const [error, setError] = useState('')
  const startTimeRef = useRef<number>(Date.now())
  const initialized = useRef(false)
  const requestBusy = useRef(false)
  const [busy, setBusy] = useState(false)

  const applyDelivery = (res: any) => {
    setAssessment(res.assessment)
    setSelectedSubject(res.assessment.subject_id ?? 'all')
    setSelectedTopic(res.assessment.explicit_concept_id ?? null)
    setTargetCount(res.assessment.target_questions)
    setQuestion(res.question)
    setStrangeReason(res.strange_decision)
    setSelectedOption(null)
    setEvaluation(null)
    setEngineTrace(null)
    setNextQuestion(null)
    setNextStrange(null)
    setNextRemediationMaterial(null)
    setDifficultyTransition(null)
    setTopicTransition(null)
    setConceptState(null)
    setRemediationMaterial(res.remediation_material || null)
    setPhase(res.remediation_material ? 'remediation_intro' : 'active')
    startTimeRef.current = Date.now()
  }

  const refreshCatalog = () => api.concepts().then(d => {
    setConcepts(d.concepts)
    setSubjectProgress(d.subject_progress)
    setCatalogLoaded(true)
  }).catch(err => { setError(err.message || 'Unable to load learning topics.') })

  const openLearningPlan = () => {
    setError('')
    setSwitchBanner('')
    refreshCatalog()
    setPhase('setup')
  }

  useEffect(() => {
    api.subjects().then((d) => setSubjects(d.subjects)).catch(err => setError(err.message))
    refreshCatalog()
    api.studentDashboard().then((d) => setOverallMasteryPct(d.summary.overall_mastery_pct)).catch(() => {})
  }, [])

  useEffect(() => {
    if (initialized.current) return
    initialized.current = true
    if (initialConceptId) startSession(initialSubjectId, initialConceptId)
    else {
      requestBusy.current=true; setBusy(true)
      api.activeAssessment().then(res => {
        if (res.assessment && res.question) {
          if (initialSubjectId) {
            setAssessment(res.assessment)
            setTargetCount(res.assessment.target_questions)
          } else applyDelivery(res)
        }
      }).catch(err => setError(err.message)).finally(() => { requestBusy.current=false; setBusy(false) })
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialConceptId, initialSubjectId])

  const startSession = async (subjId?: number | null, conceptId?: number | null) => {
    if (requestBusy.current) return
    requestBusy.current = true; setBusy(true)
    setError('')
    setSwitchBanner('')
    try {
      const payload = {
        subject_id: subjId !== undefined ? subjId : selectedSubject === 'all' ? null : selectedSubject,
        concept_id: conceptId !== undefined ? conceptId : selectedTopic,
        target_questions: targetCount,
        educator_practice: user?.role === 'teacher',
      }
      const res = await api.startAssessment(payload)
      applyDelivery(res)
      setNewBadges([])
      refreshCatalog()
    } catch (err: any) {
      setError(err.message || 'Could not start adaptive session.')
    } finally { requestBusy.current=false; setBusy(false) }
  }

  const handleSwitchConcept = async (newConceptId: number) => {
    if (!assessment || !newConceptId || newConceptId === question?.concept_id || requestBusy.current) return
    requestBusy.current = true; setBusy(true)
    setError('')
    try {
      const res = await api.switchConcept(assessment.id, newConceptId)
      const prevName = question?.concept_name || 'previous topic'
      applyDelivery(res)
      setSwitchBanner(
        `Switched from ${prevName} to ${res.question.concept_name} (${res.question.difficulty}). Previous mastery & difficulty records are preserved.`
      )
      refreshCatalog()
    } catch (err: any) {
      setError(err.message || 'Could not switch concept.')
    } finally { requestBusy.current=false; setBusy(false) }
  }

  const handleSubmitAnswer = async () => {
    if (!assessment || !question || !selectedOption || !assessment.delivery_token || requestBusy.current) return
    requestBusy.current = true; setBusy(true)
    setError('')
    setSwitchBanner('')
    setPhase('processing')
    setPipelineStage('stark')

    const elapsedSec = Math.max(2, Math.round((Date.now() - startTimeRef.current) / 1000))

    try {
      const answerPromise = api.submitAnswer({
        assessment_id: assessment.id,
        question_id: question.id,
        delivery_token: assessment.delivery_token,
        selected_option: selectedOption,
        response_time_sec: elapsedSec,
      })

      await new Promise((r) => setTimeout(r, 320))
      setPipelineStage('loki')
      const res = await answerPromise
      await new Promise((r) => setTimeout(r, 320))
      setPipelineStage('strange')
      await new Promise((r) => setTimeout(r, 320))

      setEvaluation(res.evaluation)
      setEngineTrace(res.engine_trace)
      setAssessment(res.assessment)
      setNextQuestion(res.next_question)
      setNextStrange(res.next_strange_decision)
      setDifficultyTransition(res.difficulty_transition || null)
      setTopicTransition(res.topic_transition || null)
      setConceptState(res.concept_state || null)
      setNextRemediationMaterial(res.remediation_material || null)
      setOverallMasteryPct(res.updated_overall_mastery_pct)
      setNewBadges(res.new_achievements || [])
      setPipelineStage('complete')
      setPhase('feedback')
      refreshCatalog()
      refreshUser()
    } catch (err: any) {
      setError(err.message || 'Answer submission failed.')
      setPhase('active')
    } finally { requestBusy.current=false; setBusy(false) }
  }

  const handleNext = async () => {
    if (!assessment) return
    if (assessment.status === 'completed' || !nextQuestion) {
      try {
        const s = await api.assessmentSummary(assessment.id)
        setSummaryData(s)
        setPhase('summary')
      } catch (err: any) { setError(err.message || 'Unable to load summary.') }
      return
    }
    setQuestion(nextQuestion)
    setStrangeReason(nextStrange)
    setSelectedOption(null)
    setEvaluation(null)
    setEngineTrace(null)
    setDifficultyTransition(null)
    setTopicTransition(null)
    setConceptState(null)

    // When remediation was triggered by a wrong answer, ALWAYS show foundational
    // learning material BEFORE presenting the next easier question.
    if (nextRemediationMaterial) {
      setRemediationMaterial(nextRemediationMaterial)
      setNextRemediationMaterial(null)
      setPhase('remediation_intro')
    } else {
      setRemediationMaterial(null)
      setPhase('active')
    }
    startTimeRef.current = Date.now()
  }

  const handleAcknowledgeRemediation = async () => {
    if (!assessment?.delivery_token || requestBusy.current) return
    requestBusy.current = true; setBusy(true); setError('')
    try {
      const res = await api.acknowledgeReview(assessment.id, assessment.delivery_token)
      applyDelivery(res)
    } catch (err: any) { setError(err.message || 'Could not confirm review.') }
    finally { requestBusy.current=false; setBusy(false) }
  }

  // ---- SETUP SCREEN ----
  if (phase === 'setup') {
    const visibleTopics = concepts.filter(c => selectedSubject === 'all' || c.subject_id === selectedSubject)
    const chosenProgress = subjectProgress.find(s => s.subject_id === selectedSubject)
    const resumeTopic = concepts.find(c => c.concept_id === chosenProgress?.resume_concept_id)
    const changeSubject = (sid: number | 'all') => { setSelectedSubject(sid); setSelectedTopic(null) }
    return (
      <div className="space-y-6">
        <div>
          <div className="font-mono-tech text-[11px] uppercase tracking-[0.2em] text-emerald-300">
            Closed-Loop Adaptive Diagnostic
          </div>
          <h1 className="mt-1 font-display text-2xl font-bold text-white sm:text-3xl">
            Adaptive Assessment Lab
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            STRANGE ranks eligible questions within your topic and difficulty. STARK updates your BKT mastery live. LOKI exposes misconceptions.
          </p>
        </div>

        <IntelligenceCore
          activeStage="idle"
          masteryPct={overallMasteryPct}
          statusMessage="Ready to launch adaptive tri-engine session"
        />

        <div className="glass-panel rounded-3xl border border-slate-700/60 p-6 sm:p-8">
          <h2 className="font-display text-lg font-semibold text-white">Choose Your Learning Plan</h2>
          <p className="mt-1 text-xs text-slate-400">Select a subject, then a topic to learn — or let STRANGE choose within your subject. Your previous progress is saved.</p>

          <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <button
              onClick={() => changeSubject('all')}
              aria-pressed={selectedSubject === 'all'}
              className={`rounded-2xl border p-4 text-left transition-all ${
                selectedSubject === 'all'
                  ? 'border-sky-400 bg-sky-500/15 shadow-[0_0_20px_rgba(56,189,248,0.18)]'
                  : 'border-slate-800 bg-slate-950/60 hover:border-slate-600'
              }`}
            >
              <div className="font-display text-sm font-semibold text-white">All Subjects (Adaptive)</div>
              <div className="mt-1 text-xs text-slate-400">{subjects.reduce((n, s) => n + (s.concept_count ?? 0), 0)} topics · {subjects.reduce((n, s) => n + (s.question_count ?? 0), 0)} diagnostic items</div>
            </button>
            {subjects.map((s) => (
              <button
                key={s.id}
                onClick={() => changeSubject(s.id)}
                aria-pressed={selectedSubject === s.id}
                data-testid={`subject-${s.id}`}
                className={`rounded-2xl border p-4 text-left transition-all ${
                  selectedSubject === s.id
                    ? 'border-sky-400 bg-sky-500/15 shadow-[0_0_20px_rgba(56,189,248,0.18)]'
                    : 'border-slate-800 bg-slate-950/60 hover:border-slate-600'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-display text-sm font-semibold text-white">{s.name}</span>
                  <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: s.accent_color }} />
                </div>
                <div className="mt-1 text-xs text-slate-400">{s.concept_count} topics · {s.question_count} questions</div>
                <div className="mt-2 text-xs text-sky-300">{(() => {
                  const progress = subjectProgress.find(p => p.subject_id === s.id)
                  return progress?.mastery_pct != null ? `${progress.mastery_pct}% mastery · ${progress.assessed_count}/${s.concept_count} assessed` : 'Not Assessed'
                })()}</div>
                {subjectProgress.some(p => p.subject_id === s.id && p.remediation_count > 0) && <div className="mt-1 text-xs text-purple-300">Remediation pending</div>}
              </button>
            ))}
          </div>

          <section className="mt-6 border-t border-slate-700/60 pt-5" aria-label="Select topic">
            <h3 className="font-display text-base font-semibold text-white">Choose a Topic</h3>
            <p className="mt-1 text-xs text-slate-400">New topics start Easy. Returning topics keep their mastery, difficulty and review progress.</p>
            <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
              <button data-testid="topic-auto" aria-pressed={selectedTopic === null} onClick={() => setSelectedTopic(null)}
                className={`rounded-xl border p-3 text-left ${selectedTopic === null ? 'border-sky-400 bg-sky-500/15' : 'border-slate-700 bg-slate-950/60 hover:border-slate-500'}`}>
                <div className="text-sm font-semibold text-white">Adaptive topic selection</div>
                <div className="mt-1 text-xs text-slate-400">{resumeTopic && (resumeTopic.remediation_active || (resumeTopic.learning_state !== 'mastered' && resumeTopic.sequence_count < 6)) ? `Resume ${resumeTopic.concept_name}` : 'Continue with an eligible topic chosen by STRANGE'}</div>
              </button>
              {visibleTopics.map(c => (
                <button key={c.concept_id} data-testid={`topic-${c.concept_id}`} aria-pressed={selectedTopic === c.concept_id}
                  onClick={() => setSelectedTopic(c.concept_id)}
                  className={`rounded-xl border p-3 text-left transition-colors ${selectedTopic === c.concept_id ? 'border-sky-400 bg-sky-500/15' : 'border-slate-700 bg-slate-950/60 hover:border-slate-500'}`}>
                  <div className="text-sm font-semibold text-white">{c.concept_name}</div>
                  {selectedSubject === 'all' && <div className="mt-1 text-xs text-slate-400">{c.subject_name}</div>}
                  <div className="mt-2 flex flex-wrap gap-1.5"><LearningStateBadge state={c.learning_state} /><DifficultyBadge difficulty={c.current_difficulty} /></div>
                  {c.is_assessed && <div className="mt-2 text-xs text-slate-300">{c.demonstrated_mastery_pct}% mastery · {c.attempts_count} responses</div>}
                  {c.remediation_active && <div className="mt-1 text-xs text-purple-300">{c.remediation_reviewed ? `Recovery: ${c.remediation_progress}/2 correct` : 'Foundational review required'}</div>}
                </button>
              ))}
            </div>
            {!catalogLoaded && <button onClick={refreshCatalog} className="mt-2 text-xs text-sky-300">Reload topics</button>}
          </section>

          <div className="mt-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-3">
              <span className="text-xs font-medium text-slate-300">{assessment?.status === 'in_progress' ? 'Current session goal:' : 'Session Goal:'}</span>
              {[5, 6, 8, 10].map((n) => (
                <button
                  key={n}
                  onClick={() => setTargetCount(n)}
                  disabled={assessment?.status === 'in_progress'}
                  className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition-all ${
                    targetCount === n
                      ? 'border-amber-400/70 bg-amber-500/15 text-amber-200'
                      : 'border-slate-700 bg-slate-900/60 text-slate-400 hover:text-white'
                  }`}
                >
                  {n} Qs
                </button>
              ))}
            </div>

            <button
              id="begin-diagnostic-btn"
              disabled={busy || !catalogLoaded}
              onClick={() => startSession()}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 via-blue-500 to-indigo-500 px-6 py-3 text-sm font-semibold text-white shadow-[0_0_25px_rgba(56,189,248,0.3)] hover:brightness-110"
            >
              <Target className="h-4 w-4" />
              {assessment?.status === 'in_progress' ? 'Continue Learning' : 'Start Adaptive Session'}
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>

          {error && <p className="mt-4 text-xs text-rose-300">{error}</p>}
        </div>
      </div>
    )
  }

  // ---- SUMMARY SCREEN ----
  if (phase === 'summary' && summaryData) {
    const a = summaryData.assessment
    const acc = a.answered_count > 0 ? Math.round((a.correct_count / a.answered_count) * 100) : 0
    return (
      <div className="space-y-6">
        <div className="glass-panel rounded-3xl border border-emerald-400/30 p-7 text-center">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl border border-emerald-400/40 bg-emerald-500/15 text-emerald-300">
            <Award className="h-7 w-7" />
          </div>
          <div className="mt-3 font-mono-tech text-[11px] uppercase tracking-[0.2em] text-emerald-300">
            Adaptive Diagnostic Complete
          </div>
          <h1 className="mt-1 font-display text-3xl font-bold text-white">Session Summary</h1>
          <div className="mx-auto mt-6 grid max-w-2xl grid-cols-2 gap-4 sm:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-[11px] text-slate-400">Score</div>
              <div className="mt-1 font-display text-2xl font-bold text-white">{a.correct_count}/{a.answered_count}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-[11px] text-slate-400">Accuracy</div>
              <div className="mt-1 font-display text-2xl font-bold text-sky-300">{acc}%</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-[11px] text-slate-400">Avg EIG</div>
              <div className="mt-1 font-display text-2xl font-bold text-amber-300">{Number(a.avg_information_gain).toFixed(3)}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-[11px] text-slate-400">Overall Mastery</div>
              <div className="mt-1 font-display text-2xl font-bold text-emerald-300">
                {overallMasteryPct !== null ? `${overallMasteryPct}%` : 'Not Assessed'}
              </div>
            </div>
          </div>

          <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
            <button
              onClick={() => onNavigate('dashboard')}
              className="rounded-xl bg-gradient-to-r from-sky-500 to-indigo-500 px-5 py-2.5 text-sm font-semibold text-white hover:brightness-110"
            >
              View Updated Dashboard
            </button>
            <button
              onClick={openLearningPlan}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900/70 px-5 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800"
            >
              <RotateCcw className="h-4 w-4" /> New Session
            </button>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5">
          <h2 className="mb-4 font-display text-base font-semibold text-white">Question-by-Question Intelligence Log</h2>
          <div className="space-y-3">
            {summaryData.responses.map((r: any, i: number) => (
              <div key={r.id} className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {r.is_correct ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                    ) : (
                      <XCircle className="h-4 w-4 text-rose-400" />
                    )}
                    <span className="font-mono-tech text-xs text-slate-400">Q{i + 1}</span>
                    <span className="text-sm font-medium text-white">{r.concept_name}</span>
                    <DifficultyBadge difficulty={r.difficulty} />
                  </div>
                  <div className="font-mono-tech text-xs text-sky-300">
                    BKT model: {(r.mastery_before * 100).toFixed(1)}% → {(r.mastery_after * 100).toFixed(1)}%
                  </div>
                </div>
                <p className="mt-1.5 text-xs text-slate-400">{r.question_text}</p>
                {r.misconception_title && (
                  <div className="mt-2 inline-flex items-center gap-1.5 rounded-full border border-purple-400/35 bg-purple-500/12 px-2.5 py-0.5 text-[11px] text-purple-200">
                    <Radar className="h-3 w-3" /> LOKI Flagged: {r.misconception_title}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    )
  }

  // ---- FOUNDATIONAL REMEDIATION INTRO (shown BEFORE next question!) ----
  if (phase === 'remediation_intro' && remediationMaterial && question) {
    return (
      <div className="space-y-5">
        <div className="rounded-3xl border border-purple-400/50 bg-purple-950/35 p-6 sm:p-8 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-purple-400/40 bg-purple-500/20 text-purple-200">
                <BookOpen className="h-5 w-5" />
              </div>
              <div>
                <div className="font-mono-tech text-[10px] uppercase tracking-[0.2em] text-purple-300">
                  LOKI Guided Remediation · Topic Locked
                </div>
                <h1 className="font-display text-xl font-bold text-white sm:text-2xl">
                  Foundational Review: {remediationMaterial.concept_name}
                </h1>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <LearningStateBadge state="remediation" />
              <DifficultyBadge difficulty={remediationMaterial.restart_difficulty} />
            </div>
          </div>

          <div className="rounded-2xl border border-purple-400/30 bg-slate-950/70 p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-sm font-semibold text-purple-100">
                {remediationMaterial.title}
              </div>
              <span className="rounded-full border border-purple-400/30 bg-purple-500/15 px-2.5 py-0.5 font-mono-tech text-[10px] uppercase text-purple-200">
                {remediationMaterial.category}
              </span>
            </div>
            <p className="text-sm leading-relaxed text-slate-300">
              <strong className="text-white">Why this mistake happens:</strong> {remediationMaterial.why_it_happens}
            </p>
            <div className="rounded-xl border border-emerald-400/30 bg-emerald-950/35 p-3.5 text-sm text-emerald-100">
              <strong className="text-emerald-300">Key Foundational Rule:</strong> {remediationMaterial.corrective_tip}
            </div>
            {remediationMaterial.question_explanation && (
              <p className="text-xs leading-relaxed text-slate-400">
                <strong className="text-slate-200">Previous worked example:</strong> {remediationMaterial.question_explanation}
              </p>
            )}
          </div>

          <div className="rounded-2xl border border-slate-700/70 bg-slate-950/60 p-5">
            <h2 className="font-display text-sm font-semibold text-white mb-3">
              Step-by-Step Recovery Plan (Before Next Question)
            </h2>
            <ul className="space-y-2 text-xs text-slate-300">
              {remediationMaterial.foundational_steps.map((step, idx) => (
                <li key={idx} className="flex items-start gap-2.5">
                  <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-purple-500/20 font-mono-tech text-[10px] font-bold text-purple-200">
                    {idx + 1}
                  </span>
                  <span className="leading-relaxed">{step}</span>
                </li>
              ))}
            </ul>
          </div>

          <button disabled={busy} onClick={openLearningPlan} className="rounded-lg border border-sky-400/40 bg-sky-500/10 px-3 py-2 text-xs text-sky-200">Choose subject &amp; topic</button>
          <label className="flex items-center gap-2 text-xs text-slate-300">
            Switch Topic:
            <select aria-label="Switch Topic" value={question.concept_id} disabled={busy}
              onChange={e => handleSwitchConcept(Number(e.target.value))}
              className="rounded-lg border border-slate-700 bg-slate-900 px-2 py-1 text-slate-100">
              {concepts.map(c => <option key={c.concept_id} value={c.concept_id}>{c.concept_name}</option>)}
            </select>
          </label>
          {error && <p role="alert" className="text-xs text-rose-300">{error}</p>}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <p className="text-xs text-slate-400">
              We are restarting <strong className="text-white">{remediationMaterial.concept_name}</strong> at{' '}
              <strong className="text-emerald-300">{remediationMaterial.restart_difficulty}</strong> difficulty. Complete{' '}
              {remediationMaterial.remediation_target_correct} consecutive correct answers to exit remediation.
            </p>
            <button
              id="start-remediation-practice-btn"
              disabled={busy}
              onClick={handleAcknowledgeRemediation}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-purple-500 to-indigo-500 px-6 py-3 text-sm font-semibold text-white shadow-[0_0_24px_rgba(168,85,247,0.3)] hover:brightness-110"
            >
              <BookOpen className="h-4 w-4" />
              I Reviewed This — Start Easier Practice
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>
    )
  }

  // ---- ACTIVE / PROCESSING / FEEDBACK ----
  const progressPct = assessment
    ? Math.min(100, (assessment.answered_count / assessment.target_questions) * 100)
    : 0
  const isRemediating = Boolean(assessment?.in_remediation || conceptState?.remediation_active)

  return (
    <div className="space-y-5">
      {/* Progress & Meta Header */}
      <div className="glass-panel rounded-2xl p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-mono-tech text-xs font-semibold text-sky-300">
              QUESTION {(assessment?.answered_count || 0) + (phase === 'feedback' ? 0 : 1)} · Goal {assessment?.target_questions}
            </span>
            {question && (
              <>
                <span className="text-xs text-slate-300 font-medium">{question.subject_name} · <strong className="text-white">{question.concept_name}</strong></span>
                <DifficultyBadge difficulty={question.difficulty} />
                <LearningStateBadge state={assessment?.learning_state || (isRemediating ? 'remediation' : 'learning')} />
              </>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-300">
            <span>Score: <strong className="text-white">{assessment?.correct_count}/{assessment?.answered_count}</strong></span>
            <span>Mastery: <strong className="text-sky-300">{overallMasteryPct !== null ? `${overallMasteryPct}%` : 'Not Assessed'}</strong></span>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 text-[11px]">
          <div className="flex flex-wrap items-center gap-2 text-slate-400">
            {isRemediating ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-purple-400/40 bg-purple-500/15 px-2.5 py-0.5 text-purple-200 font-medium">
                <AlertTriangle className="h-3 w-3" />
                Remediation Active ({assessment?.remediation_progress ?? 0}/2 correct to exit)
              </span>
            ) : (
              <span>
                Topic Sequence: <strong className="text-slate-200">{assessment?.concept_sequence_count ?? 0}/{assessment?.sequence_target ?? 6}</strong> in current concept
              </span>
            )}
          </div>

          {phase === 'active' && <button disabled={busy} onClick={openLearningPlan} className="rounded-lg border border-sky-400/40 bg-sky-500/10 px-3 py-2 text-xs text-sky-200">Choose subject &amp; topic</button>}
          {/* Explicit Switch Topic Control */}
          {phase === 'active' && concepts.length > 0 && (
            <label className="inline-flex items-center gap-2 text-slate-400">
              <Shuffle className="h-3.5 w-3.5 text-sky-300" />
              <span>Switch Topic:</span>
              <select
                value={question?.concept_id || ''}
                disabled={busy}
                onChange={(e) => handleSwitchConcept(Number(e.target.value))}
                className="rounded-lg border border-slate-700 bg-slate-950/90 px-2.5 py-1 text-[11px] text-slate-200 focus:border-sky-400 focus:outline-none"
              >
                {concepts.map((c) => (
                  <option key={c.concept_id} value={c.concept_id}>
                    {c.concept_name} ({c.status_label} · {c.current_difficulty})
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>

        <div className="h-2 overflow-hidden rounded-full bg-slate-800">
          <div
            className="relative h-full rounded-full bg-gradient-to-r from-sky-500 via-purple-500 to-amber-500 transition-all duration-500 shimmer-bar"
            style={{ width: `${Math.max(4, progressPct)}%` }}
          />
        </div>
      </div>

      {switchBanner && (
        <div className="rounded-xl border border-sky-400/35 bg-sky-500/10 px-4 py-2.5 text-xs text-sky-100">
          {switchBanner}
        </div>
      )}

      {/* STRANGE Selection Reasoning Banner */}
      {strangeReason?.selected && (
        <div className="glass-panel-strange rounded-2xl p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <EngineBadge engine="STRANGE" />
              <span className="text-xs font-medium text-amber-100">
                {strangeReason.remediation_locked
                  ? 'Remediation Lock (EIG overridden):'
                  : strangeReason.continuity_locked
                  ? 'Topic-Continuity Lock:'
                  : 'Why this question was selected:'}
              </span>
            </div>
            <span className="font-mono-tech text-[11px] text-amber-300">
              EIG = {strangeReason.selected.expected_information_gain.toFixed(3)} bits · P(correct) = {(strangeReason.selected.predicted_p_correct * 100).toFixed(0)}%
            </span>
          </div>
          <p className="mt-1.5 text-xs text-slate-300">{strangeReason.selected.reason}</p>
        </div>
      )}

      {/* Question Card */}
      {question && (
        <div className="glass-panel rounded-3xl border border-slate-700/70 p-6 sm:p-8">
          <h2 className="font-display text-xl font-semibold leading-snug text-white sm:text-2xl">
            {question.question_text}
          </h2>

          <div className="mt-6 grid grid-cols-1 gap-3">
            {(['A', 'B', 'C', 'D'] as const).map((key) => {
              const isChosen = selectedOption === key
              const isCorrectChoice = evaluation?.correct_option === key
              const isWrongChosen = phase === 'feedback' && isChosen && !evaluation?.is_correct

              let optionCls =
                'border-slate-700/80 bg-slate-950/65 text-slate-200 hover:border-sky-400/50 hover:bg-sky-500/8'
              if (phase === 'active' && isChosen) {
                optionCls = 'border-sky-400 bg-sky-500/18 text-white shadow-[0_0_20px_rgba(56,189,248,0.18)]'
              } else if (phase === 'feedback' && isCorrectChoice) {
                optionCls = 'border-emerald-400/80 bg-emerald-500/16 text-emerald-100'
              } else if (isWrongChosen) {
                optionCls = 'border-purple-400/80 bg-purple-500/18 text-purple-100'
              }

              return (
                <button
                  key={key}
                  disabled={phase !== 'active'}
                  onClick={() => setSelectedOption(key)}
                  className={`flex items-center gap-4 rounded-2xl border p-4 text-left transition-all ${optionCls}`}
                >
                  <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border font-mono-tech text-sm font-bold ${
                    isChosen ? 'border-sky-400 bg-sky-500/20 text-sky-200' : 'border-slate-700 bg-slate-900 text-slate-400'
                  }`}>
                    {key}
                  </span>
                  <span className="flex-1 text-sm sm:text-base">{question.options[key]}</span>
                  {phase === 'feedback' && isCorrectChoice && <CheckCircle2 className="h-5 w-5 text-emerald-400" />}
                  {isWrongChosen && <XCircle className="h-5 w-5 text-purple-300" />}
                </button>
              )
            })}
          </div>

          {phase === 'active' && (
            <div className="mt-6 flex items-center justify-between gap-4">
              <button
                onClick={openLearningPlan}
                className="text-xs text-slate-400 hover:text-slate-200"
              >
                Pause Session
              </button>
              <button
                id="submit-answer-btn"
                disabled={!selectedOption || busy}
                onClick={handleSubmitAnswer}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-sky-500 to-indigo-500 px-6 py-3 text-sm font-semibold text-white shadow-[0_0_24px_rgba(56,189,248,0.28)] transition-all hover:brightness-110 disabled:opacity-40"
              >
                Submit Response
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>
      )}

      {/* Live Engine Pipeline Visualization */}
      {(phase === 'processing' || phase === 'feedback') && (
        <ProcessingPipeline stage={pipelineStage} trace={engineTrace} />
      )}

      {/* Instant Feedback & Tri-Engine Explanations */}
      {phase === 'feedback' && evaluation && engineTrace && (
        <div className="space-y-4">
          <div className={`rounded-2xl border p-5 ${
            evaluation.is_correct
              ? 'border-emerald-400/40 bg-emerald-500/10'
              : 'border-purple-400/45 bg-purple-500/10'
          }`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-base font-bold text-white">
                {evaluation.is_correct ? (
                  <>
                    <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                    Correct! +{evaluation.xp_gained} XP
                  </>
                ) : (
                  <>
                    <XCircle className="h-5 w-5 text-purple-300" />
                    Incorrect — Diagnostic Insight Unlocked (+{evaluation.xp_gained} XP)
                  </>
                )}
              </div>
              <span className="font-mono-tech text-xs text-slate-300">
                Correct Answer: <strong className="text-emerald-300">{evaluation.correct_option}</strong>
              </span>
            </div>
            <p className="mt-2 text-sm leading-relaxed text-slate-200">{evaluation.explanation}</p>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {/* STARK Decision */}
            <div className="glass-panel-stark rounded-2xl p-4">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 font-mono-tech text-xs font-semibold text-sky-300">
                  <Brain className="h-4 w-4" /> STARK BKT UPDATE
                </span>
                <span className="font-mono-tech text-xs text-white">
                  {engineTrace.stark.previously_assessed === false ? 'Not Assessed' : `${(engineTrace.stark.mastery_before * 100).toFixed(1)}%`} → {(engineTrace.stark.mastery_after * 100).toFixed(1)}%
                </span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-slate-300">{engineTrace.stark.explanation}</p>
            </div>

            {/* LOKI Decision */}
            <div className="glass-panel-loki rounded-2xl p-4">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-2 font-mono-tech text-xs font-semibold text-purple-300">
                  <Radar className="h-4 w-4" /> LOKI MISCONCEPTION CHECK
                </span>
                <span className="font-mono-tech text-[11px] uppercase text-purple-200">
                  {engineTrace.loki.misconception_detected ? engineTrace.loki.severity : 'Clear'}
                </span>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-slate-300">{engineTrace.loki.why_selected}</p>
              {engineTrace.loki.misconception_detected && (
                <p className="mt-2 rounded-lg border border-purple-400/25 bg-purple-950/50 p-2 text-xs text-purple-100">
                  <strong>Corrective Tip:</strong> {engineTrace.loki.corrective_tip}
                </p>
              )}
            </div>
          </div>

          {(difficultyTransition || topicTransition) && (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {difficultyTransition && (
                <div className="rounded-xl border border-slate-700/60 bg-slate-950/60 p-3.5 text-xs">
                  <div className="font-mono-tech text-[10px] uppercase tracking-wider text-emerald-300 mb-1">
                    Difficulty Adaptation ({difficultyTransition.before} → {difficultyTransition.after})
                  </div>
                  <p className="text-slate-300">{difficultyTransition.reason}</p>
                </div>
              )}
              {topicTransition && (
                <div className="rounded-xl border border-slate-700/60 bg-slate-950/60 p-3.5 text-xs">
                  <div className="font-mono-tech text-[10px] uppercase tracking-wider text-amber-300 mb-1">
                    Topic Continuity ({topicTransition.topic_changed ? 'Advancing Topic' : 'Staying on Topic'})
                  </div>
                  <p className="text-slate-300">{topicTransition.reason}</p>
                </div>
              )}
            </div>
          )}

          {nextRemediationMaterial && (
            <div className="rounded-xl border border-purple-400/45 bg-purple-950/35 p-4 text-xs text-purple-100 flex items-start gap-3">
              <BookOpen className="h-5 w-5 text-purple-300 shrink-0 mt-0.5" />
              <div>
                <div className="font-semibold text-white">
                  Remediation Activated for {nextRemediationMaterial.concept_name}
                </div>
                <p className="mt-1 text-purple-200/90">
                  Before your next question, you will review foundational learning material for{' '}
                  <strong>{nextRemediationMaterial.title}</strong> and then restart this concept with easier guided practice.
                </p>
              </div>
            </div>
          )}

          {newBadges.length > 0 && (
            <div className="rounded-xl border border-amber-400/40 bg-amber-500/10 p-3 flex items-center gap-3 text-xs text-amber-100">
              <Award className="h-5 w-5 text-amber-300 shrink-0" />
              <span>New achievement unlocked: <strong>{newBadges.map((b) => b.title).join(', ')}</strong></span>
            </div>
          )}

          <div className="flex justify-end">
            <button
              id="next-question-btn"
              onClick={handleNext}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-orange-500 px-6 py-3 text-sm font-semibold text-slate-950 shadow-[0_0_24px_rgba(245,158,11,0.3)] hover:brightness-110"
            >
              {nextRemediationMaterial ? <BookOpen className="h-4 w-4" /> : <Sparkles className="h-4 w-4" />}
              {assessment?.status === 'completed' || !nextQuestion
                ? 'View Assessment Summary'
                : nextRemediationMaterial
                ? 'Review Foundational Material First'
                : 'Load Next Adaptive Question'}
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
