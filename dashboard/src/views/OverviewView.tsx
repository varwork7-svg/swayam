import React from 'react'
import {
  Activity,
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  Eye,
  Radio,
  UserCheck,
  Users,
} from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { StatusBadge } from '../components/StatusBadge'
import { apiService } from '../services/api'
import { type AdminStatsOverview, getIncidentCategory, getIncidentTrackingId } from '../types/admin'

interface OverviewViewProps {
  onInspectIncident: (incidentId: string) => void
  onNavigateTab: (tab: 'incidents' | 'volunteers' | 'users' | 'analytics') => void
}

export const OverviewView: React.FC<OverviewViewProps> = ({
  onInspectIncident,
  onNavigateTab,
}) => {
  // Real-time polling for overview stats (refetches every 10 seconds)
  const { data: stats, isLoading: isStatsLoading } = useQuery<AdminStatsOverview>({
    queryKey: ['admin_overview_stats'],
    queryFn: apiService.getOverviewStats,
    refetchInterval: 10000,
  })

  // Real-time polling for urgent incidents
  const { data: urgentIncidents, isLoading: isIncidentsLoading } = useQuery({
    queryKey: ['admin_urgent_incidents'],
    queryFn: () => apiService.getIncidents({ page: 1, page_size: 6 }),
    refetchInterval: 10000,
  })

  return (
    <div>
      {/* View Header */}
      <div style={{ marginBottom: '1.75rem' }}>
        <h2
          style={{
            fontFamily: 'var(--font-display)',
            fontSize: '1.75rem',
            fontWeight: 800,
            letterSpacing: '-0.02em',
            color: 'var(--text-main)',
          }}
        >
          Operations Command Overview
        </h2>
        <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
          Real-time incident response telemetry, volunteer availability, and emergency dispatch status.
        </p>
      </div>

      {/* KPI Cards Grid */}
      <div className="stats-grid">
        {/* Active Emergencies Card */}
        <div className="glass-card stat-card crimson">
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span className="stat-label">Active Emergencies</span>
              <AlertTriangle size={18} color="var(--accent-crimson)" />
            </div>
            <div className="stat-value" style={{ color: '#dc2626' }}>
              {isStatsLoading ? '...' : stats?.active_emergencies ?? 0}
            </div>
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)', display: 'flex', gap: '0.5rem' }}>
            <span>Pending: <strong style={{ color: '#d97706' }}>{stats?.pending_incidents ?? 0}</strong></span>
            &bull;
            <span>In Progress: <strong style={{ color: '#7c3aed' }}>{stats?.in_progress_incidents ?? 0}</strong></span>
          </div>
        </div>

        {/* SOS Emergency Alerts Card */}
        <div className="glass-card stat-card crimson">
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span className="stat-label">Critical SOS Alerts</span>
              <AlertOctagon size={18} color="#dc2626" />
            </div>
            <div className="stat-value" style={{ color: '#dc2626' }}>
              {isStatsLoading ? '...' : stats?.sos_alerts_count ?? 0}
            </div>
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
            High-priority trigger alerts requiring immediate dispatch
          </div>
        </div>

        {/* Volunteer Fleet Card */}
        <div className="glass-card stat-card emerald">
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span className="stat-label">Available Responders</span>
              <Users size={18} color="var(--accent-emerald)" />
            </div>
            <div className="stat-value" style={{ color: '#059669' }}>
              {isStatsLoading ? '...' : stats?.available_volunteers ?? 0}
              <span style={{ fontSize: '1.1rem', color: 'var(--text-dim)', fontWeight: 500 }}>
                {' '}/ {stats?.total_volunteers ?? 0}
              </span>
            </div>
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
            Active duty volunteer network ready for instant dispatch
          </div>
        </div>

        {/* Total Incidents Card */}
        <div className="glass-card stat-card">
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span className="stat-label">Total Logged Incidents</span>
              <Activity size={18} color="var(--primary)" />
            </div>
            <div className="stat-value">
              {isStatsLoading ? '...' : stats?.total_incidents ?? 0}
            </div>
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
            Resolved: <strong style={{ color: '#059669' }}>{stats?.resolved_incidents ?? 0}</strong> completed
          </div>
        </div>
      </div>

      {/* Main Grid: Priority Emergencies Table + Quick Launch Panel */}
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: '1.5rem' }}>
        {/* Urgent Live Emergencies Feed */}
        <div className="glass-card" style={{ padding: '1.5rem' }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              marginBottom: '1.25rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
              <Radio size={18} color="var(--accent-rose)" />
              <h3 style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--text-main)' }}>
                Active Incident Telemetry
              </h3>
            </div>
            <button
              onClick={() => onNavigateTab('incidents')}
              className="btn btn-secondary btn-sm"
              style={{ fontSize: '0.75rem' }}
            >
              <span>Full Incident Board</span>
              <ArrowRight size={14} />
            </button>
          </div>

          <div className="table-container">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Tracking #</th>
                  <th>Title & Location</th>
                  <th>Type / Severity</th>
                  <th>Status</th>
                  <th>Assigned</th>
                  <th style={{ textAlign: 'right' }}>Actions</th>
                </tr>
              </thead>
              <tbody>
                {isIncidentsLoading && (
                  <tr>
                    <td colSpan={6} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-dim)' }}>
                      Connecting to incident stream...
                    </td>
                  </tr>
                )}
                {!isIncidentsLoading && urgentIncidents?.items?.length === 0 && (
                  <tr>
                    <td colSpan={6} style={{ textAlign: 'center', padding: '2rem', color: 'var(--text-dim)' }}>
                      No active emergency calls currently logged.
                    </td>
                  </tr>
                )}
                {urgentIncidents?.items?.map((inc) => (
                  <tr key={inc.id}>
                    <td style={{ fontFamily: 'monospace', fontWeight: 600, color: 'var(--accent-cyan)' }}>
                      {getIncidentTrackingId(inc)}
                    </td>
                    <td>
                      <div style={{ fontWeight: 600, color: 'var(--text-main)' }}>
                        {inc.title || 'Emergency Call'}
                      </div>
                      <div style={{ fontSize: '0.75rem', color: 'var(--text-dim)' }}>
                        {inc.address || `${inc.latitude.toFixed(4)}, ${inc.longitude.toFixed(4)}`}
                      </div>
                    </td>
                    <td>
                      <span style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--text-muted)' }}>
                        {getIncidentCategory(inc)}
                      </span>
                    </td>
                    <td>
                      <StatusBadge status={inc.status} isSos={inc.is_sos} />
                    </td>
                    <td>
                      <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
                        {inc.assigned_volunteers_count} unit(s)
                      </span>
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      <button
                        onClick={() => onInspectIncident(inc.id)}
                        className="btn btn-secondary btn-sm"
                        id={`btn-overview-inspect-${inc.id}`}
                      >
                        <Eye size={14} />
                        <span>Inspect</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Quick Operations Summary */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
          {/* Quick Actions Card */}
          <div className="glass-card">
            <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-main)', marginBottom: '1rem' }}>
              Command Dispatch Tools
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              <button
                onClick={() => onNavigateTab('incidents')}
                className="btn btn-primary"
                style={{ justifyContent: 'flex-start' }}
              >
                <Radio size={16} />
                <span>Manage Emergency Dispatches</span>
              </button>
              <button
                onClick={() => onNavigateTab('volunteers')}
                className="btn btn-secondary"
                style={{ justifyContent: 'flex-start' }}
              >
                <Users size={16} />
                <span>Inspect Volunteer Fleet</span>
              </button>
              <button
                onClick={() => onNavigateTab('users')}
                className="btn btn-secondary"
                style={{ justifyContent: 'flex-start' }}
              >
                <UserCheck size={16} />
                <span>Review Citizen Directory</span>
              </button>
            </div>
          </div>

          {/* System Health / SLA Card */}
          <div className="glass-card">
            <h3 style={{ fontSize: '1rem', fontWeight: 700, color: 'var(--text-main)', marginBottom: '0.75rem' }}>
              Dispatch Status
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', fontSize: '0.85rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)' }}>
                <span>Unassigned Queue:</span>
                <strong style={{ color: '#d97706' }}>{stats?.pending_incidents ?? 0}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)' }}>
                <span>Active Missions:</span>
                <strong style={{ color: '#7c3aed' }}>{stats?.in_progress_incidents ?? 0}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)' }}>
                <span>Available Units:</span>
                <strong style={{ color: '#059669' }}>{stats?.available_volunteers ?? 0}</strong>
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', color: 'var(--text-muted)' }}>
                <span>Registered Citizens:</span>
                <strong style={{ color: 'var(--text-main)' }}>{stats?.total_citizens ?? 0}</strong>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
