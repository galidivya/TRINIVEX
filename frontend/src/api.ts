import type { ConceptMastery, LearningSubjectProgress } from './types'

const TOKEN_KEY = 'trinivex_auth_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const res = await fetch(path, { ...options, headers })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`)
  }
  return data as T
}

export const api = {
  benchmark: () => request<any>("/api/diagnostics/benchmark"),
  health: () => request<any>('/api/health'),
  subjects: () => request<{ subjects: any[] }>('/api/subjects'),
  concepts: () => request<{ concepts: ConceptMastery[]; subject_progress: LearningSubjectProgress[] }>('/api/concepts'),

  register: (payload: { name: string; email: string; password: string; role: string; grade_level?: string; educator_invite?: string }) =>
    request<{ token: string; user: any }>('/api/auth/register', { method: 'POST', body: JSON.stringify(payload) }),
  login: (payload: { email: string; password: string }) =>
    request<{ token: string; user: any }>('/api/auth/login', { method: 'POST', body: JSON.stringify(payload) }),
  demoLogin: (role: 'student' | 'teacher') =>
    request<{ token: string; user: any }>('/api/auth/demo', { method: 'POST', body: JSON.stringify({ role }) }),
  onboard: (payload: { grade_level: string; learning_goal: string; preferred_difficulty: string }) =>
    request<{ user: any }>('/api/auth/onboard', { method: 'POST', body: JSON.stringify(payload) }),
  me: () => request<{ user: any }>('/api/auth/me'),
  logout: () => request<{ ok: boolean }>('/api/auth/logout', { method: 'POST' }),

  studentDashboard: (studentId?: number) =>
    request<any>(`/api/student/dashboard${studentId ? `?student_id=${studentId}` : ''}`),

  activeAssessment: () => request<any>('/api/assessment/active'),
  acknowledgeReview: (assessmentId: number, deliveryToken: string) =>
    request<any>(`/api/assessment/${assessmentId}/review`, {
      method: 'POST', body: JSON.stringify({ delivery_token: deliveryToken, reviewed: true }),
    }),
  startAssessment: (payload: { subject_id?: number | null; concept_id?: number | null; target_questions?: number; detection_id?: number; educator_practice?: boolean }) =>
    request<any>('/api/assessment/start', { method: 'POST', body: JSON.stringify(payload) }),
  submitAnswer: (payload: {
    assessment_id: number
    question_id: number
    delivery_token: string
    selected_option: string
    response_time_sec: number
    preferred_concept_id?: number | null
  }) => request<any>('/api/assessment/answer', { method: 'POST', body: JSON.stringify(payload) }),
  switchConcept: (assessmentId: number, conceptId: number) =>
    request<any>(`/api/assessment/${assessmentId}/switch-concept`, {
      method: 'POST',
      body: JSON.stringify({ concept_id: conceptId }),
    }),
  assessmentSummary: (id: number) => request<any>(`/api/assessment/${id}/summary`),

  starkOverview: (studentId?: number) =>
    request<any>(`/api/stark/overview${studentId ? `?student_id=${studentId}` : ''}`),
  lokiOverview: (studentId?: number) =>
    request<any>(`/api/loki/overview${studentId ? `?student_id=${studentId}` : ''}`),
  resolveMisconception: (id: number) =>
    request<{ ok: boolean }>(`/api/loki/resolve/${id}`, { method: 'POST' }),
  strangeOverview: (studentId?: number) =>
    request<any>(`/api/strange/overview${studentId ? `?student_id=${studentId}` : ''}`),
  teacherOverview: () => request<any>('/api/teacher/overview'),
  analyticsOverview: () => request<any>('/api/analytics/overview'),
}
