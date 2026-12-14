import React, { useState } from 'react'
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query'
import { Navbar } from './components/Navbar'
import { type NavTab, Sidebar } from './components/Sidebar'
import { ToastContainer, type ToastMessage } from './components/Toast'
import { AuthProvider, useAuth } from './context/AuthContext'
import { apiService } from './services/api'
import { AnalyticsView } from './views/AnalyticsView'
import { IncidentDetailModal } from './views/IncidentDetailModal'
import { IncidentsView } from './views/IncidentsView'
import { LoginView } from './views/LoginView'
import { OverviewView } from './views/OverviewView'
import { UsersView } from './views/UsersView'
import { VolunteersView } from './views/VolunteersView'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

const DashboardContent: React.FC = () => {
  const { user, token, isLoading } = useAuth()
  const [currentTab, setCurrentTab] = useState<NavTab>('overview')
  const [inspectingIncidentId, setInspectingIncidentId] = useState<string | null>(null)
  const [toasts, setToasts] = useState<ToastMessage[]>([])

  const addToast = (type: 'success' | 'error', text: string) => {
    const id = `${Date.now()}-${Math.random()}`
    setToasts((prev) => [...prev, { id, type, text }])
  }

  const dismissToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }

  // Active emergencies count for sidebar indicator
  const { data: stats } = useQuery({
    queryKey: ['admin_overview_stats'],
    queryFn: apiService.getOverviewStats,
    enabled: !!user && !!token,
    refetchInterval: 10000,
  })

  if (isLoading) {
    return (
      <div
        style={{
          minHeight: '100vh',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '1rem',
          background: 'var(--bg-app)',
          color: 'var(--text-muted)',
        }}
      >
        <span className="radar-pulse" style={{ width: '20px', height: '20px' }} />
        <span style={{ fontSize: '0.9rem', fontWeight: 600 }}>
          Initializing SWAYAM Command Center...
        </span>
      </div>
    )
  }

  if (!user || !token) {
    return <LoginView />
  }

  return (
    <div className="app-container">
      <Sidebar
        currentTab={currentTab}
        onSelectTab={setCurrentTab}
        activeEmergenciesCount={stats?.active_emergencies ?? 0}
      />

      <div className="main-content">
        <Navbar />

        <main className="page-body">
          {currentTab === 'overview' && (
            <OverviewView
              onInspectIncident={(id) => setInspectingIncidentId(id)}
              onNavigateTab={(tab) => setCurrentTab(tab)}
            />
          )}

          {currentTab === 'incidents' && (
            <IncidentsView onInspectIncident={(id) => setInspectingIncidentId(id)} />
          )}

          {currentTab === 'volunteers' && (
            <VolunteersView
              onSuccessToast={(msg) => addToast('success', msg)}
              onErrorToast={(msg) => addToast('error', msg)}
            />
          )}

          {currentTab === 'users' && (
            <UsersView
              onSuccessToast={(msg) => addToast('success', msg)}
              onErrorToast={(msg) => addToast('error', msg)}
            />
          )}

          {currentTab === 'analytics' && <AnalyticsView />}
        </main>
      </div>

      {/* Deep Inspection & Dispatch Modal */}
      <IncidentDetailModal
        incidentId={inspectingIncidentId}
        onClose={() => setInspectingIncidentId(null)}
        onSuccessToast={(msg) => addToast('success', msg)}
        onErrorToast={(msg) => addToast('error', msg)}
      />

      {/* Toast Notifications */}
      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  )
}

export const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <DashboardContent />
      </AuthProvider>
    </QueryClientProvider>
  )
}

export default App
