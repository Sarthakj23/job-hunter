// Shapes the FastAPI backend will return. They mirror the dicts the LangGraph
// agent already produces (agent.py: shortlisted_jobs, application_results), so
// the backend can pass them through with little reshaping.

export type RunStatus =
  | 'queued'
  | 'parsing'
  | 'searching'
  | 'scoring'
  | 'awaiting_approval'
  | 'applying'
  | 'done'
  | 'no_matches'
  | 'declined'
  | 'failed'

export type ApplyMode = 'fill_and_stop' | 'fill_and_submit'

export interface RunPreferences {
  role: string
  location: string
  score_threshold: number
}

export interface Job {
  id: string
  title: string
  company: string
  location: string
  url: string
  board: string
  score: number
  verdict: 'strong' | 'possible' | 'weak'
  reasoning: string
  matched_skills: string[]
  missing_skills: string[]
}

// Found, but Gemini never returned a score for it.
export type UnscoredJob = Pick<Job, 'id' | 'title' | 'company' | 'url' | 'board'>

export type ApplicationStatus =
  | 'submitted'
  | 'submitted_unconfirmed'
  | 'filled_not_submitted'
  | 'blocked'
  | 'manual_required'
  | 'unsupported'
  | 'failed'
  | 'error'

export interface Application {
  id: string
  run_id: string
  job_id: string
  title: string
  company: string
  board: string
  url: string
  score: number
  status: ApplicationStatus
  screenshot_url: string | null
  unfilled_required: string[]
  created_at: string
}

export interface Run {
  id: string
  status: RunStatus
  created_at: string
  preferences: RunPreferences
  resume_name: string
  found_count: number
  jobs: Job[] // the shortlist: at or above the threshold, best first
  unscored_jobs: UnscoredJob[]
  approved_job_ids: string[]
  mode: ApplyMode
  results: Application[]
  error: string | null
}

export interface CreateRunInput {
  resume: File
  role: string
  location: string
  score_threshold: number
}
