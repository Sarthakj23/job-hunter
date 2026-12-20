import { Check, ExternalLink, MapPin } from 'lucide-react'
import type { Job } from '../api/types'

type Props = {
  job: Job
  selected: boolean
  onToggle?: () => void
  disabled?: boolean
}

export function JobCard({ job, selected, onToggle, disabled }: Props) {
  const inputId = `job-${job.id}`
  return (
    <article className={`job-card ${selected ? 'is-selected' : ''}`}>
      <input
        id={inputId}
        type="checkbox"
        className="sr-only"
        checked={selected}
        onChange={onToggle}
        disabled={disabled}
      />
      <label htmlFor={inputId} className="job-card__check" aria-hidden>
        {selected && <Check size={16} strokeWidth={3} />}
      </label>
      <div className="job-card__content">
        <label htmlFor={inputId} className="job-card__title">
          {job.title}
        </label>
        <p className="job-card__meta">
          <MapPin size={16} aria-hidden />
          {job.company} · {job.location || 'Location not listed'} · {job.board}
        </p>
        <p className="job-card__reason">{job.reasoning}</p>
        {job.missing_skills.length > 0 && (
          <p className="job-card__skills">
            <span>Gaps:</span> {job.missing_skills.join(', ')}
          </p>
        )}
      </div>
      <div className="job-card__score">
        <span className="score-ring" aria-label={`Match score ${job.score} out of 100`}>
          {job.score}
        </span>
        <a className="text-link" href={job.url} target="_blank" rel="noreferrer">
          View posting <ExternalLink size={13} aria-hidden />
        </a>
      </div>
    </article>
  )
}
