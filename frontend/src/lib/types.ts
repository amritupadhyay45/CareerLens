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

export interface Recommendations {
  model: string
  usage: {
    prompt_tokens: number | null
    output_tokens: number | null
    estimated_input_tokens: number
  }
  content: {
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
