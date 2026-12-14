import React from 'react'
import {
  BarChart3,
  Flame,
  LayoutDashboard,
  Radio,
  ShieldAlert,
  UserCheck,
  Users,
} from 'lucide-react'

export type NavTab = 'overview' | 'incidents' | 'volunteers' | 'users' | 'analytics'

interface SidebarProps {
  currentTab: NavTab
  onSelectTab: (tab: NavTab) => void
  activeEmergenciesCount?: number
}

export const Sidebar: React.FC<SidebarProps> = ({
  currentTab,
  onSelectTab,
  activeEmergenciesCount = 0,
}) => {
  const navItems = [
    {
      id: 'overview' as NavTab,
      label: 'Ops Overview',
      icon: LayoutDashboard,
      badge: null,
    },
    {
      id: 'incidents' as NavTab,
      label: 'Incident Command',
      icon: Radio,
      badge: activeEmergenciesCount > 0 ? activeEmergenciesCount : null,
      badgeColor: 'var(--accent-crimson)',
    },
    {
      id: 'volunteers' as NavTab,
      label: 'Volunteer Fleet',
      icon: Users,
      badge: null,
    },
    {
      id: 'users' as NavTab,
      label: 'Citizen Directory',
      icon: UserCheck,
      badge: null,
    },
    {
      id: 'analytics' as NavTab,
      label: 'Analytics & Audits',
      icon: BarChart3,
      badge: null,
    },
  ]

  return (
    <aside className="sidebar" id="app-sidebar">
      {/* Brand Header */}
      <div
        style={{
          height: '70px',
          padding: '0 1.5rem',
          display: 'flex',
          alignItems: 'center',
          gap: '0.75rem',
          borderBottom: '1px solid var(--border-subtle)',
        }}
      >
        <div
          style={{
            width: '36px',
            height: '36px',
            borderRadius: '10px',
            background: 'linear-gradient(135deg, #f97316, #ea580c)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: '0 2px 10px rgba(234, 88, 12, 0.35)',
          }}
        >
          <ShieldAlert size={20} color="#ffffff" />
        </div>
        <div>
          <h1
            style={{
              fontFamily: 'var(--font-display)',
              fontSize: '1.15rem',
              fontWeight: 800,
              letterSpacing: '0.05em',
              color: 'var(--text-main)',
              lineHeight: 1.1,
            }}
          >
            SWAYAM
          </h1>
          <span
            style={{
              fontSize: '0.65rem',
              fontWeight: 700,
              letterSpacing: '0.08em',
              color: 'var(--text-dim)',
              textTransform: 'uppercase',
            }}
          >
            Command Center
          </span>
        </div>
      </div>

      {/* Nav Menu */}
      <nav style={{ padding: '1.25rem 0.75rem', flex: 1, display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
        {navItems.map((item) => {
          const Icon = item.icon
          const isActive = currentTab === item.id
          return (
            <button
              key={item.id}
              id={`nav-tab-${item.id}`}
              onClick={() => onSelectTab(item.id)}
              style={{
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                padding: '0.75rem 1rem',
                borderRadius: 'var(--radius-md)',
                background: isActive ? 'linear-gradient(90deg, rgba(234, 88, 12, 0.12), rgba(234, 88, 12, 0.03))' : 'transparent',
                border: isActive ? '1px solid var(--border-glow)' : '1px solid transparent',
                color: isActive ? 'var(--primary)' : 'var(--text-muted)',
                fontWeight: isActive ? 600 : 500,
                fontSize: '0.875rem',
                cursor: 'pointer',
                textAlign: 'left',
                transition: 'all 0.15s ease',
              }}
              onMouseEnter={(e) => {
                if (!isActive) e.currentTarget.style.background = '#f8fafc'
              }}
              onMouseLeave={(e) => {
                if (!isActive) e.currentTarget.style.background = 'transparent'
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
                <Icon size={18} color={isActive ? 'var(--primary)' : 'var(--text-dim)'} />
                <span>{item.label}</span>
              </div>
              {item.badge !== null && (
                <span
                  style={{
                    background: item.badgeColor || 'var(--primary)',
                    color: '#ffffff',
                    fontSize: '0.7rem',
                    fontWeight: 700,
                    padding: '0.15rem 0.5rem',
                    borderRadius: '9999px',
                    boxShadow: '0 0 10px rgba(239, 68, 68, 0.4)',
                  }}
                >
                  {item.badge}
                </span>
              )}
            </button>
          )
        })}
      </nav>

      {/* System Status Footer */}
      <div
        style={{
          padding: '1.25rem',
          borderTop: '1px solid var(--border-subtle)',
          background: '#f8fafc',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.25rem' }}>
          <Flame size={14} color="var(--accent-amber)" />
          <span style={{ fontSize: '0.75rem', fontWeight: 600, color: 'var(--text-muted)' }}>
            SWAYAM Core v1.0
          </span>
        </div>
        <p style={{ fontSize: '0.7rem', color: 'var(--text-dim)', lineHeight: 1.3 }}>
          FastAPI &bull; PostgreSQL &bull; React Command
        </p>
      </div>
    </aside>
  )
}
