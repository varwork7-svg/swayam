import React, { useEffect, useState } from 'react'
import { LogOut, RefreshCw, User as UserIcon } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { useQueryClient } from '@tanstack/react-query'

export const Navbar: React.FC = () => {
  const { user, logout } = useAuth()
  const queryClient = useQueryClient()
  const [currentTime, setCurrentTime] = useState<string>('')
  const [isRefreshing, setIsRefreshing] = useState(false)

  useEffect(() => {
    const update = () => {
      const now = new Date()
      setCurrentTime(
        now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
      )
    }
    update()
    const timer = setInterval(update, 1000)
    return () => clearInterval(timer)
  }, [])

  const handleManualRefresh = async () => {
    setIsRefreshing(true)
    await queryClient.invalidateQueries()
    setTimeout(() => setIsRefreshing(false), 600)
  }

  return (
    <header className="top-navbar" id="top-navbar">
      <div style={{ display: 'flex', alignItems: 'center', gap: '1.25rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <span className="radar-pulse" title="Real-time polling active" />
          <span
            style={{
              fontSize: '0.75rem',
              fontWeight: 700,
              letterSpacing: '0.08em',
              color: 'var(--accent-emerald)',
              textTransform: 'uppercase',
            }}
          >
            Live Link Active
          </span>
        </div>

        <div
          style={{
            height: '16px',
            width: '1px',
            background: 'var(--border-subtle)',
          }}
        />

        <div style={{ fontSize: '0.85rem', color: 'var(--text-dim)', fontWeight: 500 }}>
          Local Time: <span style={{ color: 'var(--text-muted)', fontFamily: 'monospace' }}>{currentTime}</span>
        </div>
      </div>

      <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
        <button
          onClick={handleManualRefresh}
          className="btn btn-secondary btn-sm"
          id="btn-navbar-refresh"
          title="Manually refresh dashboard metrics"
        >
          <RefreshCw size={14} className={isRefreshing ? 'animate-spin' : ''} />
          <span>Sync Now</span>
        </button>

        {user && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '0.6rem',
              padding: '0.35rem 0.75rem',
              background: '#f1f5f9',
              borderRadius: '9999px',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <div
              style={{
                width: '26px',
                height: '26px',
                borderRadius: '50%',
                background: 'linear-gradient(135deg, var(--primary), #f59e0b)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#fff',
              }}
            >
              <UserIcon size={14} />
            </div>
            <div style={{ display: 'flex', flexDirection: 'column' }}>
              <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-main)', lineHeight: 1.2 }}>
                {user.full_name}
              </span>
              <span
                style={{
                  fontSize: '0.65rem',
                  fontWeight: 700,
                  color: 'var(--primary)',
                  letterSpacing: '0.04em',
                }}
              >
                ADMINISTRATOR
              </span>
            </div>
          </div>
        )}

        <button
          onClick={logout}
          className="btn btn-secondary btn-sm"
          id="btn-navbar-logout"
          title="Log out from command center"
          style={{ color: 'var(--accent-rose)' }}
        >
          <LogOut size={15} />
          <span>Sign Out</span>
        </button>
      </div>
    </header>
  )
}
