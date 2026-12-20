import { Image, LoaderCircle, TriangleAlert } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { Application } from '../api/types'
import { AppShell } from '../components/AppShell'
import { Badge } from '../components/Badge'
import { ButtonLink } from '../components/Button'
import { APPLICATION_STATUS, STAT_GROUPS } from '../status'

const fmtDate = (iso: string) => new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })

export function Applications() {
  const [apps, setApps] = useState<Application[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.listApplications().then(setApps, (err) => setError(err instanceof Error ? err.message : 'Could not load applications.'))
  }, [])

  const counts = Object.fromEntries(STAT_GROUPS.map((g) => [g.key, 0])) as Record<string, number>
  for (const a of apps ?? []) counts[APPLICATION_STATUS[a.status].group] += 1

  return (
    <AppShell>
      <div className="page-head">
        <div>
          <h1>Applications</h1>
          <p className="page-head__sub">Results from your runs. Each row has a screenshot of exactly what was filled.</p>
        </div>
        <ButtonLink to="/#start">Start a new run</ButtonLink>
      </div>

      <div className="stats">
        {STAT_GROUPS.map((g) => (
          <div key={g.key} className="stat card">
            <span className="stat__num">{apps ? counts[g.key] : '–'}</span>
            <Badge tone={g.tone}>{g.label}</Badge>
          </div>
        ))}
      </div>

      {error && (
        <div className="empty card">
          <TriangleAlert size={28} aria-hidden />
          <p>{error}</p>
        </div>
      )}

      {!error && !apps && (
        <div className="empty card">
          <LoaderCircle className="spin" size={28} aria-hidden />
          <p>Loading applications…</p>
        </div>
      )}

      {apps && apps.length === 0 && (
        <div className="empty card">
          <h2>No applications yet</h2>
          <p>Start a run, approve a few jobs from the shortlist, and the results land here.</p>
          <ButtonLink to="/#start">Start a run</ButtonLink>
        </div>
      )}

      {apps && apps.length > 0 && (
        <div className="table-wrap card">
          <table className="table">
            <thead>
              <tr>
                <th>Role</th>
                <th>Board</th>
                <th>Score</th>
                <th>Status</th>
                <th>Screenshot</th>
                <th>Date</th>
              </tr>
            </thead>
            <tbody>
              {apps.map((a) => {
                const meta = APPLICATION_STATUS[a.status]
                return (
                  <tr key={a.id}>
                    <td>
                      <a className="table__role" href={a.url} target="_blank" rel="noreferrer">
                        {a.title}
                      </a>
                      <span className="table__company">{a.company}</span>
                      {a.unfilled_required.length > 0 && (
                        <span className="table__note">Unfilled: {a.unfilled_required.join(', ')}</span>
                      )}
                    </td>
                    <td>{a.board}</td>
                    <td className="table__score">{a.score}</td>
                    <td>
                      <Badge tone={meta.tone}>{meta.label}</Badge>
                    </td>
                    <td>
                      {a.screenshot_url ? (
                        <a className="text-link" href={a.screenshot_url} target="_blank" rel="noreferrer">
                          <Image size={16} aria-hidden /> View
                        </a>
                      ) : (
                        <span className="muted">—</span>
                      )}
                    </td>
                    <td className="muted">{fmtDate(a.created_at)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  )
}
