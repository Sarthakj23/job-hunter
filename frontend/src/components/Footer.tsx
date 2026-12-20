import { Link } from 'react-router-dom'
import { Logo } from './Logo'

export function Footer() {
  return (
    <footer className="footer">
      <div className="container">
        <div className="footer__top">
          <Logo dark size="sm" />
          <nav className="footer__links" aria-label="Footer">
            <Link to="/#how">How it works</Link>
            <Link to="/applications">Applications</Link>
            <a href="https://github.com/Sarthakj23/job-hunter" target="_blank" rel="noreferrer">
              GitHub
            </a>
          </nav>
        </div>
        <div className="footer__bottom">
          <span>© {new Date().getFullYear()} Job Hunter</span>
          <span>LangGraph · Gemini · Playwright</span>
        </div>
      </div>
    </footer>
  )
}
