import type { ReactNode } from 'react'
import type { Tone } from '../status'

export function Badge({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className={`badge badge--${tone}`}>
      <span className="badge__dot" aria-hidden />
      {children}
    </span>
  )
}
