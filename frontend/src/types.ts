export type Role = 'candidate' | 'hr';

export type ApplicationStatus =
  | 'Applied'
  | 'Under Review'
  | 'Shortlisted'
  | 'Interview'
  | 'Offered'
  | 'Rejected';

export interface User {
  id: number;
  full_name: string;
  email: string;
  role: Role;
  company?: string | null;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Job {
  id: number;
  hr_id: number;
  title: string;
  company: string;
  location: string;
  experience_required: string;
  min_years: number;
  required_skills: string[];
  description: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  applicant_count: number;
  has_applied: boolean;
}

export interface Resume {
  id: number;
  candidate_id: number;
  filename: string;
  extracted_skills: string[];
  extracted_experience: string[];
  extracted_education: string[];
  extracted_projects: string[];
  estimated_years_experience: number;
  created_at: string;
  raw_text_preview: string;
}

export interface BulletRewrite {
  original_context: string;
  suggested_rewrite: string;
  rationale: string;
}

export interface AIAnalysis {
  id: number;
  resume_id: number;
  job_id: number;
  compatibility_score: number;
  skills_score: number;
  experience_score: number;
  relevance_score: number;
  matching_skills: string[];
  missing_skills: string[];
  suggestions: string[];
  bullet_rewrites: BulletRewrite[];
  interview_questions: string[];
  cover_note_draft: string;
  provider_used: string;
  cached: boolean;
  created_at: string;
}

export interface JobRecommendation {
  job: Job;
  compatibility_score: number;
  matching_skills: string[];
  missing_skills: string[];
}

export interface ApplicationHistoryItem {
  id: number;
  status: string;
  note?: string | null;
  changed_at: string;
}

export interface Application {
  id: number;
  job_id: number;
  candidate_id: number;
  resume_id: number;
  status: ApplicationStatus;
  cover_note?: string | null;
  hr_notes?: string | null;
  compatibility_score?: number | null;
  created_at: string;
  updated_at: string;
  job_title: string;
  job_company: string;
  job_location: string;
  candidate_name: string;
  candidate_email: string;
  resume_filename: string;
  candidate_skills: string[];
  matching_skills: string[];
  missing_skills: string[];
  history: ApplicationHistoryItem[];
}

