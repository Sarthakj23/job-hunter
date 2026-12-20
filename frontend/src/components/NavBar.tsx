import { NavLink, useLocation } from 'react-router-dom'
import { lastRun } from '../api/client'
import { ButtonLink } from './Button'
import { Logo } from './Logo'

export function NavBar({ theme }: { theme: 'hero' | 'app' }) {
  const { pathname, hash } = useLocation()
  const runId = lastRun.get()
  const links = [
    { to: '/', label: 'Home', active: pathname === '/' && hash !== '#how' },
    { to: '/#how', label: 'How it works', active: pathname === '/' && hash === '#how' },
    { to: runId ? `/runs/${runId}` : '/#start', label: 'Shortlist', active: pathname.startsWith('/runs/') },
    { to: '/applications', label: 'Applications', active: pathname === '/applications' },
  ]
  return (
    <header className={`nav nav--${theme}`}>
      <div className="nav__inner">
        <Logo dark={theme === 'hero'} />
        <nav className="nav__links" aria-label="Main">
          {links.map((l) => (
            <NavLink key={l.label} to={l.to} className={() => `nav__link ${l.active ? 'is-active' : ''}`}>
              {l.label}
            </NavLink>
          ))}
        </nav>
        <ButtonLink to="/#start" variant={theme === 'hero' ? 'onDark' : 'primary'}>
          Start a run
        </ButtonLink>
      </div>
    </header>
  )
}
