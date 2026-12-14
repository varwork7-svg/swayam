import React, { useState } from 'react'
import { AlertCircle, Lock, Phone, ShieldAlert, UserCheck } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export const LoginView: React.FC = () => {
  const { login } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!username.trim() || !password.trim()) {
      setErrorMessage('Please enter both identifier (phone/email) and password.')
      return
    }

    setIsLoading(true)
    setErrorMessage(null)
    try {
      let identifier = username.trim()
      // Auto-prefix +91 if a 10-digit Indian mobile number is entered
      if (/^\d{10}$/.test(identifier)) {
        identifier = `+91${identifier}`
      }
      await login(identifier, password.trim())
    } catch (err: any) {
      const serverDetail = err?.response?.data?.detail
      if (typeof serverDetail === 'string') {
        setErrorMessage(serverDetail)
      } else if (err instanceof Error) {
        setErrorMessage(err.message)
      } else {
        setErrorMessage('Failed to sign in. Please verify your administrator credentials.')
      }
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '1.5rem',
        position: 'relative',
        zIndex: 10,
      }}
    >
      <div
        className="glass-card"
        style={{
          maxWidth: '440px',
          width: '100%',
          padding: '2.5rem',
          border: '1px solid var(--border-subtle)',
          boxShadow: '0 20px 45px rgba(0, 0, 0, 0.08), 0 0 25px rgba(234, 88, 12, 0.08)',
        }}
      >
        {/* Header */}
        <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
          <div
            style={{
              width: '54px',
              height: '54px',
              borderRadius: '16px',
              background: 'linear-gradient(135deg, #f97316, #ea580c)',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              marginBottom: '1rem',
              boxShadow: '0 4px 20px rgba(234, 88, 12, 0.35)',
            }}
          >
            <ShieldAlert size={28} color="#ffffff" />
          </div>
          <h1
            style={{
              fontFamily: 'var(--font-display)',
              fontSize: '1.75rem',
              fontWeight: 800,
              letterSpacing: '-0.02em',
              color: 'var(--text-main)',
            }}
          >
            SWAYAM Command
          </h1>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.875rem', marginTop: '0.25rem' }}>
            Authorized Administrator Incident & Dispatch Access
          </p>
        </div>

        {/* Error Alert */}
        {errorMessage && (
          <div
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              gap: '0.75rem',
              padding: '0.85rem 1rem',
              background: '#fee2e2',
              border: '1px solid #fca5a5',
              borderRadius: 'var(--radius-md)',
              marginBottom: '1.5rem',
              color: '#b91c1c',
              fontSize: '0.85rem',
            }}
            role="alert"
          >
            <AlertCircle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
            <div>{errorMessage}</div>
          </div>
        )}

        {/* Form */}
        <form onSubmit={handleSubmit} id="admin-login-form">
          <div style={{ marginBottom: '1.25rem' }}>
            <label className="form-label" htmlFor="login-username">
              Administrator Phone / Email
            </label>
            <div style={{ position: 'relative' }}>
              <input
                id="login-username"
                type="text"
                className="form-input"
                placeholder="+919876543210 or admin@swayam.org"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                disabled={isLoading}
                autoComplete="username"
                required
              />
              <Phone
                size={16}
                color="var(--text-dim)"
                style={{ position: 'absolute', right: '12px', top: '50%', transform: 'translateY(-50%)' }}
              />
            </div>
          </div>

          <div style={{ marginBottom: '1.75rem' }}>
            <label className="form-label" htmlFor="login-password">
              Password
            </label>
            <div style={{ position: 'relative' }}>
              <input
                id="login-password"
                type="password"
                className="form-input"
                placeholder="••••••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={isLoading}
                autoComplete="current-password"
                required
              />
              <Lock
                size={16}
                color="var(--text-dim)"
                style={{ position: 'absolute', right: '12px', top: '50%', transform: 'translateY(-50%)' }}
              />
            </div>
          </div>

          <button
            type="submit"
            id="login-submit-btn"
            className="btn btn-primary"
            disabled={isLoading}
            style={{ width: '100%', padding: '0.75rem', fontSize: '0.95rem' }}
          >
            {isLoading ? (
              <span>Authenticating Secure Access...</span>
            ) : (
              <>
                <UserCheck size={18} />
                <span>Sign In to Dashboard</span>
              </>
            )}
          </button>
        </form>

        <div
          style={{
            marginTop: '2rem',
            paddingTop: '1.25rem',
            borderTop: '1px solid var(--border-subtle)',
            textAlign: 'center',
            fontSize: '0.75rem',
            color: 'var(--text-dim)',
          }}
        >
          Protected System &bull; Role-Based Authorization Enforced &bull; All Actions Logged
        </div>
      </div>
    </div>
  )
}
