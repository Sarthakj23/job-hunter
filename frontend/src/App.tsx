import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { USE_MOCKS } from './api/client'
import { AppShell } from './components/AppShell'
import { ButtonLink } from './components/Button'
import { Applications } from './pages/Applications'
import { Landing } from './pages/Landing'
import { RunDetail } from './pages/RunDetail'

function NotFound() {
  return (
    <AppShell>
      <div className="empty card">
        <h2>Page not found</h2>
        <ButtonLink to="/">Back home</ButtonLink>
      </div>
    </AppShell>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      {USE_MOCKS && <div className="mock-banner">Demo mode — using mock data until the backend is connected</div>}
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/runs/:runId" element={<RunDetail />} />
        <Route path="/applications" element={<Applications />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </BrowserRouter>
  )
}
