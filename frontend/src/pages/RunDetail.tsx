import { LoaderCircle, RefreshCw, TriangleAlert } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, lastRun } from '../api/client'
import type { ApplyMode, Run } from '../api/types'
import { Badge } from '../components/Badge'
import { Button, ButtonLink } from '../components/Button'
import { JobCard } from '../components/JobCard'
import { AppShell } from '../components/AppShell'
import { Stepper, type StageState } from '../components/Stepper'
import { UnscoredJobs } from '../components/UnscoredJobs'
import { APPLICATION_STATUS, RUN_STATUS, isWorking } from '../status'

const POLL_MS = 1500
const ORDER = ['parsing', 'searching', 'scoring', 'awaiting_approval', 'applying'] as const

function stagesFor(run: Run) {
  const parsed = run.status !== 'queued' && run.status !== 'parsing'
  const labels = [parsed ? 'Resume parsed' : 'Reading resume', run.found_count ? `${run.found_count} jobs found` : 'Jobs found', 'Scored', 'Your approval', 'Applying']
  const finished = run.status === 'done' || run.status === 'declined' || run.status === 'no_matches'
  const at = run.status === 'queued' ? 0 : ORDER.indexOf(run.status as (typeof ORDER)[number])
  return labels.map((label, i): { label: string; state: StageState } => {
    if (finished) return { label, state: run.status === 'done' || i < 3 ? 'done' : 'todo' }
    return { label, state: i < at ? 'done' : i === at ? 'current' : 'todo' }
  })
}

function timeAgo(iso: string) {
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000)
  if (mins < 1) return 'just now'
  if (mins < 60) return `${mins} min ago`
  return new Date(iso).toLocaleString()
}

export function RunDetail() {
  const { runId = '' } = useParams()
  const [run, setRun] = useState<Run | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [mode, setMode] = useState<ApplyMode>('fill_and_stop')
  const [submitting, setSubmitting] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      const r = await api.getRun(runId)
      setRun(r)
      setLoadError(null)
      lastRun.set(r.id)
    } catch (err) {
      setLoadError(err instanceof Error ? err.message : 'Could not load this run.')
    }
  }, [runId])

  useEffect(() => {
    // Initial fetch for this run; later updates come from the polling effect.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh()
  }, [refresh])

  const working = run ? isWorking(run.status) : true
  useEffect(() => {
    if (!working) return
    const t = setInterval(refresh, POLL_MS)
    return () => clearInterval(t)
  }, [working, refresh])

  const jobs = useMemo(() => run?.jobs ?? [], [run])
  const toggle = (id: string) =>
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })

  async function approve(ids: string[]) {
    if (!run) return
    if (mode === 'fill_and_submit' && ids.length) {
      const ok = window.confirm(`Submit ${ids.length} application(s) for real? This can't be undone.`)
      if (!ok) return
    }
    setSubmitting(true)
    setActionError(null)
    try {
      setRun(await api.approveRun(run.id, ids, mode))
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not send your approval.')
    } finally {
      setSubmitting(false)
    }
  }

  if (loadError && !run) {
    return (
      <AppShell>
        <div className="empty card">
          <TriangleAlert size={28} aria-hidden />
          <h2>Couldn’t load this run</h2>
          <p>{loadError}</p>
          <ButtonLink to="/#start">Start a new run</ButtonLink>
        </div>
      </AppShell>
    )
  }

  if (!run) {
    return (
      <AppShell>
        <div className="empty card">
          <LoaderCircle className="spin" size={28} aria-hidden />
          <p>Loading run…</p>
        </div>
      </AppShell>
    )
  }

  const status = RUN_STATUS[run.status]
  const where = [run.preferences.role, run.preferences.location].filter(Boolean).join(' · ')

  return (
    <AppShell>
      <div className="page-head">
        <div>
          <p className="page-head__crumb">
            Run {run.id.slice(0, 4)} · started {timeAgo(run.created_at)}
            {where && ` · ${where}`}
          </p>
          <h1>Your shortlist</h1>
          <p className="page-head__sub">
            {run.status === 'awaiting_approval'
              ? `${run.found_count} postings found · ${jobs.length} scored ${run.preferences.score_threshold} or above · tick the ones you want to apply to`
              : `Resume: ${run.resume_name}`}
          </p>
        </div>
        <Badge tone={status.tone}>{status.label}</Badge>
      </div>

      <Stepper stages={stagesFor(run)} />

      {isWorking(run.status) && run.status !== 'applying' && (
        <div className="empty card">
          <LoaderCircle className="spin" size={28} aria-hidden />
          <h2>{status.label}…</h2>
          <p>
            {run.status === 'scoring'
              ? 'Gemini’s request limit makes this the slow part: usually 2 to 3 minutes, 6 at most.'
              : 'This usually takes under a minute.'}{' '}
            You can leave this page — the run keeps going.
          </p>
        </div>
      )}

      {run.status === 'awaiting_approval' && (
        <>
          <div className="toolbar">
            <span className="toolbar__count">
              {selected.size} of {jobs.length} selected
            </span>
            <Button variant="secondary" onClick={() => setSelected(new Set(jobs.map((j) => j.id)))}>
              Select all
            </Button>
            <Button variant="ghost" onClick={() => setSelected(new Set())} disabled={!selected.size}>
              Clear
            </Button>
          </div>
          <div className="job-list">
            {jobs.map((job) => (
              <JobCard key={job.id} job={job} selected={selected.has(job.id)} onToggle={() => toggle(job.id)} />
            ))}
          </div>
          <div className="action-bar card">
            <div className="action-bar__mode">
              <span>Mode</span>
              <div className="segmented" role="radiogroup" aria-label="Apply mode">
                {(
                  [
                    ['fill_and_stop', 'Fill and stop (recommended)'],
                    ['fill_and_submit', 'Fill and submit'],
                  ] as const
                ).map(([value, label]) => (
                  <button
                    key={value}
                    type="button"
                    role="radio"
                    aria-checked={mode === value}
                    className={mode === value ? 'is-on' : ''}
                    onClick={() => setMode(value)}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
            <div className="action-bar__buttons">
              <Button variant="ghost" onClick={() => approve([])} disabled={submitting}>
                Skip this run
              </Button>
              <Button onClick={() => approve([...selected])} disabled={!selected.size || submitting}>
                {submitting ? 'Sending…' : selected.size ? `Apply to ${selected.size} job${selected.size > 1 ? 's' : ''} →` : 'Select jobs to apply'}
              </Button>
            </div>
            {mode === 'fill_and_submit' && (
              <p className="action-bar__warn">
                <TriangleAlert size={16} aria-hidden /> Applications will be sent for real. Check a fill-and-stop run on each board first.
              </p>
            )}
            {actionError && (
              <p className="action-bar__warn" role="alert">
                {actionError}
              </p>
            )}
          </div>
        </>
      )}

      {(run.status === 'applying' || run.status === 'done') && (
        <div className="card results">
          <h2>{run.status === 'applying' ? 'Filling applications…' : 'Applications finished'}</h2>
          <ul>
            {run.jobs
              .filter((j) => run.approved_job_ids.includes(j.id))
              .map((j) => {
                const res = run.results.find((r) => r.job_id === j.id)
                const meta = res ? APPLICATION_STATUS[res.status] : null
                return (
                  <li key={j.id}>
                    <span>
                      <strong>{j.title}</strong> · {j.company}
                    </span>
                    {meta ? (
                      <Badge tone={meta.tone}>{meta.label}</Badge>
                    ) : (
                      <span className="results__pending">
                        <LoaderCircle className="spin" size={16} aria-hidden /> Waiting
                      </span>
                    )}
                  </li>
                )
              })}
          </ul>
          {run.status === 'done' && <ButtonLink to="/applications">See all applications</ButtonLink>}
        </div>
      )}

      {(run.status === 'no_matches' || run.status === 'declined' || run.status === 'failed') && (
        <div className="empty card">
          <h2>
            {run.status === 'no_matches'
              ? `Nothing scored ${run.preferences.score_threshold} or above`
              : run.status === 'declined'
                ? 'You skipped this run'
                : 'This run failed'}
          </h2>
          <p>
            {run.status === 'failed'
              ? run.error ?? 'Something went wrong in the worker.'
              : 'Try a broader role or location, or a different resume.'}
          </p>
          <ButtonLink to="/#start" icon={<RefreshCw size={16} aria-hidden />}>
            Start a new run
          </ButtonLink>
        </div>
      )}

      {!isWorking(run.status) && <UnscoredJobs jobs={run.unscored_jobs} />}

      <p className="page-foot">
        <Link to="/applications">View all applications →</Link>
      </p>
    </AppShell>
  )
}

