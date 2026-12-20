import { Check } from 'lucide-react'

export type StageState = 'done' | 'current' | 'todo'

export function Stepper({ stages }: { stages: { label: string; state: StageState }[] }) {
  return (
    <ol className="stepper card">
      {stages.map((s, i) => (
        <li key={s.label} className={`stepper__item is-${s.state}`} aria-current={s.state === 'current' ? 'step' : undefined}>
          <span className="stepper__dot">
            {s.state === 'done' ? <Check size={14} strokeWidth={3} /> : s.state === 'current' ? <span className="stepper__pulse" /> : i + 1}
          </span>
          <span className="stepper__label">{s.label}</span>
          {i < stages.length - 1 && <span className="stepper__line" aria-hidden />}
        </li>
      ))}
    </ol>
  )
}
