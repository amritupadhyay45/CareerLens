export interface User {
  id: string
  email: string
  full_name: string | null
  is_active: boolean
  created_at: string
}

export interface ParsedResume {
  candidate_name: string | null
  emails: string[]
  phones: string[]
  years_of_experience: number | null
  skills: string[]
  skill_count: number
}

export interface Resume {
  id: string
  original_filename: string
  file_size_bytes?: number
  parsed_data: ParsedResume
  created_at: string
}

export interface Passage {
  job_passage: string
  resume_passage: string
  similarity: number
}

export interface RelatedSkill {
  missing_skill: string
  similar_resume_skill: string
  similarity: number
}

export interface Breakdown {
  overall_score: number
  components: {
    skill_coverage: {
      value: number | null
      weight: number
      matched_count: number
      required_count: number
    }
    semantic_similarity: {
      raw_cosine: number
      normalized: number
      weight: number
      floor: number
      ceiling: number
    }
  }
  matched_skills: string[]
  missing_skills: string[]
  related_skills: RelatedSkill[]
  top_matching_passages: Passage[]
  weakest_passages: Passage[]
  notes: string[]
  insights?: Insights
  scoring?: Scoring
}

export interface SkillGapExplanation {
  skill: string
  why_it_matters: string
  how_to_close_gap: string
}

export interface ResumeImprovement {
  section: string
  suggestion: string
  priority: 'high' | 'medium' | 'low'
}

export interface Strength {
  title: string
  evidence_quote: string
  why_it_matters: string
}

export interface Recommendations {
  model: string
  meta?: { strengths_dropped: number }
  usage: {
    prompt_tokens: number | null
    output_tokens: number | null
    estimated_input_tokens: number
  }
  content: {
    overall_assessment?: string
    strengths?: Strength[]
    summary: string
    skill_gap_explanations: SkillGapExplanation[]
    resume_improvements: ResumeImprovement[]
  }
}

export interface AnalysisSummary {
  id: string
  resume_id: string
  job_title: string | null
  overall_score: number
  created_at: string
}

export interface Analysis extends AnalysisSummary {
  job_description: string
  breakdown: Breakdown
  recommendations: Recommendations | null
}

export interface DashboardStats {
  analyses_count: number
  resumes_count: number
  average_score: number | null
  best_score: number | null
  recommendations_count: number
}

export interface LatestAnalysis {
  id: string
  job_title: string | null
  resume_filename: string
  overall_score: number
  skill_coverage: number | null
  semantic_score: number
  matched_count: number
  required_count: number
  missing_skills: string[]
  potential_gain: number | null
  created_at: string
}

export interface TrendPoint {
  id: string
  label: string
  score: number
  created_at: string
}

export interface SkillDemand {
  skill: string
  have: number
  missing: number
}

export interface MissingSkill {
  skill: string
  count: number
}

export interface ResumePerformance {
  resume_id: string
  filename: string
  analyses_count: number
  average_score: number | null
}

export interface AnalysisRow {
  id: string
  job_title: string | null
  resume_id: string
  resume_filename: string
  overall_score: number
  skill_coverage: number | null
  matched_count: number
  required_count: number
  matched_skills: string[]
  missing_count: number
  has_recommendations: boolean
  created_at: string
}

export interface ActivityItem {
  kind: 'analysis' | 'resume'
  title: string
  detail: string | null
  at: string
}

export interface Dashboard {
  stats: DashboardStats
  latest: LatestAnalysis | null
  trend: TrendPoint[]
  top_required_skills: SkillDemand[]
  top_missing_skills: MissingSkill[]
  resume_performance: ResumePerformance[]
  analyses: AnalysisRow[]
  recent_activity: ActivityItem[]
  applications: ApplicationPipeline
}

export type SkillStatus = 'matched' | 'missing' | 'unrequired'

export interface SkillRow {
  skill: string
  category: string
  resume_count: number
  job_count: number
  status: SkillStatus
}

export interface CategoryCoverage {
  category: string
  required: number
  matched: number
  resume_total: number
  coverage: number | null
}

export interface KeywordCoverage {
  score: number | null
  total: number
  matched: string[]
  missing: string[]
}

export interface ExperienceMatch {
  required_years: number | null
  resume_years: number | null
  basis: string | null
  score: number | null
  note: string
}

export interface HighlightSpan {
  start: number
  end: number
  skill: string
  status: 'matched' | 'missing'
}

export interface Insights {
  skill_table: SkillRow[]
  skill_split: { matched: number; missing: number; unrequired: number }
  category_coverage: CategoryCoverage[]
  keywords: KeywordCoverage
  experience: ExperienceMatch
  job_signals: { work_policy: string[] }
  job_highlights: HighlightSpan[]
}

export interface QualityFinding {
  ok: boolean
  text: string
}

export interface QualityCategory {
  key: string
  title: string
  score: number
  max: number
  applicable: boolean
  status: 'good' | 'warn' | 'bad' | 'not_applicable'
  findings: QualityFinding[]
}

export interface TimelineItem {
  kind: 'experience' | 'education'
  label: string
  start: string
  end: string
  months: number
  ongoing: boolean
}

export interface TimelineGap {
  start: string
  end: string
  months: number
}

export interface QualityReport {
  score: number
  points: { earned: number; possible: number }
  categories: QualityCategory[]
  strengths: { category: string; text: string }[]
  improvements: { category: string; text: string }[]
  stats: { words: number; bullets: number; sections: string[] }
  timeline: { items: TimelineItem[]; gaps: TimelineGap[] }
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

export type TemplateName = 'classic' | 'modern' | 'professional'

export interface BulletItem {
  text: string
  original: string | null
  status: 'optimized' | 'kept_original' | 'edited'
  new_terms: string[]
}

export interface ExperienceItem {
  title: string
  organization: string
  dates: string
  bullets: BulletItem[]
}

export interface ProjectItem {
  name: string
  technologies: string
  bullets: BulletItem[]
}

export interface EducationItem {
  degree: string
  institution: string
  dates: string
  details: string
}

export interface OptimizedContent {
  header: {
    name: string | null
    email: string | null
    phone: string | null
    links: string[]
  }
  summary: string
  summary_new_terms: string[]
  skills: string[]
  experience: ExperienceItem[]
  projects: ProjectItem[]
  education: EducationItem[]
  certifications: string[]
}

export interface OptimizeReport {
  notes: string[]
  dropped: number
  reverted: number
  flagged: number
}

export interface OptimizedResume {
  template: TemplateName
  content: OptimizedContent
  report: OptimizeReport
  edited: boolean
  created_at: string
  updated_at: string
}

export type ApplicationStatus = 'saved' | 'applied' | 'interview' | 'offer' | 'rejected'

export interface Application {
  id: string
  company: string
  role_title: string
  status: ApplicationStatus
  job_url: string | null
  notes: string
  applied_on: string | null
  analysis_id: string | null
  analysis_title: string | null
  analysis_score: number | null
  status_changed_at: string
  created_at: string
  updated_at: string
}

export interface ApplicationInput {
  company: string
  role_title: string
  status: ApplicationStatus
  job_url: string | null
  notes: string
  applied_on: string | null
  analysis_id: string | null
}

export interface ApplicationPipeline {
  total: number
  by_status: Record<ApplicationStatus, number>
}

export interface ScoringComponent {
  key: 'keywords' | 'skills' | 'experience' | 'education' | 'structure' | 'semantic'
  label: string
  nominal_weight: number
  weight_used: number
  value: number | null
  points: number
  detail: string
  matched: string[]
  missing: string[]
}

export interface Scoring {
  version: number
  overall: number
  potential_overall: number | null
  components: ScoringComponent[]
  notes: string[]
}
