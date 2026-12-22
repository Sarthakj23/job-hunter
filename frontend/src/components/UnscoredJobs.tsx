import { ExternalLink, TriangleAlert } from 'lucide-react'
import type { UnscoredJob } from '../api/types'

export function UnscoredJobs({ jobs }: { jobs: UnscoredJob[] }) {
  if (!jobs.length) return null
  return (
    <details className="unscored card">
      <summary>
        <TriangleAlert size={18} aria-hidden />
        {jobs.length === 1 ? '1 job couldn’t be scored' : `${jobs.length} jobs couldn’t be scored`}
      </summary>
      <p>Gemini was too busy to rate these, so they aren’t in your shortlist. Some may be good matches.</p>
      <ul>
        {jobs.map((job) => (
          <li key={job.id}>
            <span>
              <strong>{job.title || job.url}</strong> · {[job.company, job.board].filter(Boolean).join(' · ')}
            </span>
            <a className="text-link" href={job.url} target="_blank" rel="noreferrer">
              View posting <ExternalLink size={13} aria-hidden />
            </a>
          </li>
        ))}
      </ul>
    </details>
  )
}
