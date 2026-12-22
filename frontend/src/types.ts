export type UserRole = 'student' | 'teacher'

export interface User {
  id: number
  name: string
  email: string
  role: UserRole
  avatar_initials: string
  grade_level: string
  learning_goal: string
  preferred_difficulty: 'adaptive' | 'easy' | 'medium' | 'hard'
  onboarded: boolean
  streak_days: number
  xp_points: number
  created_at: string
}

export interface Subject {
  id: number
  code: string
  name: string
  description: string
  accent_color: string
  icon_name: string
  concept_count?: number
  question_count?: number
}

export type LearningState = 'not_assessed' | 'learning' | 'remediation' | 'developing' | 'mastered'

export interface ConceptMastery {
  user_id: number
  concept_id: number
  concept_code: string
  concept_name: string
  concept_description: string
  subject_id: number
  subject_name: string
  subject_code: string
  accent_color: string
  mastery_prob: number | null
  demonstrated_mastery: number | null
  demonstrated_mastery_pct: number | null
  bkt_prior: number
  is_assessed: boolean
  learning_state: LearningState
  current_difficulty: 'easy' | 'medium' | 'hard'
  consecutive_correct: number
  consecutive_wrong: number
  remediation_active: boolean
  remediation_progress: number
  remediation_reviewed: number
  sequence_count: number
  uncertainty: number
  attempts_count: number
  correct_count: number
  predicted_p_correct: number | null
  status_label: string
  accuracy_pct: number | null
  bkt_p_l0: number
  bkt_p_t: number
  bkt_p_g: number
  bkt_p_s: number
  last_updated: string
}

export interface RemediationMaterial {
  concept_id: number
  concept_name: string
  concept_description: string
  prerequisite_code?: string | null
  prerequisite_name?: string | null
  misconception_detected: boolean
  misconception_id?: number | null
  misconception_code?: string | null
  title: string
  category: string
  severity: string
  is_recurring: boolean
  why_it_happens: string
  corrective_tip: string
  question_explanation: string
  foundational_steps: string[]
  restart_difficulty: 'easy' | 'medium' | 'hard'
  remediation_target_correct: number
  recommended_question_ids: number[]
}

export interface SubjectPerformance {
  subject_id: number
  subject_name: string
  subject_code: string
  accent_color: string
  mastery_pct: number
  uncertainty_pct?: number
  readiness_pct?: number
  attempts?: number
  correct?: number
  accuracy_pct: number
}

export interface ProgressionPoint {
  step?: number
  label: string
  date?: string
  overall_mastery: number
  concept_mastery_after?: number
  concept_name?: string
  subject_name?: string
  is_correct?: boolean | null
  information_gain?: number
  accuracy?: number
  count?: number
}

export interface DetectedMisconception {
  id: number
  misconception_id: number
  code: string
  title: string
  category: string
  description: string
  why_it_happens: string
  corrective_tip: string
  severity_base: number
  concept_id: number
  concept_name: string
  subject_name: string
  accent_color: string
  question_id: number
  question_text: string
  occurrences: number
  resolved: number
  last_detected_at: string
}

export interface RoadmapItem {
  concept_id: number
  concept_code: string
  concept_name: string
  subject_id: number
  subject_name: string
  mastery_prob: number | null
  uncertainty: number
  active_misconceptions: number
  recommended_difficulty: 'easy' | 'medium' | 'hard'
  urgency_score: number
  priority: 'Critical' | 'High' | 'Medium' | 'Maintain'
  recommended_action: string
  estimated_questions_to_mastery: number
}

export interface CandidateScore {
  question_id: number
  concept_id: number
  concept_name: string
  subject_name: string
  difficulty: 'easy' | 'medium' | 'hard'
  difficulty_value: number
  predicted_p_correct: number
  current_mastery: number | null
  is_assessed?: boolean
  current_entropy: number
  expected_entropy_after: number
  expected_information_gain: number
  weakness_priority: number
  misconception_boost: number
  difficulty_match: number
  repetition_penalty: number
  total_score: number
  continuity_locked?: boolean
  remediation_locked?: boolean
  target_difficulty?: string | null
  reason: string
}

export interface AssessmentQuestion {
  id: number
  concept_id: number
  concept_name: string
  concept_code: string
  subject_id: number
  subject_name: string
  subject_code: string
  accent_color: string
  difficulty: 'easy' | 'medium' | 'hard'
  difficulty_value: number
  question_text: string
  options: Record<'A' | 'B' | 'C' | 'D', string>
}

export interface StarkTrace {
  engine: string
  model_type: string
  concept_id: number
  concept_name: string
  is_correct: boolean
  mastery_before: number
  mastery_posterior: number
  mastery_after: number
  mastery_delta: number
  uncertainty_before: number
  uncertainty_after: number
  predicted_p_correct_bkt: number
  predicted_p_correct_logreg: number | null
  previously_assessed?: boolean
  bkt_params: { p_l0: number; p_t: number; p_g: number; p_s: number }
  status_label: string
  explanation: string
}

export interface LokiTrace {
  engine: string
  model_type: string
  misconception_detected: boolean
  is_recurring: boolean
  prior_occurrences: number
  severity: string
  misconception_id: number | null
  misconception_code: string | null
  title: string | null
  category: string | null
  why_selected: string
  corrective_tip: string
  recommended_question_ids: number[]
  confidence_label: string
}

export interface StrangeTrace {
  engine: string
  model_type: string
  selected: CandidateScore
  alternatives: CandidateScore[]
  adaptive_difficulty: string
  summary_reason: string
  selection_constraints?: string[]
  eligible_pool_size?: number
  continuity_locked?: boolean
  remediation_locked?: boolean
}

export interface EngineTrace {
  stark: StarkTrace
  loki: LokiTrace
  strange: StrangeTrace | null
}

export interface Achievement {
  id?: number
  badge_code: string
  title: string
  description: string
  accent: string
  earned_at?: string
}

export interface AssessmentMeta {
  id: number
  subject_id: number | null
  subject_name?: string | null
  target_questions: number
  answered_count: number
  correct_count: number
  avg_information_gain?: number
  status: 'in_progress' | 'completed'
  current_concept_id?: number | null
  current_concept_name?: string | null
  explicit_concept_id?: number | null
  current_difficulty?: 'easy' | 'medium' | 'hard'
  concept_sequence_count?: number
  concept_correct_streak?: number
  sequence_target?: number
  in_remediation?: boolean
  remediation_progress?: number
  review_required?: boolean
  delivery_token: string | null
  learning_state?: LearningState
  learning_state_label?: string
  started_at?: string
  completed_at?: string | null
}

export type PageRoute =
  | 'dashboard'
  | 'assessment'
  | 'stark'
  | 'loki'
  | 'strange'
  | 'teacher'
  | 'analytics'


export interface LearningSubjectProgress {
  subject_id: number
  concept_count: number
  assessed_count: number
  mastered_count: number
  remediation_count: number
  resume_concept_id: number | null
  mastery_pct: number | null
  attempts: number
}
