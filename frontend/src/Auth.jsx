import { useState } from 'react'
import './Auth.css'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

function AuthBrand() {
  return (
    <a className="brand" href="/">
      <span className="brand-symbol">
        <span>✳</span>
      </span>
      <span>
        <strong>MediTranslate</strong>
        <small>HEALTH, UNDERSTOOD</small>
      </span>
    </a>
  )
}

export default function Auth({ onLogin }) {
  const [mode, setMode] = useState('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  async function handleSubmit(e) {
    e.preventDefault()

    setBusy(true)
    setError('')
    setMessage('')

    try {
      const response = await fetch(
        `${API}/${mode === 'login' ? 'login' : 'register'}`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ email, password }),
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Something went wrong.')
      }

      if (mode === 'register') {
        setMessage('Account created successfully! Please log in.')
        setMode('login')
        setPassword('')
      } else {
        localStorage.setItem('access_token', data.access_token)
        localStorage.setItem('user_email', data.email)
        onLogin()
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-screen">

      <header className="auth-navbar">
        <AuthBrand />
        <a className="auth-back" href="/">
          Back to home ↗
        </a>
      </header>

      <div className="auth-content">

        <section className="auth-intro">
          <div className="auth-eyebrow">
            <span>✳</span> YOUR HEALTH, UNDERSTOOD
          </div>

          <h1>
            Clarity begins
            <br />
            with <em>understanding.</em>
          </h1>

          <p>
            Medical reports can feel overwhelming.
            We're here to make them easier to read,
            understand and navigate.
          </p>

          <div className="auth-note">
            <span>✦</span>
            <div>
              <b>Your health information, thoughtfully organised.</b>
              <small>Access your reports whenever you need them.</small>
            </div>
          </div>
        </section>

        <section className="auth-card">

          <div className="auth-card-heading">
            <small>
              {mode === 'login' ? 'WELCOME BACK' : 'A CLEARER WAY FORWARD'}
            </small>

            <h2>
              {mode === 'login' ? 'Sign in.' : 'Create an account.'}
            </h2>

            <p>
              {mode === 'login'
                ? 'Continue your journey towards better understanding.'
                : 'Create your account to keep your reports together.'}
            </p>
          </div>

          <form onSubmit={handleSubmit}>

            <label htmlFor="auth-email">Email address</label>
            <input
              id="auth-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              autoComplete="email"
              required
            />

            <label htmlFor="auth-password">Password</label>
            <input
              id="auth-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 8 characters"
              minLength={8}
              autoComplete={
                mode === 'login' ? 'current-password' : 'new-password'
              }
              required
            />

            {error && <p className="auth-error">{error}</p>}
            {message && <p className="auth-message">{message}</p>}

            <button type="submit" disabled={busy}>
              {busy
                ? 'Please wait...'
                : mode === 'login'
                  ? 'Log in'
                  : 'Create account'}
            </button>

          </form>

          <p className="auth-switch">
            {mode === 'login'
              ? "Don't have an account?"
              : 'Already have an account?'}

            <button
              type="button"
              onClick={() => {
                setMode(mode === 'login' ? 'register' : 'login')
                setError('')
                setMessage('')
              }}
            >
              {mode === 'login' ? 'Sign up' : 'Log in'}
            </button>
          </p>

        </section>

      </div>

      <footer className="auth-footer">
        A LITTLE MORE CLARITY, ONE REPORT AT A TIME.
      </footer>

    </main>
  )
}