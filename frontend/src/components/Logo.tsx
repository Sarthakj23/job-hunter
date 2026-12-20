import { Link } from 'react-router-dom'

export function Logo({ dark = false, size = 'md' }: { dark?: boolean; size?: 'md' | 'sm' }) {
  return (
    <Link to="/" className={`logo ${dark ? 'logo--dark' : ''} logo--${size}`} aria-label="Job Hunter home">
      <span className="logo__mark">JH</span>
      <span className="logo__name">Job Hunter</span>
    </Link>
  )
}
