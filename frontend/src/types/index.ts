/** 与后端 Pydantic 契约一一对应 */

export interface Experience {
  type: 'education' | 'work' | 'project' | 'skill' | 'award'
  title: string
  org: string
  period: string
  bullets: string[]
}

export interface ParsedResume {
  name: string
  phone: string
  email: string
  city: string
  position_intent: string
  years_experience: string
  education: Experience[]
  work_experience: Experience[]
  projects: Experience[]
  skills: string[]
  certifications: string[]
  summary: string
  language: 'zh' | 'en' | 'mixed'
}

export interface ResumeRow {
  id: number
  file_type: string
  raw_text_preview: string
  parsed: ParsedResume
  parse_model: string
  prompt_version: string
  created_at: string
  updated_at: string
}

export interface JobPost {
  id: number
  title: string
  company: string
  raw_text: string
  created_at: string
}

export interface MatchReport {
  id: number
  resume_id: number
  job_post_id: number
  score: number
  confidence: 'low' | 'medium' | 'high'
  hard_matches: string[]
  hard_misses: string[]
  strengths: string[]
  gaps: string[]
  advice: string[]
  disclaimer: string
  model: string
  prompt_version: string
  created_at: string
}

export interface OptimizationItem {
  id: number
  item_type: 'summary' | 'experience' | 'bullet'
  item_ref: string
  original_text: string
  optimized_text: string
  reason: string
  need_user_input: boolean
  placeholders: string[]
  accepted: boolean | null
}

export interface Application {
  id: number
  company: string
  position: string
  status: string
  status_label: string
  resume_id: number | null
  job_post_id: number | null
  next_action: string
  notes: string
  created_at: string
  updated_at: string
}

export interface Funnel {
  [status: string]: number
}

export interface InterviewQuestionItem {
  id: number
  category: 'tech' | 'project' | 'behavior' | 'fundamental'
  question: string
  intent: string
  difficulty: 'low' | 'medium' | 'high'
  follow_ups: string[]
  answer_hint: string
  prompt_version: string
  created_at: string
}
