import { mockApi } from './mock'
import type { ApplyMode, Application, CreateRunInput, Run } from './types'

export const USE_MOCKS = import.meta.env.VITE_USE_MOCKS !== 'false'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, init)
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      if (body?.detail) detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      // body was not JSON; keep the status line
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

const httpApi = {
  createRun(input: CreateRunInput): Promise<Run> {
    const form = new FormData()
    form.append('resume', input.resume)
    form.append('role', input.role)
    form.append('location', input.location)
    form.append('score_threshold', String(input.score_threshold))
    return request<Run>('/runs', { method: 'POST', body: form })
  },
  getRun(id: string): Promise<Run> {
    return request<Run>(`/runs/${encodeURIComponent(id)}`)
  },
  approveRun(id: string, jobIds: string[], mode: ApplyMode): Promise<Run> {
    return request<Run>(`/runs/${encodeURIComponent(id)}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ approved_job_ids: jobIds, mode }),
    })
  },
  listApplications(): Promise<Application[]> {
    return request<Application[]>('/applications')
  },
}

export type Api = typeof httpApi

export const api: Api = USE_MOCKS ? mockApi : httpApi

const LAST_RUN_KEY = 'jh:lastRunId'
export const lastRun = {
  get: () => localStorage.getItem(LAST_RUN_KEY),
  set: (id: string) => localStorage.setItem(LAST_RUN_KEY, id),
}
