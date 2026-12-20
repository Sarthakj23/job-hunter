import type { LucideIcon } from 'lucide-react'

export function StepCard({ step, title, body, Icon }: { step: number; title: string; body: string; Icon: LucideIcon }) {
  return (
    <li className="step-card">
      <span className="step-card__circle">
        <Icon size={52} strokeWidth={1.6} aria-hidden />
      </span>
      <span className="step-card__num">STEP {step}</span>
      <h3 className="step-card__title">{title}</h3>
      <p className="step-card__body">{body}</p>
    </li>
  )
}
