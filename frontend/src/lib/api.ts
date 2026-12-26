const TOKEN_KEY = 'noet_auth_token';
const LEGACY_TOKEN_KEY = 'qubo_auth_token';

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY) || localStorage.getItem(LEGACY_TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
    localStorage.removeItem(LEGACY_TOKEN_KEY);
  } else {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(LEGACY_TOKEN_KEY);
  }
}

export async function apiFetch<T = any>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.error || `Request gagal (${res.status})`);
  }
  return data as T;
}

export interface User {
  id: number;
  name: string;
  email: string;
  avatar_color: string;
  created_at?: string;
}

export interface TopicInfo {
  title: string;
  topic_label: string;
  total_questions: number;
  easy_count: number;
  medium_count: number;
  hard_count: number;
  sample_context: string;
}

export interface ChatSession {
  id: number;
  user_id: number;
  title: string;
  topic: string | null;
  mode: string;
  current_difficulty: 'mudah' | 'sedang' | 'sulit';
  created_at: string;
  updated_at: string;
  message_count?: number;
  attempt_count?: number;
  correct_count?: number;
}

export async function apiUpload<T = any>(path: string, formData: FormData): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(path, { method: 'POST', headers, body: formData });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.error || `Upload gagal (${res.status})`);
  }
  return data as T;
}

export interface DocumentStatus {
  id: number;
  filename: string;
  file_kind: string;
  topic_label: string;
  char_count: number;
  total_concepts: number;
  mastered_count: number;
  remedial_count: number;
  pending_count: number;
  mastery_pct: number;
  concepts: Array<{
    id: number;
    concept_label: string;
    status: 'pending' | 'remedial' | 'mastered';
    attempts: number;
    wrong_count: number;
    correct_count: number;
    current_difficulty: 'mudah' | 'sedang' | 'sulit';
  }>;
}

export interface QuizPayload {
  question_id: string;
  concept_id?: number;
  document_id?: number;
  concept_label?: string;
  topic: string;
  topic_label: string;
  question: string;
  options: string[];
  format: 'mcq' | 'essay';
  context: string;
  difficulty: 'mudah' | 'sedang' | 'sulit';
  confidence: Record<string, number>;
  wh_type: string;
  bloom_level: string;
  hint: string;
  source: string;
  is_remedial?: boolean;
  wrong_count?: number;
  attempt_number?: number;
  variant_index?: number;
  variant_total?: number;
  variant_style?: string;
  status: 'pending' | 'answered';
  user_answer?: string;
  correct_answer?: string;
  ans_sentence?: string;
  evaluation?: {
    is_correct: boolean;
    exact_match: number;
    token_f1: number;
    semantic_sim: number;
    score_combined: number;
    verdict: string;
  };
  adaptation?: {
    previous_difficulty: string;
    next_difficulty: string;
    theta_after: number;
    delta_theta: number;
    streak: number;
    mastery_score: number;
    reason: string;
    remedial_note?: string;
  };
}

export interface QuizRunQuestion {
  id: string;
  number: number;
  total: number;
  topic_label: string;
  concept_label?: string;
  question: string;
  options: string[];
  correct_answer?: string;
  difficulty: 'mudah' | 'sedang' | 'sulit';
  wh_type?: string;
  bloom_level?: string;
  style?: string;
  context?: string;
}

export interface QuizExplanation {
  why_wrong: string;
  why_correct: string;
  takeaway: string;
}

export interface QuizRunAnswer {
  index: number;
  number: number;
  question_id: string;
  question: string;
  selected: string;
  correct_answer: string;
  is_correct: boolean;
  points: number;
  difficulty: string;
  explanation_detail?: QuizExplanation;
}

export interface QuizRun {
  id: number;
  session_id: number;
  source_type: 'document' | 'squad';
  source_ref: string;
  topic_label: string;
  difficulty: 'mudah' | 'sedang' | 'sulit';
  total_questions: number;
  current_index: number;
  correct_count: number;
  status: 'active' | 'finished';
  score_100: number;
  round_number: number;
  questions: QuizRunQuestion[];
  answers: QuizRunAnswer[];
}

export interface ChatMessage {
  id: number;
  session_id: number;
  role: 'user' | 'assistant';
  content: string;
  msg_type: 'text' | 'welcome' | 'quiz' | 'feedback' | 'quiz_run';
  metadata?: {
    quiz?: QuizPayload;
    quiz_run_id?: number;
    mascot?: { name: string; color: string; label: string; badge: string };
    suggested_topics?: string[];
    evaluation?: any;
    adaptation?: any;
    topic?: string;
    topic_label?: string;
  } | null;
  created_at: string;
}

export interface MatrixRow {
  topic: string;
  ability_theta: number;
  mastery_score: number;
  attempts: number;
  correct_count: number;
  streak: number;
  easy_attempts: number;
  easy_correct: number;
  medium_attempts: number;
  medium_correct: number;
  hard_attempts: number;
  hard_correct: number;
  current_difficulty: 'mudah' | 'sedang' | 'sulit';
  avg_f1: number;
  accuracy: number;
  easy_accuracy: number | null;
  medium_accuracy: number | null;
  hard_accuracy: number | null;
  status_label: string;
  last_studied_at: string;
  mascot?: { name: string; color: string; label: string; badge: string };
}

export interface ProgressResponse {
  summary: {
    topics_studied: number;
    total_attempts: number;
    total_correct: number;
    overall_accuracy: number;
    avg_theta: number;
    sessions_count: number;
    mastered_topics: number;
    current_level_label: string;
  };
  personalization_matrix: MatrixRow[];
  trend: Array<{
    id: number;
    step: number;
    topic: string;
    difficulty: string;
    is_correct: number;
    token_f1: number;
    score_combined: number;
    theta_after: number;
    next_difficulty: string;
    created_at: string;
  }>;
  difficulty_breakdown: Array<{ difficulty: string; total: number; correct: number }>;
  bloom_breakdown: Array<{ bloom_level: string; total: number; correct: number }>;
  wh_breakdown: Array<{ wh_type: string; total: number; correct: number }>;
  recent_attempts: Array<any>;
  recommendations: { review_topics: string[]; strong_topics: string[] };
}
