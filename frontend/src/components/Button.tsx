import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Link, type LinkProps } from 'react-router-dom'

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'onDark'

const cls = (variant: ButtonVariant, size: 'md' | 'lg', extra?: string) =>
  ['btn', `btn--${variant}`, size === 'lg' && 'btn--lg', extra].filter(Boolean).join(' ')

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant
  size?: 'md' | 'lg'
  icon?: ReactNode
}

export function Button({ variant = 'primary', size = 'md', icon, className, children, type = 'button', ...rest }: ButtonProps) {
  return (
    <button type={type} className={cls(variant, size, className)} {...rest}>
      {children}
      {icon}
    </button>
  )
}

type ButtonLinkProps = LinkProps & { variant?: ButtonVariant; size?: 'md' | 'lg'; icon?: ReactNode }

export function ButtonLink({ variant = 'primary', size = 'md', icon, className, children, ...rest }: ButtonLinkProps) {
  return (
    <Link className={cls(variant, size, className)} {...rest}>
      {children}
      {icon}
    </Link>
  )
}
