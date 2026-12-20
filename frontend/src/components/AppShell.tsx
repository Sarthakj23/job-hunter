import type { ReactNode } from 'react'
import { NavBar } from './NavBar'

export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="app-shell">
      <NavBar theme="app" />
      <main className="app-main container container--narrow">{children}</main>
    </div>
  )
}
