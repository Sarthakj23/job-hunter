import type { ApplicationStatus, RunStatus } from './api/types'

export type Tone = 'success' | 'info' | 'warning' | 'neutral' | 'danger'

// Same groupings as STATUS_STYLE in the old Streamlit app.py.
export const APPLICATION_STATUS: Record<ApplicationStatus, { label: string; tone: Tone; group: StatGroup }> = {
  submitted: { label: 'Submitted', tone: 'success', group: 'submitted' },
  submitted_unconfirmed: { label: 'Sent, unconfirmed', tone: 'success', group: 'submitted' },
  filled_not_submitted: { label: 'Filled — review & send', tone: 'info', group: 'filled' },
  blocked: { label: 'Stopped before submit', tone: 'warning', group: 'human' },
  manual_required: { label: 'Needs a human', tone: 'warning', group: 'human' },
  unsupported: { label: 'Board not supported', tone: 'neutral', group: 'other' },
  failed: { label: 'Failed', tone: 'danger', group: 'other' },
  error: { label: 'Error', tone: 'danger', group: 'other' },
}

export type StatGroup = 'submitted' | 'filled' | 'human' | 'other'

export const STAT_GROUPS: { key: StatGroup; label: string; tone: Tone }[] = [
  { key: 'submitted', label: 'Submitted', tone: 'success' },
  { key: 'filled', label: 'Filled — review & send', tone: 'info' },
  { key: 'human', label: 'Needs a human', tone: 'warning' },
  { key: 'other', label: 'Unsupported / failed', tone: 'danger' },
]

export const RUN_STATUS: Record<RunStatus, { label: string; tone: Tone }> = {
  queued: { label: 'Queued', tone: 'info' },
  parsing: { label: 'Reading your resume', tone: 'info' },
  searching: { label: 'Searching job boards', tone: 'info' },
  scoring: { label: 'Scoring each role', tone: 'info' },
  awaiting_approval: { label: 'Awaiting your approval', tone: 'warning' },
  applying: { label: 'Filling applications', tone: 'info' },
  done: { label: 'Done', tone: 'success' },
  no_matches: { label: 'No matches', tone: 'neutral' },
  declined: { label: 'Skipped', tone: 'neutral' },
  failed: { label: 'Failed', tone: 'danger' },
}

export const isWorking = (s: RunStatus) =>
  s === 'queued' || s === 'parsing' || s === 'searching' || s === 'scoring' || s === 'applying'
