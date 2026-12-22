// In-browser stand-in for the backend, so the UI can be built and demoed before
// FastAPI + the worker exist. Turn it off with VITE_USE_MOCKS=false.
//
// A run's status is derived from how long ago it was created, which imitates
// the worker moving through parse -> search -> score and then pausing for
// approval. State lives in localStorage so a page refresh keeps the run.

import type { Application, ApplicationStatus, ApplyMode, CreateRunInput, Job, Run, UnscoredJob } from './types'

const KEY = 'jh:mock:v2'
const PHASES: [Run['status'], number][] = [
  ['queued', 600],
  ['parsing', 1500],
  ['searching', 2500],
  ['scoring', 2500],
]
const APPLY_MS_PER_JOB = 1500

interface StoredRun extends Run {
  approved_at: number | null
}

interface Store {
  runs: Record<string, StoredRun>
}

function load(): Store {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? '') as Store
  } catch {
    return { runs: {} }
  }
}

function save(store: Store) {
  localStorage.setItem(KEY, JSON.stringify(store))
}

const delay = (ms: number) => new Promise((r) => setTimeout(r, ms))
const id = () => Math.random().toString(16).slice(2, 10)

const POOL: Omit<Job, 'id'>[] = [
  {
    title: 'Senior Backend Engineer',
    company: 'Acme Pay',
    location: 'Bengaluru',
    url: 'https://boards.greenhouse.io/acmepay/jobs/4410021',
    board: 'Greenhouse',
    score: 91,
    verdict: 'strong',
    reasoning: 'Strong Python and distributed-systems overlap. Asks for 5+ years; you have 4, a slight stretch but realistic.',
    matched_skills: ['Python', 'PostgreSQL', 'Kafka', 'AWS'],
    missing_skills: ['Go'],
  },
  {
    title: 'Platform Engineer, Payments',
    company: 'Northwind Labs',
    location: 'Remote (India)',
    url: 'https://jobs.lever.co/northwind/8c1f2a90',
    board: 'Lever',
    score: 86,
    verdict: 'strong',
    reasoning: 'Kubernetes and Postgres experience match closely. The team works in Go, which you list as secondary.',
    matched_skills: ['Kubernetes', 'PostgreSQL', 'Docker'],
    missing_skills: ['Terraform'],
  },
  {
    title: 'Backend Engineer II',
    company: 'Bluefin Analytics',
    location: 'Bengaluru',
    url: 'https://jobs.ashbyhq.com/bluefin/2b7e0c4d',
    board: 'Ashby',
    score: 82,
    verdict: 'strong',
    reasoning: 'Good level fit. Data-pipeline work lines up with your ETL projects; an on-call rotation is mentioned.',
    matched_skills: ['Python', 'Airflow', 'SQL'],
    missing_skills: ['dbt'],
  },
  {
    title: 'Python Developer',
    company: 'Lumen AI',
    location: 'Pune',
    url: 'https://apply.workable.com/lumen-ai/j/9F3C21AB',
    board: 'Workable',
    score: 79,
    verdict: 'possible',
    reasoning: 'Solid FastAPI and LangChain match. Product is early-stage, so expect a broad remit beyond backend.',
    matched_skills: ['FastAPI', 'LangChain', 'Python'],
    missing_skills: ['React'],
  },
  {
    title: 'Software Engineer, Infrastructure',
    company: 'Orbital Health',
    location: 'Hyderabad',
    url: 'https://apply.workable.com/orbital-health/j/1D88E0F2',
    board: 'Workable',
    score: 74,
    verdict: 'possible',
    reasoning: 'Infra-heavy role; your experience is mostly application backend. The healthcare domain is new to you.',
    matched_skills: ['Linux', 'Docker'],
    missing_skills: ['Terraform', 'Prometheus'],
  },
  {
    title: 'Staff Engineer',
    company: 'Kite Logistics',
    location: 'Remote',
    url: 'https://boards.greenhouse.io/kitelogistics/jobs/7712090',
    board: 'Greenhouse',
    score: 71,
    verdict: 'possible',
    reasoning: 'Strong skill match but expects 9+ years and org-wide leadership, a seniority mismatch.',
    matched_skills: ['Python', 'System design'],
    missing_skills: ['People management'],
  },
  {
    title: 'Junior Data Analyst',
    company: 'Harbor Retail',
    location: 'Mumbai',
    url: 'https://jobs.lever.co/harbor/5f0e1b77',
    board: 'Lever',
    score: 38,
    verdict: 'weak',
    reasoning: 'Entry-level analyst role. Well below your experience and mostly spreadsheet work.',
    matched_skills: ['SQL'],
    missing_skills: ['Tableau'],
  },
]

const UNSCORED: Omit<UnscoredJob, 'id'>[] = [
  {
    title: 'Backend Engineer, Search',
    company: 'Quillstone',
    url: 'https://jobs.lever.co/quillstone/77ab01c2',
    board: 'Lever',
  },
]

function resultStatus(job: Job, mode: ApplyMode): ApplicationStatus {
  if (job.board === 'Ashby') return 'manual_required' // custom questions get flagged
  return mode === 'fill_and_submit' ? 'submitted' : 'filled_not_submitted'
}

// Work out where a run "is" right now from the clock.
function advance(run: StoredRun): Run {
  const out: Run = { ...run }
  if (run.approved_at === null) {
    let t = Date.now() - new Date(run.created_at).getTime()
    for (const [status, ms] of PHASES) {
      if (t < ms) {
        out.status = status
        out.found_count = status === 'scoring' ? 24 : 0
        out.jobs = []
        out.unscored_jobs = []
        return out
      }
      t -= ms
    }
    out.found_count = 24
    out.status = run.jobs.length ? 'awaiting_approval' : 'no_matches'
    return out
  }

  const approved = run.jobs.filter((j) => run.approved_job_ids.includes(j.id))
  if (!approved.length) {
    out.status = 'declined'
    return out
  }
  const done = Math.floor((Date.now() - run.approved_at) / APPLY_MS_PER_JOB)
  out.results = approved.slice(0, done).map((job) => ({
    id: `${run.id}-${job.id}`,
    run_id: run.id,
    job_id: job.id,
    title: job.title,
    company: job.company,
    board: job.board,
    url: job.url,
    score: job.score,
    status: resultStatus(job, run.mode),
    screenshot_url: null,
    unfilled_required: job.board === 'Ashby' ? ['Why do you want to work here?', 'Notice period'] : [],
    created_at: new Date(run.approved_at! + APPLY_MS_PER_JOB * (approved.indexOf(job) + 1)).toISOString(),
  }))
  out.status = done >= approved.length ? 'done' : 'applying'
  return out
}

export const mockApi = {
  async createRun(input: CreateRunInput): Promise<Run> {
    await delay(400)
    const store = load()
    const run: StoredRun = {
      id: id(),
      status: 'queued',
      created_at: new Date().toISOString(),
      preferences: { role: input.role, location: input.location, score_threshold: input.score_threshold },
      resume_name: input.resume.name,
      found_count: 24,
      jobs: POOL.filter((j) => j.score >= input.score_threshold).map((j) => ({ ...j, id: id() })),
      unscored_jobs: UNSCORED.map((j) => ({ ...j, id: id() })),
      approved_job_ids: [],
      mode: 'fill_and_stop',
      results: [],
      error: null,
      approved_at: null,
    }
    store.runs[run.id] = run
    save(store)
    return advance(run)
  },

  async getRun(runId: string): Promise<Run> {
    await delay(150)
    const run = load().runs[runId]
    if (!run) throw new Error('Run not found')
    return advance(run)
  },

  async approveRun(runId: string, jobIds: string[], mode: ApplyMode): Promise<Run> {
    await delay(300)
    const store = load()
    const run = store.runs[runId]
    if (!run) throw new Error('Run not found')
    if (advance(run).status !== 'awaiting_approval') throw new Error('This run is not waiting for approval')
    run.approved_job_ids = jobIds
    run.mode = mode
    run.approved_at = Date.now()
    save(store)
    return advance(run)
  },

  async listApplications(): Promise<Application[]> {
    await delay(200)
    return Object.values(load().runs)
      .flatMap((r) => advance(r).results)
      .sort((a, b) => b.created_at.localeCompare(a.created_at))
  },
}
