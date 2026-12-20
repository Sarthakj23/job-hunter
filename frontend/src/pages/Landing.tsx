import {
  ArrowRight,
  ChartLine,
  ChartNoAxesColumn,
  CircleCheck,
  FileText,
  Image,
  MapPin,
  Search,
  Send,
  ShieldCheck,
  Upload,
} from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { api, lastRun } from '../api/client'
import { Badge } from '../components/Badge'
import { BoardCard } from '../components/BoardCard'
import { Button } from '../components/Button'
import { Footer } from '../components/Footer'
import { NavBar } from '../components/NavBar'
import { StepCard } from '../components/StepCard'

const BOARDS = [
  { name: 'Greenhouse', note: 'Full form fill + resume upload' },
  { name: 'Lever', note: 'Full form fill + resume upload' },
  { name: 'Ashby', note: 'Form fill, custom questions flagged' },
  { name: 'Workable', note: 'Form fill + resume upload' },
]
const UNSUPPORTED = ['Workday', 'LinkedIn', 'Indeed', 'Taleo', 'iCIMS']

const STEPS = [
  { title: 'Upload your resume', body: 'We read your PDF and pull out skills, roles and experience.', Icon: Upload },
  { title: 'We find & score', body: 'Search four ATS boards and score each role 0–100 against you.', Icon: ChartNoAxesColumn },
  { title: 'You approve', body: 'Nothing moves until you tick the jobs you actually want.', Icon: CircleCheck },
  { title: 'We fill the forms', body: 'Each form is filled and screenshotted. Submit only when ready.', Icon: Send },
]

const FEATURES = [
  {
    Icon: ShieldCheck,
    title: 'Human in the loop',
    body: 'The graph pauses before applying. You pick every job — the agent can’t skip that step.',
  },
  {
    Icon: Image,
    title: 'Screenshot proof',
    body: 'Every form is captured before anything is sent, so you see exactly what would go out.',
  },
  { Icon: ChartLine, title: 'Honest scoring', body: 'Seniority mismatch is penalised both ways, so a 90 means something.' },
]

function useHashScroll() {
  const { hash } = useLocation()
  useEffect(() => {
    if (!hash) return
    document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, [hash])
}

function RunForm() {
  const navigate = useNavigate()
  const fileRef = useRef<HTMLInputElement>(null)
  const [role, setRole] = useState('')
  const [location, setLocation] = useState('')
  const [resume, setResume] = useState<File | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!resume) {
      setError('Add your resume (PDF) to start a run.')
      fileRef.current?.focus()
      return
    }
    setBusy(true)
    setError(null)
    try {
      const run = await api.createRun({ resume, role: role.trim(), location: location.trim(), score_threshold: 70 })
      lastRun.set(run.id)
      navigate(`/runs/${run.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not start the run.')
      setBusy(false)
    }
  }

  function onFile(file: File | undefined) {
    if (!file) return
    if (file.type !== 'application/pdf' && !file.name.toLowerCase().endsWith('.pdf')) {
      setError('The resume has to be a PDF.')
      return
    }
    setError(null)
    setResume(file)
  }

  return (
    <form id="start" className="search-bar" onSubmit={onSubmit} noValidate>
      <label className="search-bar__field">
        <Search size={22} aria-hidden />
        <span>
          <span className="search-bar__label">Role</span>
          <input value={role} onChange={(e) => setRole(e.target.value)} placeholder="Backend engineer, Python" />
        </span>
      </label>
      <label className="search-bar__field">
        <MapPin size={22} aria-hidden />
        <span>
          <span className="search-bar__label">Location</span>
          <input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Bengaluru or Remote" />
        </span>
      </label>
      <label className="search-bar__field search-bar__file">
        <FileText size={22} aria-hidden />
        <span>
          <span className="search-bar__label">Resume</span>
          <span className={`search-bar__filename ${resume ? '' : 'is-empty'}`}>{resume ? resume.name : 'Upload PDF'}</span>
        </span>
        <input
          ref={fileRef}
          type="file"
          accept="application/pdf,.pdf"
          className="sr-only"
          onChange={(e) => onFile(e.target.files?.[0])}
        />
      </label>
      <Button type="submit" size="lg" disabled={busy} icon={<ArrowRight size={18} aria-hidden />}>
        {busy ? 'Starting…' : 'Find jobs'}
      </Button>
      {error && (
        <p className="search-bar__error" role="alert">
          {error}
        </p>
      )}
    </form>
  )
}

export function Landing() {
  useHashScroll()
  return (
    <>
      <section className="hero">
        <span className="hero__deco hero__deco--a" aria-hidden />
        <span className="hero__deco hero__deco--b" aria-hidden />
        <span className="hero__deco hero__deco--c" aria-hidden />
        <NavBar theme="hero" />
        <div className="hero__content container">
          <span className="eyebrow">
            <span className="eyebrow__dot" aria-hidden />
            AI-scored · human-approved
          </span>
          <h1 className="hero__title">Let’s Find Your Next Job.</h1>
          <p className="hero__sub">
            Upload your resume. Job Hunter searches Greenhouse, Lever, Ashby and Workable, scores every role against your
            profile, and applies only to the ones you approve.
          </p>
          <RunForm />
          <p className="hero__trust">
            <ShieldCheck size={18} aria-hidden />
            Fill-and-stop by default — nothing is submitted until you say so.
          </p>
        </div>
      </section>

      <section className="section">
        <div className="container">
          <header className="section__head">
            <h2>Job Boards We Apply To</h2>
            <p>
              Four applicant-tracking systems with predictable forms and no login wall — so every job on your shortlist is
              one we can actually fill.
            </p>
          </header>
          <div className="board-grid">
            {BOARDS.map((b) => (
              <BoardCard key={b.name} {...b} />
            ))}
          </div>
          <div className="unsupported">
            <strong>Not supported:</strong>
            {UNSUPPORTED.map((b) => (
              <Badge key={b} tone="neutral">
                {b}
              </Badge>
            ))}
            <span className="unsupported__note">— we tell you instead of half-filling a form.</span>
          </div>
        </div>
      </section>

      <section id="how" className="section section--dark">
        <div className="container">
          <header className="section__head">
            <h2>How It Works</h2>
            <p>A fixed pipeline, not a free-roaming agent. Applying is only reachable through your approval.</p>
          </header>
          <ol className="steps">
            {STEPS.map((s, i) => (
              <StepCard key={s.title} step={i + 1} {...s} />
            ))}
          </ol>
        </div>
      </section>

      <section className="section">
        <div className="container">
          <header className="section__head">
            <h2>Built To Be Careful</h2>
            <p>Bulk applications hurt candidates. Job Hunter is designed to keep the shortlist short and you in control.</p>
          </header>
          <div className="features">
            {FEATURES.map(({ Icon, title, body }) => (
              <article key={title} className="feature">
                <span className="feature__icon">
                  <Icon size={24} aria-hidden />
                </span>
                <h3>{title}</h3>
                <p>{body}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="cta">
        <div className="container cta__row">
          <div>
            <h2>Ready for your first run?</h2>
            <p>Takes about two minutes. Your first run fills forms without submitting.</p>
          </div>
          <div className="cta__actions">
            <Button onClick={() => document.getElementById('start')?.scrollIntoView({ behavior: 'smooth', block: 'center' })}>
              Upload resume
            </Button>
            <a
              className="btn btn--secondary"
              href="https://github.com/Sarthakj23/job-hunter/blob/main/ARCHITECTURE.md"
              target="_blank"
              rel="noreferrer"
            >
              Read the architecture
            </a>
          </div>
        </div>
      </section>
      <Footer />
    </>
  )
}
